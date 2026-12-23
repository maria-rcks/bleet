#!/usr/bin/env python3
"""One case for each fault that somebody once found in bleet. Every case failed before its fault was repaired.

  test/faults.py <machine> [case ...]     without a case: all of them but `power`, which cuts the machine's power

Runs on a throwaway machine that may send jobs to <machine>, may use sudo on both, and reaches it as `ssh worker`.
After a power cut `~/after-boot.sh` on the worker has to bring its network back, if anything is needed for that.
"""
import base64, glob, os, re, shutil, signal, subprocess, sys, tempfile, threading, time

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


def lost_output():
    # More than is kept.
    p = subprocess.Popen([*RUN, "--", "head -c 1200000000 /dev/zero; echo THE-END"], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    n = 0
    while b := p.stdout.read(1 << 20):
        n += len(b)
    err = p.stderr.read()
    check("lost-output", p.wait() == 0 and n == 1_200_000_008 or p.returncode == 125, f"code {p.returncode}, {n} of 1200000008 bytes: {err[-160:]!r}")


def full():
    p = subprocess.Popen([*RUN, "--", "sleep 5; for i in $(seq 3000); do echo row $i; sleep 0.001; done"], cwd=folder(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2)
    there("sudo fallocate -l $(df --output=avail -B1 /home | tail -1) /var/tmp/filler; sudo dd if=/dev/zero of=/var/tmp/filler2 bs=4k 2>/dev/null; true")
    time.sleep(12)
    there("sudo rm -f /var/tmp/filler /var/tmp/filler2")
    out, err = p.communicate(timeout=200)
    n = out.count("\n")
    check("full-disk", p.returncode == 0 and n == 3000 or p.returncode == 125, f"code {p.returncode}, {n} of 3000 rows: {err[-160:]!r}")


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


def power(rests=(1, 40)):
    """The machine loses its power right after a job ended, or after its results have rested a while."""
    for rest in rests:
        files = {f"source{i}.txt": "".join(f"{k}\n" for k in range(i * 1000)) for i in range(1, 6)}
        d = folder(**files)
        abandoned(d, "--back", ".", "--", "sleep 2; head -c 3000000 /dev/urandom > result.bin; sha256sum < result.bin > result.sum")
        id = waiting(d)
        time.sleep(2 + rest)
        if not reboot():
            check(f"power-{rest}", False, "the machine did not come back")
            return
        p = back(d, id)
        whole = all(text(f"{d}/{n}") == t for n, t in files.items())
        got = subprocess.run("sha256sum < result.bin | cmp - result.sum", shell=True, cwd=d, capture_output=True).returncode == 0
        check(f"power-{rest}", whole and (p.returncode == 0 and got or p.returncode != 0 and not os.path.exists(d + "/result.bin")), f"own files whole: {whole}, results whole: {got}, code {p.returncode}: {p.stderr[-250:]}")


def power_once():
    power((1,))


CASES = {f.__name__.replace("_", "-"): f for f in (secret, ignored, fake, steal, inject, profile, again, names, lost_output, full, changing, power, power_once)}
for name in sys.argv[2:] or [n for n in CASES if not n.startswith("power")]:
    try:
        CASES[name]()
    except (subprocess.SubprocessError, OSError, ValueError) as e:
        check(name, False, f"{type(e).__name__}: {str(e)[:300]}")
print(f"{len(bad)} faults: {' '.join(bad)}" if bad else "no faults")
sys.exit(1 if bad else 0)
