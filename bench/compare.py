#!/usr/bin/env python3
"""bleet beside other ways to do its job. Runs on the caller that bench/setup.sh made ready.

  bench/compare.py                     every row
  bench/compare.py small many          only these
  bench/compare.py --only bleet small  only some of the tools
  bench/compare.py --second            the second set of inputs, never looked at while tuning
  bench/compare.py --local small same1k   a loopback worker against local copy and job tools
  bench/compare.py --local --more old=/path/to/bleet --out local.json
  bench/compare.py --local --only busybox-update   check for stale copies on rapid edits
  bench/compare.py --tries 15          more tries

The tools take turns, so a slow minute hits all of them. Every answer is checked, and a wrong one is
not counted but reported. Results go to bench/results/ with the commit, the machine and the date.
"""
import argparse, base64, concurrent.futures, ipaddress, json, os, pathlib, random, shutil, statistics, subprocess, tempfile, time, urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
HOME = pathlib.Path.home()
WORK = HOME / "bench" / "work"
CALLER, WORKER = os.environ.get("BENCH_CALLER", "100.64.8.1"), os.environ.get("BENCH_WORKER", "100.64.8.2")
NOMAD, BESZEL, NETDATA, BLEET = f"http://{CALLER}:4646", f"http://{CALLER}:8190", f"http://{CALLER}:19999", f"http://{CALLER}:7118"
BLEET_RUN = ["bleet", "run", "--quiet", "--on", "worker", "--cores", "1", "--memory", "256m"]
SSH = "ssh -T worker"
HQ, MUTAGEN = str(HOME / "bench/hq"), str(HOME / "bench/mutagen")


class Wrong(Exception):
    pass


def sh(cmd, cwd=None, want=None, timeout=300, code=0):
    """Runs one command, checks its answer, and gives its seconds."""
    start = time.perf_counter()
    p = subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str), capture_output=True, timeout=timeout)
    took = time.perf_counter() - start
    if p.returncode != code or want is not None and p.stdout != want:
        raise Wrong(f"{cmd if isinstance(cmd, str) else ' '.join(cmd)}: exit {p.returncode}, {p.stdout[:80]!r} {p.stderr[-200:]!r}")
    return took


def there(cmd, **more):
    return subprocess.run(["ssh", "-T", "worker", cmd], check=True, capture_output=True, text=True, **more).stdout


def web(url, data=None, headers=None, raw=False, timeout=320):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(r, timeout=timeout) as f:
        body = f.read()
        return body if raw else (json.loads(body), f.headers)


# Nomad and Netdata use up to a core each although nobody asks them anything. So they are frozen while the
# others are measured, on both machines.
LOUD = {"nomad": "nomad", "netdata": "netdata"}


def let(*names):
    """Freezes the loud ones except these, and waits until those are themselves again."""
    cmd = "; ".join(f"sudo pkill -{'CONT' if k in names else 'STOP'} -x {v}" for k, v in LOUD.items()) + "; true"
    subprocess.run(cmd, shell=True)
    there(cmd)
    if "nomad" in names:
        for _ in range(120):
            try:
                n, _ = web(f"{NOMAD}/v1/nodes", timeout=5)
                if n and all(x["Status"] == "ready" for x in n):
                    break
            except OSError:
                pass
            time.sleep(0.5)
        time.sleep(3)


def tree(name, files, seed=1):
    """A folder of made-up source files, the same for the same seed."""
    root = WORK / name
    if root.exists():
        return root
    r = random.Random(seed)
    words = [bytes(r.choices(b"abcdefghijklmnopqrstuvwxyz", k=r.randrange(2, 11))) for _ in range(3000)]
    for i in range(files):
        # Ten files to a folder, as in most projects.
        k = i // 10
        p = root / f"pkg{k % 37}" / f"src{k % 11}" / f"m{k}"
        p.mkdir(parents=True, exist_ok=True)
        (p / f"f{i}.ts").write_bytes(b" ".join(r.choices(words, k=r.randrange(20, 700))) + b"\n")
    return root


