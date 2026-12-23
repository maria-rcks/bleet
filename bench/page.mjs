// node page.mjs <url> <script to run first> <text>...: loads a page with nothing cached, and says how long
// it took until every text was on it, and how many kilobytes had come after three quiet seconds.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
const [url, before, ...texts] = process.argv.slice(2);
const dir = mkdtempSync("/tmp/bench-page-"), port = 9500 + (process.pid % 400);
const chrome = spawn("google-chrome", ["--headless=new", "--no-sandbox", `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, "about:blank"], { stdio: "ignore" });
const nap = ms => new Promise(r => setTimeout(r, ms));
let v;
for (let i = 0; i < 100 && !v; i++) { await nap(100); v = await fetch(`http://127.0.0.1:${port}/json/version`).then(r => r.json()).catch(() => 0); }
const ws = new WebSocket(v.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let n = 0, last = Date.now();
// Bytes of each request: what came so far, and the browser's own sum once it is through.
let sizes = new Map();
const want = new Map();
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.id) return want.get(m.id)(m.result ?? m.error);
  if (m.method === "Network.dataReceived") { sizes.set(m.params.requestId, (sizes.get(m.params.requestId) ?? 0) + (m.params.encodedDataLength || m.params.dataLength)); last = Date.now(); }
  if (m.method === "Network.loadingFinished") { sizes.set(m.params.requestId, m.params.encodedDataLength); last = Date.now(); }
};
const send = (method, params = {}, sessionId) => new Promise(r => { want.set(++n, r); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
const { targetId } = await send("Target.createTarget", { url: "about:blank" });
const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
await send("Emulation.setDeviceMetricsOverride", { width: 1200, height: 900, deviceScaleFactor: 1, mobile: false }, sessionId);
await send("Page.enable", {}, sessionId);
// Storage belongs to the page's own address, so the page is opened once before it counts.
if (before) {
  await send("Page.navigate", { url }, sessionId);
  await nap(1500);
  await send("Runtime.evaluate", { expression: before }, sessionId);
  await send("Page.navigate", { url: "about:blank" }, sessionId);
  await nap(300);
}
await send("Network.enable", {}, sessionId);
await send("Network.clearBrowserCache", {}, sessionId);
await send("Network.setCacheDisabled", { cacheDisabled: true }, sessionId);
sizes = new Map();
const start = performance.now();
await send("Page.navigate", { url }, sessionId);
let seconds = 0;
const seen = `(() => { const t = document.body?.innerText ?? ""; return ${JSON.stringify(texts)}.every(x => t.includes(x)); })()`;
while (!seconds && performance.now() - start < 45000) {
  if ((await send("Runtime.evaluate", { expression: seen, returnByValue: true }, sessionId)).result?.value) seconds = (performance.now() - start) / 1000;
  else await nap(10);
}
// A page that keeps asking for news is never quiet for long, so six seconds are the most.
const limit = Date.now() + 6000;
while (Date.now() - last < 3000 && Date.now() < limit) await nap(100);
const text = seconds ? "" : (await send("Runtime.evaluate", { expression: "document.body?.innerText.slice(0, 200)", returnByValue: true }, sessionId)).result?.value;
console.log(JSON.stringify({ seconds, kb: [...sizes.values()].reduce((a, b) => a + b, 0) / 1000, text }));
chrome.kill();
await new Promise(r => chrome.on("exit", r));
rmSync(dir, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 });
process.exit(seconds ? 0 : 1);
