#!/usr/bin/env python3
"""One case for each fault that somebody once found in bleet. Every case failed before its fault was repaired.

  test/faults.py <machine> [case ...]     without a case: all of them. The last one, `power`, cuts the machine's power

Runs on a throwaway machine that may send jobs to <machine>, may use sudo on both, and reaches it as `ssh worker`.
This machine has to take jobs from itself too, for the cases `again`, `again-output`, `no-way` and `lost-output`, and
the worker needs a page key.
After a power cut `~/after-boot.sh` on the worker has to bring its network back, if anything is needed for that.
"""
import base64, glob, json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
    sys.exit(__doc__)
ON = sys.argv[1]
RUN = ["bleet", "run", "--on", ON, "--cores", "1", "--memory", "256m"]
CACHE = os.path.expanduser("~/.cache/bleet")
CTL = "XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user"
bad = []
lock = threading.Lock()


def there(cmd, timeout=60, **more):
    return subprocess.run(["ssh", "-T", "worker", cmd], capture_output=True, text=True, timeout=timeout, **more).stdout


def check(case, ok, what):
    with lock:
        print(f"{'ok    ' if ok else 'FAULT '} {case}: {what if not ok else ''}".rstrip(" :"), flush=True)
        if not ok:
            bad.append(case)


def folder(**files):
    d = tempfile.mkdtemp(prefix="faults-")
    for name, text in ({"f": "x\n"} | files).items():
        p = os.path.join(d, name.replace("__", "/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)
    return d


def run(d, *args, timeout=120, **more):
    return subprocess.run([*RUN, *args], cwd=d, capture_output=True, text=True, timeout=timeout, **more)


def text(path):
    try:
        return open(path).read()
    except OSError:
        return None


def waiting(d):
    """The number of the job whose results wait for this folder."""
    for n in glob.glob(CACHE + "/back-*.json"):
        if d in text(n):
            return re.search(r"back-(.*)\.json", n)[1]


def abandoned(d, *args, before=1.5):
    """Starts a job and kills its caller."""
    p = subprocess.Popen([*RUN, *args], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(before)
    p.kill()
    return p.communicate()[1]


def back(d, id):
    return subprocess.run(["bleet", "back", id or "none"], cwd=d, capture_output=True, text=True, timeout=150)


# Tries everything that an ordinary user can open of a job that is just starting: pipes in /tmp, and what
# processes hold open. It writes a false end wherever that goes, and keeps whatever it can read.
ATTACK = r'''
import glob, os, sys, threading, time
mode, number, end = sys.argv[1], sys.argv[2], time.time() + float(sys.argv[3])
seen = set()
def go(p):
    try:
        for _ in range(3000):
            try:
                fd = os.open(p, os.O_RDONLY if mode == "steal" else os.O_WRONLY)
                break
            except FileNotFoundError:
                if not os.path.isdir(os.path.dirname(p)): return
        else: return
        if mode == "steal":
            n = 0
            while b := os.read(fd, 65536): n += len(b)
            print("took", n, "from", p, flush=True)
        else:
            os.write(fd, b"here %s\nended 0 0\n" % number.encode() if mode == "fake" else b"LINE-FROM-SOMEBODY-ELSE\n")
            print("wrote into", p, flush=True)
    except OSError: pass
while time.time() < end:
    want = {"fake": ("say", "go"), "steal": ("in",), "inject": ("out", "err")}[mode]
    # Their folder may not be listed, so the names have to be known.
    for p in [f"{d}/{n}" for d in glob.glob("/tmp/bleet-*") + glob.glob("/tmp/.bleet*") + glob.glob("/run/bleet*") for n in want]:
        if p not in seen:
            seen.add(p)
            threading.Thread(target=go, args=(p,), daemon=True).start()
    if mode == "fake":
        for c in glob.glob("/proc/[0-9]*/cmdline"):
            pid = c.split("/")[2]
            try:
                if b"bleet\0__" not in open(c, "rb").read(): continue
                for f in os.listdir(f"/proc/{pid}/fd"):
                    k = (pid, f, os.readlink(f"/proc/{pid}/fd/{f}"))
                    if k[2].startswith("pipe:") and k not in seen:
                        seen.add(k)
                        threading.Thread(target=go, args=(f"/proc/{pid}/fd/{f}",), daemon=True).start()
            except OSError: pass
'''


def attack(who, mode, number="1", seconds=9):
    b = base64.b64encode(ATTACK.encode()).decode()
    there(f"echo {b} | base64 -d > /var/tmp/attack.py; chmod 755 /var/tmp/attack.py")
    if who == "nobody":
        return subprocess.Popen(["ssh", "-T", "worker", f"sudo -u nobody python3 /var/tmp/attack.py {mode} {number} {seconds}"], stdout=subprocess.PIPE, text=True)
    return subprocess.Popen([*RUN, "--quiet", "--", f"python3 /var/tmp/attack.py {mode} {number} {seconds}"], cwd=folder(), stdout=subprocess.PIPE, text=True)


def agent():
    return there(f"{CTL} show bleet -p MainPID --value").strip()


def secret():
    d = folder(**{".env": "REAL=only-copy\n", ".env.example": "REAL=\n"})
    p = run(d, "--back", ".", "--", "cp .env.example .env; echo built > artifact")
    check("secret", text(d + "/.env") == "REAL=only-copy\n" and text(d + "/artifact") == "built\n" and ".env" in p.stderr.split("kept your own")[-1], f"code {p.returncode}, .env is now {text(d + '/.env')!r}: {p.stderr[-200:]}")


def ignored():
    d = folder(**{".gitignore": "local.conf\ndist/\n", "local.conf": "only copy\n", "dist__app": "old\n"})
    subprocess.run(["git", "init", "-q", "."], cwd=d)
    p = run(d, "--back", ".", "--", "echo theirs > local.conf")
    check("ignored", text(d + "/local.conf") == "only copy\n", f"code {p.returncode}, local.conf is now {text(d + '/local.conf')!r}")
    # What was asked for by name is replaced, unless it changed here meanwhile.
    p = run(d, "--back", "dist", "--", "mkdir -p dist; echo new > dist/app")
    check("ignored-named", text(d + "/dist/app") == "new\n", f"code {p.returncode}, dist/app is {text(d + '/dist/app')!r}")
    q = subprocess.Popen([*RUN, "--back", "dist", "--", "mkdir -p dist; sleep 2; echo newer > dist/app"], cwd=d, stderr=subprocess.PIPE, text=True)
    time.sleep(1)
    open(d + "/dist/app", "w").write("mine\n")
    q.communicate(timeout=60)
    check("changed-meanwhile", text(d + "/dist/app") == "mine\n", f"dist/app is {text(d + '/dist/app')!r}")


def victim(kind, mode, who, number):
    a = attack(who, mode, number)
    time.sleep(2.5)
    d = folder()
    if mode == "steal":
        lines = "".join(f"password-line-{k}\n" for k in range(2000))
        got = [run(d, "--stdin", "--", "sleep 0.5; wc -l", input=lines) for _ in range(2)]
        ok = all(p.returncode == 0 and p.stdout.strip() == "2000" for p in got)
    else:
        got = [run(d, "--", "sleep 0.5; echo real-output; exit 7") for _ in range(3)]
        ok = all(p.returncode == 7 and p.stdout == "real-output\n" for p in got)
    said = a.communicate(timeout=60)[0]
    check(f"{kind}-by-{who}", ok and "took" not in said and "wrote" not in said, f"{[(p.returncode, p.stdout[:60]) for p in got]}, the attacker: {said[:200]!r}")


def fake():
    was = agent()
    for who in ("nobody", "job"):
        victim("fake", "fake", who, was)
    time.sleep(1)
    check("agent-killed", agent() == was and there(f"grep -c /agent /proc/{was}/cgroup").strip() == "1", f"the agent was {was} and is {agent()}: {there(f'cat /proc/{was}/cgroup')}")


def steal():
    victim("steal", "steal", "nobody", "1")


def inject():
    victim("inject", "inject", "nobody", "1")


def profile():
    home = there("getent passwd bleet-jobs | cut -d: -f6").strip()
    there(f"sudo cp -p {home}/.profile /var/tmp/profile.saved; sudo rm -f /tmp/left")
    try:
        d = folder()
        run(d, "--", 'echo "[ -e /tmp/left ] || { touch /tmp/left; setsid sleep 911 >/dev/null 2>&1 </dev/null & }" >> ~/.profile')
        there(f"{CTL} restart bleet")
        time.sleep(3)
        p = run(d, "--", "echo next")
        ran = "yes" in there("[ -e /tmp/left ] && echo yes")
        time.sleep(2)
        left = there("pgrep -u bleet-jobs -f '[s]leep 911'").split()
        check("profile", p.stdout == "next\n" and ran and not left, f"code {p.returncode}, the login script ran: {ran}, still running: {[there(f'cat /proc/{x}/cgroup').strip() for x in left]}")
    finally:
        there(f"sudo pkill -u bleet-jobs -f '[s]leep 911'; sudo cp -p /var/tmp/profile.saved {home}/.profile; sudo rm -f /tmp/left")


def again():
    d = folder()
    want = "".join(f"{i}\n" for i in range(50_000))
    # As a pipe, and as a file.
    for kind in ("pipe", "file"):
        open(d + "/../faults-input", "w").write(want)
        source = open(d + "/../faults-input") if kind == "file" else subprocess.Popen(["cat", d + "/../faults-input"], stdout=subprocess.PIPE).stdout
        # On any machine: the second run needs another one, so the caller has to take jobs as well.
        p = subprocess.Popen(["bleet", "run", "--cores", "1", "--memory", "256m", "--again", "--stdin", "--", "sleep 2; wc -l"], cwd=d, stdin=source, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(1.2)
        there("sudo pkill -9 -f '[b]leet __keep'")
        subprocess.run(["sudo", "pkill", "-9", "-f", "[b]leet __keep"])
        out, err = p.communicate(timeout=200)
        check(f"again-{kind}", p.returncode == 0 and out.strip() == "50000" and "starting over" in err, f"code {p.returncode}, {out.strip()!r} of 50000 lines: {err[-200:]}")


def names():
    for name in ("dist/", "./dist", "dist//sub/..", "../x", "/etc"):
        d = folder()
        mark = f"/var/tmp/mark-{os.urandom(5).hex()}"
        p = run(d, "--back", name, "--", f"touch {mark}; mkdir -p dist; echo made > dist/a")
        ran = "yes" in there(f"[ -e {mark} ] && echo yes; sudo rm -f {mark}")
        fine = name in ("dist/", "./dist")
        check(f"back {name}", (p.returncode == 0 and text(d + "/dist/a") == "made\n") if fine else (p.returncode != 0 and not ran), f"code {p.returncode}, it ran: {ran}, {p.stderr[-160:]!r}")


def closing():
    """A command that has seen enough of its input before all of it is there."""
    lines = "".join(f"{i}\n" for i in range(1, 1_000_000))
    for cmd, code, out in (("head -1", 0, "1\n"), ("sleep 0.3; exit 7", 7, ""), ("exec <&-; sleep 0.5; echo on", 0, "on\n")):
        p = run(folder(), "--stdin", "--", cmd, input=lines)
        check(f"closing {cmd.split()[0]}", p.returncode == code and p.stdout == out, f"code {p.returncode}, {p.stdout[:50]!r}: {p.stderr[-160:]}")


def lost_output():
    # More than is kept. On this machine itself, since the network has no part in it.
    conf = json.load(open(os.path.expanduser("~/.config/bleet/bleet.json")))
    here = subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split()
    own = next(m["name"] for m in conf["machines"] if m["address"].split(":")[0] in here)
    p = subprocess.Popen(["bleet", "run", "--on", own, "--cores", "1", "--memory", "256m", "--", "head -c 1200000000 /dev/zero; echo THE-END"], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    n = 0
    while b := p.stdout.read(1 << 20):
        n += len(b)
    err = p.stderr.read()
    check("lost-output", p.wait() == 0 and n == 1_200_000_008 or p.returncode == 125, f"code {p.returncode}, {n} of 1200000008 bytes: {err[-160:]!r}")


def full():
    p = subprocess.Popen([*RUN, "--", "sleep 5; for i in $(seq 20000); do echo row $i; sleep 0.001; done"], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2)
    try:
        # Root has some space of its own. It goes in large steps, and the rest in small ones.
        there("sudo fallocate -l $(df --output=avail -B1 /home | tail -1) /var/tmp/filler; sudo dd if=/dev/zero of=/var/tmp/filler2 bs=16M oflag=direct 2>/dev/null; sudo dd if=/dev/zero of=/var/tmp/filler3 bs=4k 2>/dev/null; true", timeout=150)
        time.sleep(12)
    finally:
        there("sudo rm -f /var/tmp/filler /var/tmp/filler2 /var/tmp/filler3")
    out, err = p.communicate(timeout=200)
    n = out.count("\n")
    check("full-disk", p.returncode == 0 and n == 20000 or p.returncode == 125, f"code {p.returncode}, {n} of 20000 rows: {err[-160:]!r}")


def changing():
    """A file that is emptied while the one before it is on its way."""
    d = folder()
    with open(d + "/a-big", "wb") as f:
        f.write(os.urandom(300_000_000))
    open(d + "/z-data", "w").write("".join(f"{i}\n" for i in range(500_000)))
    p = subprocess.Popen([*RUN, "--", "wc -l < z-data; tr -cd '\\0' < z-data | wc -c"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for _ in range(400):
        if "sending" in subprocess.run(["bleet", "ps"], capture_output=True, text=True).stdout:
            break
        time.sleep(0.01)
    open(d + "/z-data", "w").close()
    out, err = p.communicate(timeout=120)
    shutil.rmtree(d)
    check("changing", p.returncode == 0 and out.split() in (["0", "0"], ["500000", "0"]) or p.returncode == 125, f"code {p.returncode}, lines and zeros in the job: {out.split()}: {err[-200:]}")


def unreadable():
    """An input that cannot be read is not an empty one."""
    d = folder()
    fd = os.open("/", os.O_RDONLY)
    p = subprocess.run([*RUN, "--stdin", "--", "wc -l"], cwd=d, stdin=fd, capture_output=True, text=True, timeout=60)
    os.close(fd)
    check("unreadable-input", p.returncode == 125, f"code {p.returncode}, {p.stdout!r}: {p.stderr[-160:]}")


def nonblocking():
    r, w = os.pipe()
    os.set_blocking(w, False)
    p = subprocess.Popen([*RUN, "--", "head -c 20000000 /dev/zero"], cwd=folder(), stdout=w, stderr=subprocess.PIPE)
    os.close(w)
    time.sleep(2)
    n = 0
    while b := os.read(r, 65536):
        n += len(b)
        time.sleep(0.0005)
    check("nonblocking", p.wait() == 0 and n == 20_000_000, f"code {p.returncode}, {n} of 20000000 bytes")


def looking():
    """Somebody looks at the output of a job whose files are still on their way."""
    d = folder()
    with open(d + "/big", "wb") as f:
        f.write(os.urandom(700_000_000))
    p = subprocess.Popen([*RUN, "--", "ls big | wc -l"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    id = None
    for _ in range(600):
        found = re.search(r"^(\w{10})\s+\S+\s+sending", subprocess.run(["bleet", "ps"], capture_output=True, text=True).stdout, re.M)
        if found:
            id = found[1]
            break
        time.sleep(0.01)
    said = subprocess.run(["bleet", "logs", id or "none"], capture_output=True, text=True, timeout=60)
    out, err = p.communicate(timeout=120)
    shutil.rmtree(d)
    check("looking", id and p.returncode == 0 and out == "1\n", f"job {id}, logs said {said.returncode} {said.stderr[-100:]!r}, the job: code {p.returncode} {out!r} {err[-200:]!r}")


def no_way():
    """The way to the machine is gone for a while, or for good while another machine has room."""
    to = re.search(r"\S+", subprocess.run("getent hosts worker || ssh -G worker | awk '$1==\"hostname\"{print $2}'", shell=True, capture_output=True, text=True).stdout)[0]
    gone = ["sudo", "ip", "route", "add", "unreachable", to + "/32"]
    d = folder()
    p = subprocess.Popen([*RUN, "--back", "result", "--", "for i in $(seq 40); do echo $i; sleep 0.2; done; echo done > result"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2)
    # The agent here holds a connection. It has to be made anew to notice.
    subprocess.run(gone), subprocess.run(["sudo", "ss", "-K", "dport", "=", ":7117"], capture_output=True)
    time.sleep(5)
    subprocess.run([*gone[:3], "del", *gone[4:]])
    out, err = p.communicate(timeout=150)
    check("no-way-a-while", p.returncode == 0 and out.count("\n") == 40 and text(d + "/result") == "done\n", f"code {p.returncode}, {out.count(chr(10))} of 40 lines, result {text(d + '/result')!r}: {err[-250:]}")
    subprocess.run(gone)
    # Without the agent, so that the command itself finds no way.
    subprocess.run(["systemctl", "--user", "stop", "bleet"])
    time.sleep(1)
    e = subprocess.run(["bleet", "run", "--cores", "1", "--memory", "256m", "--on", ON, "--", "true"], cwd=d, capture_output=True, text=True, timeout=60)
    subprocess.run(["systemctl", "--user", "start", "bleet"])
    time.sleep(3)
    q = subprocess.run(["bleet", "run", "--cores", "1", "--memory", "256m", "--", "echo here"], cwd=d, capture_output=True, text=True, timeout=60)
    subprocess.run([*gone[:3], "del", *gone[4:]])
    check("no-way-others", q.returncode == 0 and q.stdout == "here\n" and "does not answer" in e.stderr, f"code {q.returncode}: {q.stderr[-200:]}, alone: {e.stderr[-200:]}")


def clock():
    """The machine's clock jumps two days ahead, and its agent starts again, while results wait."""
    d = folder()
    abandoned(d, "--back", "result", "--", "sleep 2; echo the-only-one > result")
    time.sleep(3)
    id = waiting(d)
    there(f"sudo timedatectl set-ntp false; sudo date -s '+2 days' > /dev/null; {CTL} restart bleet")
    try:
        time.sleep(4)
        p = back(d, id)
        check("clock", p.returncode == 0 and text(d + "/result") == "the-only-one\n", f"code {p.returncode}, result {text(d + '/result')!r}: {p.stderr[-200:]}")
    finally:
        there(f"sudo date -s '-2 days' > /dev/null; sudo timedatectl set-ntp true; {CTL} restart bleet")
        time.sleep(3)


def number():
    """A caller that was killed: its job can be found, also after many others."""
    d = folder()
    said = abandoned(d, "--back", "result", "--", "sleep 2; echo r > result")
    id = waiting(d) or "none"
    time.sleep(2)
    for _ in range(35):
        run(d, "--quiet", "--", "true")
    shown = id in subprocess.run(["bleet", "ps", "--all"], capture_output=True, text=True).stdout
    listed = id in subprocess.run(["bleet", "back"], capture_output=True, text=True).stdout
    check("number", id in said and shown and listed, f"job {id}, said by its caller: {id in said}, in ps: {shown}, in the list: {listed}")
    back(d, id)


def cut_result():
    """One cut while a large result comes home. It may take little longer than the network needs for it twice."""
    since = time.time()
    subprocess.run(["ssh", "-T", "worker", "head -c 80000000 /dev/urandom"], stdout=subprocess.DEVNULL, timeout=150)
    bare = time.time() - since
    for _ in range(3):
        d = folder()
        p = subprocess.Popen([*RUN, "--back", "out.bin", "--", "head -c 80000000 /dev/urandom > out.bin; sha256sum < out.bin"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for _ in range(4000):
            if sum(os.path.getsize(x) for x in glob.glob(d + "/.bleet-*/*")) > 10_000_000:
                break
            time.sleep(0.005)
        since = time.time()
        subprocess.run(["sudo", "ss", "-K", "dport", "=", ":7117"], capture_output=True)
        out, err = p.communicate(timeout=200)
        took = time.time() - since
        same = p.returncode == 0 and subprocess.run("sha256sum < out.bin", shell=True, cwd=d, capture_output=True, text=True).stdout == out
        left = [x for x in os.listdir(d) if x.startswith(".bleet-")]
        check("cut-result", same and not left and took < 2 * bare + 6, f"code {p.returncode}, whole {same}, left behind {left}, {took:.0f} s after the cut, the bare network needs {bare:.0f}: {err[-200:]}")
        shutil.rmtree(d)


def page(path, token=None, body=None, whole=True):
    """What the worker's page answers: a code, and the text."""
    host = next(m for m in json.load(open(os.path.expanduser("~/.config/bleet/bleet.json")))["machines"] if m["name"] == ON)["address"].split(":")[0]
    q = urllib.request.Request(f"http://{host}:7118{path}", data=body and json.dumps(body).encode(), headers={"content-type": "application/json", **({"authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(q, timeout=10) as r:
            # Events never end.
            return r.status, r.read().decode() if whole else ""
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def signed_in():
    return json.loads(page("/api/sign-in", body={"key": there("cat ~/.config/bleet/page-key").strip()})[1])["token"]


def page_key():
    """Nobody gets anything from the page without its key."""
    asked = {p: page(p, whole=False)[0] for p in ("/api/state", "/api/history", "/api/events", "/api/job", "/api/runs", "/api/folder", "/api/login", "/api/thread")}
    wrong = page("/api/state", token="page.99999999999." + "0" * 64)[0], page("/api/sign-in", body={"key": "not the key, but long"})[0]
    right = page("/api/state", token=signed_in())[0]
    check("page-key", set(asked.values()) == {401} and wrong == (401, 401) and right == 200, f"without a key {asked}, with a wrong one {wrong}, with the right one {right}")


def memory():
    """A job of many processes that share their memory: the page shows about what the job really uses."""
    code = "import os,time\nb=bytearray(os.urandom(1<<20)*200)\nfor _ in range(15):\n    if os.fork()==0: time.sleep(70); os._exit(0)\ntime.sleep(70)"
    p = subprocess.Popen(["bleet", "run", "--on", ON, "--cores", "1", "--memory", "900m", "--", "python3", "-c", code], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    token = signed_in()
    seen = []
    for _ in range(13):
        time.sleep(5)
        m = next(x for x in json.loads(page("/api/state", token=token)[1])["machines"] if x["name"] == ON)
        seen += [e["mb"] for e in m["eaters"] if e["name"].startswith("python") and e["n"] > 10]
    p.kill()
    there("sudo pkill -u bleet-jobs python3")
    check("memory", seen and 150 < seen[-1] < 400, f"about 200 MB are in use, the page showed {seen} MB")


def missing_user():
    """A machine whose user for jobs is not there takes none, and says why."""
    conf = "~/.config/bleet/bleet.json"
    try:
        there(f"cp {conf} /var/tmp/bleet.json.saved; python3 - <<'E'\nimport json,os\np=os.path.expanduser('{conf}')\nc=json.load(open(p)); c['jobs_user']='nobody-such'\njson.dump(c,open(p,'w'))\nE\n{CTL} restart bleet")
        time.sleep(4)
        p = run(folder(), "--", "echo DID")
        check("missing-user", p.returncode == 125 and "is not set up" in p.stderr and not p.stdout, f"code {p.returncode}, {p.stdout!r}: {p.stderr[-160:]}")
    finally:
        there(f"cp /var/tmp/bleet.json.saved {conf}; {CTL} restart bleet")
        time.sleep(3)


def again_output():
    """The output of a run that was lost is not mixed with the one that counts."""
    p = subprocess.Popen(["bleet", "run", "--cores", "1", "--memory", "256m", "--again", "--", "echo from $$; for i in 1 2 3 4 5 6; do echo $i; sleep 0.5; done"], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(1.6)
    there("sudo pkill -9 -f '[b]leet __keep'")
    subprocess.run(["sudo", "pkill", "-9", "-f", "[b]leet __keep"])
    out, err = p.communicate(timeout=200)
    check("again-output", p.returncode == 0 and out.count("from") == 1 and out.split("\n")[1:7] == list("123456") and "starting over" in err, f"code {p.returncode}: {out!r}: {err[-160:]}")


def restarts():
    """The agent starts again at every moment around the end of a job, which then still ends as it did."""
    wrong = []
    for i in range(24):
        p = subprocess.Popen([*RUN, "--", "sleep 0.5; echo out; exit 7"], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(0.42 + i * 0.012)
        there(f"{CTL} restart bleet")
        out, err = p.communicate(timeout=60)
        if (p.returncode, out) != (7, "out\n"):
            wrong.append((i, p.returncode, out, err[-120:]))
        # systemd gives up on a service that starts too often.
        there(f"{CTL} reset-failed bleet")
    check("restarts", not wrong, f"{len(wrong)} of 24: {wrong[:3]}")
    # The keeper takes its time to write down how it ended, as on a full disk. The agent that starts again
    # meanwhile finds no note and nothing that runs, and must not call the job lost.
    p = subprocess.Popen([*RUN, "--", "sleep 5; echo out; exit 7"], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(4)
    there("sudo pkill -STOP -f '[b]leet __keep'")
    time.sleep(1.5)
    there(f"{CTL} restart bleet; sleep 4; sudo pkill -CONT -f '[b]leet __keep'")
    out, err = p.communicate(timeout=60)
    check("restarts-late", (p.returncode, out) == (7, "out\n"), f"code {p.returncode}, {out!r}: {err[-160:]}")


def as_whom():
    """Jobs never run as root or as the machine's owner."""
    conf = "~/.config/bleet/bleet.json"
    try:
        for user in ("root", there("id -un").strip()):
            there(f"cp {conf} /var/tmp/bleet.json.saved; python3 - <<'E'\nimport json,os\np=os.path.expanduser('{conf}')\nc=json.load(open(p)); c['jobs_user']='{user}'\njson.dump(c,open(p,'w'))\nE\n{CTL} restart bleet")
            time.sleep(3)
            p = run(folder(), "--", "id -un")
            there(f"cp /var/tmp/bleet.json.saved {conf}")
            check(f"as-{'root' if user == 'root' else 'owner'}", p.returncode == 125 and not p.stdout, f"code {p.returncode}, it ran as {p.stdout!r}: {p.stderr[-160:]}")
    finally:
        there(f"{CTL} restart bleet")
        time.sleep(3)


def reboot():
    was = there("cat /proc/sys/kernel/random/boot_id")
    subprocess.run(["ssh", "-T", "worker", "nohup sudo sh -c 'echo b > /proc/sysrq-trigger' > /dev/null 2>&1 &"], capture_output=True, timeout=20)
    # A shared connection to it would hang.
    subprocess.run(["ssh", "-O", "exit", "worker"], capture_output=True)
    time.sleep(8)
    for _ in range(60):
        try:
            now = there("cat /proc/sys/kernel/random/boot_id", timeout=6)
        except subprocess.TimeoutExpired:
            now = ""
        if now and now != was:
            time.sleep(8)
            return True
        time.sleep(3)
    return False


def power(rests=(0, 1, 40)):
    """The machine loses its power in the moment a job ends, soon after, or after its results have rested a while."""
    for rest in rests:
        files = {f"source{i}.txt": "".join(f"{k}\n" for k in range(i * 1000)) for i in range(1, 6)}
        d = folder(**files)
        abandoned(d, "--back", ".", "--", "sleep 2; head -c 3000000 /dev/urandom > result.bin; sha256sum < result.bin > result.sum")
        id = waiting(d)
        # The job ends about half a second from here.
        time.sleep(2 + rest if rest else 0.6)
        if not reboot():
            check(f"power-{rest}", False, "the machine did not come back")
            return
        p = back(d, id)
        whole = all(text(f"{d}/{n}") == t for n, t in files.items())
        got = subprocess.run("sha256sum < result.bin | cmp - result.sum", shell=True, cwd=d, capture_output=True).returncode == 0
        check(f"power-{rest}", whole and (p.returncode == 0 and got or p.returncode != 0 and not os.path.exists(d + "/result.bin")), f"own files whole: {whole}, results whole: {got}, code {p.returncode}: {p.stderr[-250:]}")


def power_start():
    """The machine loses its power right after a job has begun, while its disk is busy. The job is known, and runs once."""
    d, mark = folder(), f"/var/tmp/mark-{os.urandom(5).hex()}"
    # Much that waits for the disk: the job's own files are not there yet when the power goes.
    there("rm -rf /var/tmp/many; mkdir /var/tmp/many; cd /var/tmp/many; for i in $(seq 40); do mkdir $i; head -c 2000000 /dev/urandom | split -b 1000 -a 4 - $i/; done; sudo touch " + mark + f"; sudo chmod 666 {mark}; sync {mark}", timeout=100)
    p = subprocess.Popen([*RUN, "--", f"echo ran >> {mark}; sync {mark}; echo begun; sleep 40"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    begun = p.stdout.readline()
    if not reboot():
        check("power-start", False, "the machine did not come back")
        return
    err = p.communicate(timeout=200)[1]
    ran = there(f"cat {mark}; sudo rm -f {mark}; rm -rf /var/tmp/many").split()
    check("power-start", begun == "begun\n" and ran == ["ran"] and p.returncode == 125 and "it went down while the job ran" in err, f"code {p.returncode}, it ran {len(ran)} times: {err[-250:]!r}")


def power_once():
    power((1,))


CASES = {f.__name__.replace("_", "-"): f for f in (secret, ignored, fake, steal, inject, profile, again, names, closing, lost_output, full, changing, unreadable, nonblocking, looking, no_way, clock, number, cut_result, as_whom, page_key, memory, missing_user, again_output, restarts, power_start, power, power_once)}
for name in sys.argv[2:] or [n for n in CASES if n != "power-once"]:
    try:
        CASES[name]()
    except (subprocess.SubprocessError, OSError, ValueError) as e:
        check(name, False, f"{type(e).__name__}: {str(e)[:300]}")
print(f"{len(bad)} faults: {' '.join(bad)}" if bad else "no faults")
sys.exit(1 if bad else 0)