# Nomad has no folder to send, so a job gets its few bytes as its payload. Its own waiting queries tell
# when a job is over, which is faster than its command line.
def nomad_ready():
    job = {"Job": {"ID": "bench", "Name": "bench", "Type": "batch", "Datacenters": ["*"], "ParameterizedJob": {"Payload": "required"},
                   "TaskGroups": [{"Name": "g", "Count": 1, "RestartPolicy": {"Attempts": 0, "Mode": "fail"}, "ReschedulePolicy": {"Attempts": 0, "Unlimited": False},
                                   "EphemeralDisk": {"SizeMB": 10}, "Tasks": [{"Name": "t", "Driver": "raw_exec", "Config": {"command": "/bin/sh", "args": ["-c", "cat ${NOMAD_TASK_DIR}/f"]},
                                                                              "DispatchPayload": {"File": "f"}, "LogConfig": {"MaxFiles": 1, "MaxFileSizeMB": 1}, "Resources": {"CPU": 100, "MemoryMB": 32}}]}]}}
    web(f"{NOMAD}/v1/jobs", job)


def nomad_job(body):
    start = time.perf_counter()
    d, _ = web(f"{NOMAD}/v1/job/bench/dispatch", {"Payload": base64.b64encode(body).decode()})
    path, index = f"{NOMAD}/v1/job/{urllib.request.quote(d['DispatchedJobID'], safe='')}/allocations", 0
    while True:
        a, h = web(f"{path}?index={index}&wait=60s")
        index = int(h["X-Nomad-Index"])
        if a and a[0]["ClientStatus"] in ("complete", "failed", "lost"):
            break
    # Its log can come a moment after its end.
    for more in (0, 0.02, 0.05, 0.1, 0.3, 1):
        time.sleep(more)
        try:
            got = web(f"{NOMAD}/v1/client/fs/logs/{a[0]['ID']}?task=t&type=stdout&plain=true", raw=True)
        except urllib.error.HTTPError as e:
            got = str(e).encode()
        if got == body:
            break
    if a[0]["ClientStatus"] != "complete" or got != body:
        raise Wrong(f"nomad: {a[0]['ClientStatus']} {got[:80]!r}")
    return time.perf_counter() - start


def small(o):
    """A folder with one file goes there, a command reads it, its output and exit code come back."""
    d = tree("small", 1)
    f = next(d.rglob("*.ts"))
    rel, body = f.relative_to(d), f.read_bytes()
    return {
        "bleet": lambda: sh([*BLEET_RUN, "--", f"cat {rel}"], d, body),
        "ssh": lambda: sh(f"rsync -a --delete ./ worker:bench-small/ && {SSH} 'cd bench-small && cat {rel}'", d, body),
        "parallel": lambda: sh(f"parallel --will-cite -S worker --workdir ... --transferfile {{}} --cleanup 'cat {{}}' ::: {rel}", d, body),
        "nomad": lambda: nomad_job(body),
        # It neither sends a folder nor brings output back, so rsync and ssh do that for it.
        "hq": lambda: sh(f"rsync -a --delete ./ worker:bench-small/ && {HQ} submit --wait --cwd=$HOME/bench-small --stdout=$HOME/bench-hq.out --stderr=none cat {rel} >/dev/null 2>&1 && {SSH} cat bench-hq.out", d, body),
    }


def many(o):
    """A hundred of them, each with an answer of its own, as fast as the tool can."""
    n = 60 if o.second else 100
    d = tree("small", 1)
    f = next(d.rglob("*.ts"))
    rel, body = f.relative_to(d), f.read_bytes()

    def fan(one, width):
        start = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(width) as pool:
            list(pool.map(one, range(n)))
        return time.perf_counter() - start

    def ssh():
        start = time.perf_counter()
        sh("rsync -a --delete ./ worker:bench-small/", d)
        fan(lambda i: sh(f"{SSH} 'cd bench-small && cat {rel} && echo {i}'", d, body + b"%d\n" % i), 8)
        return time.perf_counter() - start

    def parallel():
        want = sorted((body + b"%d\n" % i) for i in range(n))
        start = time.perf_counter()
        p = subprocess.run(f"rsync -a --delete ./ worker:bench-small/ && seq 0 {n - 1} | parallel --will-cite -j 8 -k -S worker 'cd bench-small && cat {rel} && echo {{}}'", shell=True, cwd=d, capture_output=True)
        took = time.perf_counter() - start
        if p.returncode or p.stdout != b"".join(body + b"%d\n" % i for i in range(n)):
            raise Wrong(f"parallel: exit {p.returncode} {p.stderr[-200:]!r}")
        return took

    return {
        "bleet": lambda: fan(lambda i: sh([*BLEET_RUN, "--", f"cat {rel} && echo {i}"], d, body + b"%d\n" % i), 16),
        "ssh": ssh, "parallel": parallel,
        "hq": lambda: sh(f"rsync -a --delete ./ worker:bench-small/ && {SSH} 'rm -rf bench-hq && mkdir bench-hq' && {HQ} submit --wait --array 0-{n - 1} --cwd=$HOME/bench-small \"--stdout=$HOME/bench-hq/%{{TASK_ID}}\" --stderr=none sh -c 'cat {rel} && echo $HQ_TASK_ID' >/dev/null 2>&1 && {SSH} 'cd bench-hq && cat $(seq 0 {n - 1})'",
                         d, b"".join(body + b"%d\n" % i for i in range(n))),
        "nomad": lambda: fan(lambda i: nomad_job(body[:4000] + b"%d\n" % i), 32),
    }


def syncs(files, first):
    def row(o):
        n = files * 3 // 5 if o.second else files
        base = tree(f"tree{n}", n, seed=7 if o.second else 1)
        state = {"at": base}
        there("rm -rf bench-tree*")

        def fresh():
            # A folder with a name that was never used before is new to every tool, also when another row had
            # the same files.
            to = WORK / f"tree{n}-{os.urandom(6).hex()}"
            state["at"].rename(to)
            state["at"] = to
            return to

        def bleet():
            if first:
                fresh()
                # Every tool starts after what it sent the last time was deleted. Files in space that was never
                # written to take two to three times as long, whichever tool makes them.
                there("sudo find /home/bleet-jobs/bleet-work -mindepth 1 -maxdepth 1 -exec rm -rf {} +")
            return sh([*BLEET_RUN, "--", "find . -type f | wc -l"], state["at"], b"%d\n" % n)

        def ssh():
            if first:
                there(f"rm -rf bench-tree{n}")
            return sh(f"rsync -a --delete ./ worker:bench-tree{n}/ && {SSH} 'cd bench-tree{n} && find . -type f | wc -l'", state["at"], b"%d\n" % n)

        def tar():
            there(f"rm -rf bench-tar{n}; mkdir bench-tar{n}")
            return sh(f"tar cf - . | {SSH} 'cd bench-tar{n} && tar xf - && find . -type f | wc -l'", state["at"], b"%d\n" % n)

        def mutagen():
            # One way, and exactly what is here. Its daemon watches the folder from then on.
            if first:
                subprocess.run([MUTAGEN, "sync", "terminate", "bench"], capture_output=True)
                there(f"rm -rf bench-mutagen{n}")
                return sh(f"{MUTAGEN} sync create --name=bench --mode=one-way-replica . worker:bench-mutagen{n} >/dev/null 2>&1 && {MUTAGEN} sync flush bench >/dev/null && {SSH} 'cd bench-mutagen{n} && find . -type f | wc -l'", state["at"], b"%d\n" % n)
            return sh(f"{MUTAGEN} sync flush bench >/dev/null && {SSH} 'cd bench-mutagen{n} && find . -type f | wc -l'", state["at"], b"%d\n" % n)

        if not first:
            fresh(), bleet(), ssh(), time.sleep(2.5), bleet()
            subprocess.run([MUTAGEN, "sync", "terminate", "bench"], capture_output=True)
            there(f"rm -rf bench-mutagen{n}")
            sh(f"{MUTAGEN} sync create --name=bench --mode=one-way-replica . worker:bench-mutagen{n} >/dev/null 2>&1 && {MUTAGEN} sync flush bench >/dev/null", state["at"])

        def after():
            subprocess.run([MUTAGEN, "sync", "terminate", "bench"], capture_output=True)
            state["at"].rename(base)
        row.after = after
        return {"bleet": bleet, "ssh": ssh, "mutagen": mutagen, **({"tar": tar} if first else {})}
    row.__doc__ = f"{'The first time' if first else 'Nothing changed'}: {files} files go there and a command counts them."
    return row


def far(o):
    """5 Mbit/s and 150 ms there and back: 1,000 files for the first time, then a command."""
    rate, delay = ("20mbit", "40ms") if o.second else ("5mbit", "75ms")
    slow = f"sudo tc qdisc replace dev wgc root netem delay {delay} rate {rate} limit 1000"
    inner = syncs(1000, True)
    rows = inner(o)
    far.after = lambda: (subprocess.run("sudo tc qdisc del dev wgc root; ssh worker sudo tc qdisc del dev wgc root", shell=True), inner.after())
    subprocess.run(f"{slow}; ssh worker '{slow}'", shell=True, check=True)
    n = 600 if o.second else 1000
    # Every tool gets new connections, made on this line. One that lost packets on the fast network before keeps
    # a small window from then, and is up to four times slower here. A real line does not change under it.
    subprocess.run(["ssh", "-O", "exit", "worker"], capture_output=True)
    subprocess.run(["ssh", "-O", "exit", "100.64.8.2"], capture_output=True)
    subprocess.run([MUTAGEN, "daemon", "stop"], capture_output=True)
    again = "XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user restart bleet"
    subprocess.run(again, shell=True), there(again)
    time.sleep(6)
    # Once each without counting, so that all of them have one.
    rows["bleet"](), rows["mutagen"](), far_ssh(n), far_ssh(n, True)
    return {"bleet": rows["bleet"], "ssh": lambda: far_ssh(n), "tar": lambda: far_ssh(n, True), "mutagen": rows["mutagen"]}


def far_ssh(n, tar=False):
    there(f"rm -rf bench-tree{n}; mkdir bench-tree{n}")
    at = next(p for p in WORK.iterdir() if p.name.startswith(f"tree{n}-") or p.name == f"tree{n}")
    if tar:
        return sh(f"tar cf - . | zstd -q -T0 -9 | {SSH} 'cd bench-tree{n} && zstd -qd | tar xf - && find . -type f | wc -l'", at, b"%d\n" % n)
    return sh(f"rsync -az --compress-choice=zstd --delete ./ worker:bench-tree{n}/ && {SSH} 'cd bench-tree{n} && find . -type f | wc -l'", at, b"%d\n" % n)


def echo(cmd, cwd):
    """The median time for a line to go to a running job and come back."""
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        took = []
        for i in range(60):
            line = b"line %d\n" % i
            start = time.perf_counter()
            p.stdin.write(line), p.stdin.flush()
            if p.stdout.readline() != line:
                raise Wrong(f"{cmd}: another line came back")
            if i >= 10:
                took.append(time.perf_counter() - start)
            time.sleep(0.02)
        p.stdin.close()
        if p.wait(20):
            raise Wrong(f"{cmd}: exit {p.returncode}")
        return statistics.median(took)
    finally:
        p.kill(), p.wait()


def line(o):
    """A line typed into a running job, until the job's answer is on the screen."""
    d = tree("small", 1)
    return {"bleet": lambda: echo([*BLEET_RUN, "--stdin", "--", "cat"], d), "ssh": lambda: echo(["ssh", "-T", "worker", "cat"], d)}


def flood(o):
    """200 MB of output that can't be compressed."""
    mb = 90 if o.second else 200
    there(f"[ -f /var/tmp/blob{mb} ] || head -c {mb}000000 /dev/urandom > /var/tmp/blob{mb}")
    want = there(f"sha256sum /var/tmp/blob{mb}").split()[0]
    d = tree("small", 1)
    check = "| sha256sum | cut -c1-64"
    wrap = lambda cmd: lambda: sh(["bash", "-c", f"set -o pipefail; {cmd} {check}"], d, want.encode() + b"\n")
    return {"bleet": wrap(f"{' '.join(BLEET_RUN)} -- cat /var/tmp/blob{mb}"), "ssh": wrap(f"{SSH} cat /var/tmp/blob{mb}"),
            "parallel": wrap(f"parallel --will-cite -S worker cat ::: /var/tmp/blob{mb}")}


def beszel_token():
    return web(f"{BESZEL}/api/collections/users/auth-with-password", {"identity": "bench@example.test", "password": "bench-only"})[0]


def bleet_token():
    key = (HOME / ".config/bleet/page-key").read_text().strip()
    return web(f"{BLEET}/api/sign-in", {"key": key})[0]["token"]


def dead(o):
    """The worker's network goes away. Seconds until the other machine calls it down."""
    b, z = bleet_token(), beszel_token()["token"]
    is_down = {
        "bleet": lambda: any(m["name"] == "worker" and m["down"] for m in web(f"{BLEET}/api/state", headers={"Authorization": f"Bearer {b}"})[0]["machines"]),
        "nomad": lambda: web(f"{NOMAD}/v1/nodes")[0][0]["Status"] == "down",
        "netdata": lambda: any(n["state"] == "stale" for n in web(f"{NETDATA}/api/v3/nodes")[0]["nodes"]),
        "beszel": lambda: any(s["name"] == "worker" and s["status"] == "down" for s in web(f"{BESZEL}/api/collections/systems/records", headers={"Authorization": z})[0]["items"]),
    }

    def all_at_once():
        for name, down in is_down.items():
            if down():
                raise Wrong(f"{name} calls the worker down while it is up")
        gone, took = (47 if o.second else 60) + 90, {}
        subprocess.run(["ssh", "-T", "worker", f"sudo systemd-run -q --collect sh -c 'sleep 1; ip link set wgc down; sleep {gone}; ip link set wgc up'"], check=True)
        subprocess.run(["ssh", "-O", "exit", "worker"], capture_output=True)
        # It goes down one second after the command.
        time.sleep(1)
        start = time.perf_counter()
        while len(took) < len(is_down) and time.perf_counter() - start < gone - 5:
            for name, down in is_down.items():
                if name not in took and down():
                    took[name] = time.perf_counter() - start
            time.sleep(0.2)
        time.sleep(max(0, gone + 5 - (time.perf_counter() - start)))
        for _ in range(60):
            if not any(down() for down in is_down.values()):
                break
            time.sleep(2)
        return took
    dead.together = all_at_once
    return {name: None for name in is_down}


AGENTS = {"bleet": "bleet serve", "nomad": "bench/nomad agent", "netdata": "netdata", "beszel": "beszel-agent", "hq": "bench/hq worker", "ssh": "sshd: /usr/sbin/sshd"}


def idle(o):
    """The agent on a worker that does nothing: processor time and memory, all of its processes."""
    look = r"""
import os,sys,json
want=json.loads(sys.argv[1]); out={k:[{},0] for k in want}
for p in filter(str.isdigit, os.listdir('/proc')):
    try:
        cmd=open(f'/proc/{p}/cmdline').read().replace('\0',' '); cg=open(f'/proc/{p}/cgroup').read()
        st=open(f'/proc/{p}/stat').read().rsplit(')',1)[1].split()
        pss=sum(int(l.split()[1]) for l in os.popen(f'sudo cat /proc/{p}/smaps_rollup 2>/dev/null') if l.startswith('Pss:'))
    except OSError: continue
    for k,w in want.items():
        if (k=='netdata' and 'netdata.service' in cg) or (k!='netdata' and w in cmd and 'python3' not in cmd and 'sudo' not in cmd):
            # Its own time, and that of helpers that came and went.
            out[k][0][p]=int(st[11])+int(st[12])+int(st[13])+int(st[14]); out[k][1]+=pss
print(json.dumps(out))
"""
    ask = lambda: json.loads(subprocess.run(["ssh", "-T", "worker", "python3", "-", f"'{json.dumps(AGENTS)}'"], input=look, check=True, capture_output=True, text=True).stdout)

    def all_at_once():
        # The same for everybody: started anew, left alone for ten minutes, then watched for one.
        there("sudo systemctl restart netdata bench-nomad bench-agent ssh; XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user restart bench-hq bleet")
        time.sleep(600)
        a, start = ask(), time.perf_counter()
        time.sleep(60)
        b, took = ask(), time.perf_counter() - start
        return {k: (sum(max(0, v - a[k][0].get(p, 0)) for p, v in b[k][0].items()) / took, b[k][1] / 1024) for k in AGENTS}
    idle.together = all_at_once
    return {name: None for name in AGENTS}


def size(o):
    """What has to be on a worker, in MB."""
    mb = lambda cmd: int(there(cmd).split()[0]) / 1e6
    return {
        "bleet": lambda: mb("stat -c %s /usr/local/bin/bleet"), "nomad": lambda: mb("stat -c %s bench/nomad"),
        "netdata": lambda: mb("sudo du -sb /opt/netdata --exclude=var"), "beszel": lambda: mb("stat -c %s bench/beszel-agent"), "hq": lambda: mb("stat -c %s bench/hq"),
        "ssh": lambda: mb("cat /usr/sbin/sshd /usr/lib/openssh/sshd-session /usr/bin/ssh /usr/bin/rsync 2>/dev/null | wc -c"),
    }


def page(o):
    """The page in a real browser with nothing cached: kilobytes that came, and seconds until both machines are on it."""
    auth = beszel_token()
    pages = {
        "bleet": (BLEET + "/", f"localStorage.setItem('bleet', {json.dumps(bleet_token())})", ["caller", "worker"]),
        "netdata": (NETDATA + "/v3/", "", ["caller", "worker"]),
        "beszel": (BESZEL + "/", f"localStorage.setItem('pocketbase_auth', {json.dumps(json.dumps(auth))})", ["caller", "worker"]),
    }
    names = {"netdata": [socket_name(CALLER), socket_name(WORKER)]}
    out = {}
    for name, (url, before, texts) in pages.items():
        def one(name=name, url=url, before=before, texts=texts):
            p = subprocess.run(["node", str(HERE / "page.mjs"), url, before, *names.get(name, texts)], capture_output=True, text=True, timeout=90)
            if p.returncode:
                raise Wrong(f"{name}: {p.stdout[-300:]} {p.stderr[-300:]}")
            r = json.loads(p.stdout)
            return (r["seconds"], r["kb"])
        out[name] = one
    return out


def socket_name(address):
    return subprocess.run("hostname", capture_output=True, text=True).stdout.strip() if address == CALLER else there("hostname").strip()


ROWS = {
    "small": (small, "s"), "many": (many, "s"),
    "first1k": (syncs(1000, True), "s"), "same1k": (syncs(1000, False), "s"),
    "first40k": (syncs(40000, True), "s"), "same40k": (syncs(40000, False), "s"),
    "far": (far, "s"), "line": (line, "ms"), "flood": (flood, "s"),
    "idle": (idle, "% of a core, MB"), "size": (size, "MB"), "page": (page, "s, KB"), "dead": (dead, "s"),
}
FEW = {"first40k": 3, "same40k": 5, "far": 3, "many": 5, "flood": 5, "dead": 1, "idle": 1, "size": 1, "page": 5}


def middle(all_):
    if isinstance(all_[0], tuple):
        return [middle([x[i] for x in all_]) for i in range(len(all_[0]))]
    return statistics.median(all_)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("rows", nargs="*", choices=[[], *ROWS], default=[])
    a.add_argument("--only", action="append")
    a.add_argument("--tries", type=int)
    a.add_argument("--second", action="store_true")
    a.add_argument("--note", default="")
    a.add_argument("--local", action="store_true", help="use a local bleet worker named worker, with no ssh or cloud benchmarks")
    a.add_argument("--more", action="append", default=[], metavar="NAME=PATH", help="another bleet client for --local")
    a.add_argument("--out", type=pathlib.Path)
    o = a.parse_args()
    if o.more and not o.local: a.error("--more requires --local")
    if o.tries is not None and o.tries < 1: a.error("--tries must be positive")
    if o.local:
        if any(k not in ("small", "same1k") for k in o.rows):
            a.error("--local accepts only small and same1k")
        # Validate before even probing tool versions. Keep the same config when
        # clients change directory to their individual input trees.
        config = pathlib.Path(os.environ.get("BLEET_CONFIG", HOME / ".config/bleet")).resolve()
        try:
            fleet = json.loads((config / "bleet.json").read_text(),
                               object_pairs_hook=lambda fields: dict(fields) if len(dict(fields)) == len(fields) else a.error("duplicate config field"))
            machines = fleet["machines"]
            if fleet.get("boat") is not None or not isinstance(machines, list):
                a.error("--local needs a fleet without cloud configuration")
            if not any(m["name"] == "worker" for m in machines) or any(m.get("boat") is not None for m in machines):
                a.error("--local needs a loopback-only fleet with a worker and no cloud machines")
            # Without an agent, from_here substitutes this machine's listen
            # address. We don't know which machine that is at preflight.
            for m in machines:
                for field in ("address", "listen"):
                    endpoint = m.get(field, "")
                    if field == "listen" and endpoint == "":
                        continue
                    host, _, port = endpoint.rpartition(":")
                    if host.startswith("[") and host.endswith("]"):
                        host = host[1:-1]
                    if not (port.isascii() and port.isdecimal() and int(port) <= 65535
                            and "%" not in host and ipaddress.ip_address(host).is_loopback):
                        a.error(f"--local needs a loopback {field} on every machine")
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            a.error("--local needs a valid loopback fleet in bleet.json")
        os.environ["BLEET_CONFIG"] = str(config)
        # bleet sends the enclosing checkout, even with --no-git. Keep both
        # HOME/bench and TMPDIR (either can be a checkout) out of the inputs.
        scratch = pathlib.Path("/tmp").resolve()
        if any(os.path.lexists(parent / ".git") for parent in (scratch, *scratch.parents)):
            a.error("--local needs /tmp outside a checkout")
        timer = "/usr/bin/time"
        try:
            probe = subprocess.run([timer, "--version"], capture_output=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            a.error("--local requires GNU time at /usr/bin/time")
        if probe.returncode or not probe.stdout.lower().startswith((b"time (gnu time)", b"gnu time ")):
            a.error("--local requires GNU time at /usr/bin/time")
    else:
        WORK.mkdir(parents=True, exist_ok=True)
    version = subprocess.run(["bleet", "--version"], capture_output=True, text=True).stdout.strip()
    results = {"at": time.strftime("%Y-%m-%d %H:%M"), "bleet": os.environ.get("BENCH_COMMIT", version), "machine": f"{os.cpu_count()} cores", "second": o.second, "note": o.note, "rows": {}}
    if o.local:
        # Each competitor gets a private, warm copy. Change one file on every turn after
        # the warm-up and check all output. The local tools skip transport and scheduling.
        results["local"] = True
        results["timer"] = probe.stdout.splitlines()[0].decode()
        clients = {"bleet": shutil.which("bleet")}
        for spec in o.more:
            label, sep, path = spec.partition("=")
            if not sep or not label.isidentifier() or label in clients or not os.access(path, os.X_OK):
                a.error("--more needs a unique name and an executable path")
            clients[label] = str(pathlib.Path(path).absolute())
        results["bytes"] = {k: os.stat(shutil.which(k)).st_size for k in ("bleet", "rsync", "parallel", "xargs", "cp", "sh", "cat", "bash", "tar", "cpio", "find", "busybox") if shutil.which(k)}
        results["bytes"].update({k: os.stat(v).st_size for k, v in clients.items()})
        for name in o.rows or ["small", "same1k"]:
            n = 1 if name == "small" else (600 if o.second else 1000)
            with tempfile.TemporaryDirectory(dir=scratch) as area:
                source = tree(pathlib.Path(area) / "source", n, seed=7 if o.second else 1)
                paths = sorted(source.rglob("*.ts"))
                body = paths[0].read_bytes()
                names = " ".join(str(p.relative_to(source)) for p in paths)
                command = "cat " + names
                runs = {k: [v, *BLEET_RUN[1:], "--", command] for k, v in clients.items()}
                sources = {k: source for k in runs}
                # Each client needs its own absolute root. The worker keys its copy by that path.
                for k in clients:
                    if k != "bleet" and (not o.only or k in o.only):
                        sources[k] = tree(pathlib.Path(area) / ("source-" + k), n, seed=7 if o.second else 1)
                for tool, copy, read in [
                    ("rsync", "rsync -a --delete ./", command),
                    ("rsync-inplace", "rsync -a --inplace --delete ./", command),
                    ("cp", "cp -a .", command),
                    ("cp-update", "cp -au .", command),
                    ("busybox", "busybox cp -a .", command),
                    ("busybox-update", "busybox cp -au .", command),
                    ("tar", "tar cf - . | tar xf - -C", command),
                    ("cpio", "find . -print0 | cpio -0pdmu --quiet", command),
                    ("rsync+parallel", "rsync -a --delete ./", "parallel --will-cite -j4 -k -X cat ::: " + names),
                    ("rsync+xargs", "rsync -a --delete ./", "printf '%s\\n' " + names + " | xargs cat"),
                ]:
                    # BusyBox -u can skip same-second edits. Keep that failure
                    # reproducible with --only, and use plain -a by default.
                    if tool == "busybox-update" and not o.only: continue
                    if tool in clients: a.error(f"client name conflicts with {tool}")
                    need = {"cp-update": "cp", "busybox-update": "busybox", "cpio": "find cpio", "rsync-inplace": "rsync",
                            "rsync+xargs": "rsync xargs", "rsync+parallel": "rsync parallel"}.get(tool, tool)
                    if any(not shutil.which(program) for program in need.split()): continue
                    dest = pathlib.Path(area) / tool
                    dest.mkdir()
                    shell = ["bash", "-o", "pipefail"] if "|" in copy + read else ["sh"]
                    runs[tool] = [*shell, "-ec", copy + ' "$1" && cd "$1" && ' + read, "bench", str(dest)]
                tools = [k for k in runs if not o.only or k in o.only]
                if not tools: a.error("no local tools selected")
                got = {k: [] for k in tools}
                wrong = {}
                rest = b"".join(p.read_bytes() for p in paths[1:])
                for t in range(1 + (o.tries or 9)):
                    # Vary the length, so rsync sees changes even within the same second.
                    changed = body + b"x" * t
                    for root in set(sources.values()):
                        (root / paths[0].relative_to(source)).write_bytes(changed)
                    want = changed + rest
                    # Alternate offsets so a client does not always inherit a warm agent
                    # from the same predecessor. For even counts all ordered pairs occur.
                    order = [tools[(t + ((j + 1) // 2 if j % 2 else -j // 2)) % len(tools)] for j in range(len(tools))]
                    for k in order:
                        try:
                            start = time.perf_counter()
                            p = subprocess.run([timer, "-f", "\n%M", *runs[k]], cwd=sources.get(k, source), capture_output=True, timeout=120)
                            ms = (time.perf_counter() - start) * 1000
                            if p.returncode or p.stdout != want:
                                raise Wrong(f"exit {p.returncode}, {len(p.stdout)} bytes, {p.stderr[-300:]!r}")
                            if t: got[k].append((ms, int(p.stderr.splitlines()[-1])))
                        except (Wrong, OSError, ValueError, IndexError, subprocess.SubprocessError) as e:
                            wrong.setdefault(k, []).append(f"round {t}: {str(e)[:400]}")
                results["rows"][name] = {"unit": "ms, max process RSS KiB (client side)", "files": n, "got": got, "wrong": wrong}
                print(name, {k: middle(v) for k, v in got.items() if v}, wrong, flush=True)
    for name in ([] if o.local else o.rows or ROWS):
        make, unit = ROWS[name]
        got, wrong = {}, {}
        try:
            tools = {k: v for k, v in make(o).items() if not o.only or k in o.only}
            tries = o.tries or FEW.get(name, 9)
            together = getattr(make, "together", None)
            let(*(LOUD if together else ()))
            if together:
                time.sleep(45)
            if together:
                for _ in range(tries):
                    for k, v in make.together().items():
                        if k in tools:
                            got.setdefault(k, []).append(v)
            else:
                calm = [k for k in tools if k not in LOUD]
                turns = [k for t in range(tries) for k in calm[t % max(1, len(calm)):] + calm[:t % max(1, len(calm))]]
                for k in LOUD:
                    if k in tools:
                        turns += [f"!{k}"] * (name != "size") + [k] * tries
                for k in turns:
                    if k == "!nomad":
                        let("nomad")
                        nomad_ready()
                    elif k == "!netdata":
                        let("netdata")
                        time.sleep(60)
                    elif len(wrong.get(k, [])) < 3 or got.get(k):
                        try:
                            got.setdefault(k, []).append(tools[k]())
                        except (Wrong, OSError, ValueError, subprocess.SubprocessError) as e:
                            wrong.setdefault(k, []).append(str(e)[:400])
        except Exception as e:
            wrong["row"] = [f"{type(e).__name__}: {str(e)[:400]}"]
        finally:
            if getattr(make, "after", None):
                make.after()
        results["rows"][name] = {"unit": unit, "got": got, "wrong": wrong}
        show = lambda v: " / ".join(show(x) for x in v) if isinstance(v, list) else f"{v * 1000:.1f}" if unit == "ms" else f"{v:.3g}"
        spread = lambda v: "" if isinstance(v[0], tuple) or len(v) < 2 else f" ({show(min(v))} to {show(max(v))})"
        print(f"{name:9} {unit:16} " + "  ".join(f"{k} {show(middle(v))}{spread(v)}" for k, v in got.items() if v), flush=True)
        for k, v in wrong.items():
            print(f"          WRONG {k} x{len(v)}: {v[0]}", flush=True)
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    target = o.out or out / (time.strftime("%Y%m%d-%H%M%S") + ".json")
    target.write_text(json.dumps(results, indent=1) + "\n")
    if o.local and any(row["wrong"] for row in results["rows"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
