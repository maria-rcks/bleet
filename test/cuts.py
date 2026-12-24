#!/usr/bin/env python3
"""Breaks connections and agents while jobs run, and checks that nothing is lost, doubled or passed off as whole.

  test/cuts.py <machine> [sweep] [storm] [gone] [early] [--seed n]

Runs on a throwaway machine that may send jobs to <machine>, may use sudo here, and reaches it as `ssh worker`.
A job may fail when it has to, but only loudly: code 0 means that everything arrived.
"""
import hashlib, os, random, re, shutil, signal, subprocess, sys, tempfile, threading, time

if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
    sys.exit(__doc__)
ON = sys.argv[1]
WHAT = [a for a in sys.argv[2:] if a in ("sweep", "storm", "gone", "early")] or ["sweep", "storm", "gone", "early"]
SEED = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else int(time.time())
R = random.Random(SEED)
RUN = ["bleet", "run", "--on", ON, "--cores", "1", "--memory", "256m"]
# On whichever machine: one that starts twice does so on another one. This machine has to take jobs too.
ANY = ["bleet", "run", "--cores", "1", "--memory", "256m"]
bad, count = [], {}
lock = threading.Lock()


def kill_connections():
    """Every connection to an agent ends at once, as when a router forgets it."""
    subprocess.run(["sudo", "ss", "-K", "dport", "=", ":7117"], capture_output=True)


def silence(seconds):
    """Nothing gets through any more, and nobody is told."""
    for d in ("INPUT", "OUTPUT"):
        for p in ("--sport", "--dport"):
            subprocess.run(["sudo", "iptables", "-I", d, "-p", "tcp", p, "7117", "-j", "DROP"], check=True)
    time.sleep(seconds)
    for d in ("INPUT", "OUTPUT"):
        for p in ("--sport", "--dport"):
            subprocess.run(["sudo", "iptables", "-D", d, "-p", "tcp", p, "7117", "-j", "DROP"], check=True)


def there(cmd):
    return subprocess.run(["ssh", "-T", "worker", cmd], capture_output=True, text=True).stdout


def restart_agent():
    there("XDG_RUNTIME_DIR=/run/user/1000 systemctl --user restart bleet")


def judge(kind, p, ok, what, mark=None):
    """Code 0 has to be true. Anything else is a failure that was told, which is allowed but counted."""
    with lock:
        c = count.setdefault(kind, {"whole": 0, "told": 0})
        if p.returncode == 0:
            c["whole"] += 1
            if not ok:
                bad.append(f"{kind}: code 0, but {what}")
        else:
            c["told"] += 1
            if p.returncode != 125:
                bad.append(f"{kind}: code {p.returncode}: {p.stderr[-200:]!r}")
            c.setdefault("why", {}).setdefault(re.sub(rb"[0-9a-f]{10}", b"<id>", p.stderr.strip().split(b"\n")[-1])[:150].decode(errors="replace"), 0)
            c["why"][re.sub(rb"[0-9a-f]{10}", b"<id>", p.stderr.strip().split(b"\n")[-1])[:150].decode(errors="replace")] += 1


def folder():
    d = tempfile.mkdtemp(prefix="cuts-")
    open(d + "/seed", "w").write("x\n")
    return d


def results(k, big, run=RUN):
    """A job makes files and says what they are. They have to be here, all of them, or it has to say so."""
    d = folder()
    mark = f"/var/tmp/mark-{os.urandom(6).hex()}"
    p = subprocess.run([*run, "--back", "out", "--", f"set -e; echo ran >> {mark}; mkdir -p out/deep; head -c {big} /dev/urandom > out/big; for i in 1 2 3 4 5 6 7 8; do echo $i $RANDOM > out/deep/$i; done; cd out; find . -type f | sort | xargs sha256sum"],
                       cwd=d, capture_output=True, timeout=400)
    here = b"".join(hashlib.sha256(open(os.path.join(d, "out", n), "rb").read()).hexdigest().encode() + b"  " + n.encode() + b"\n" for n in sorted(["./big", *[f"./deep/{i}" for i in range(1, 9)]]) if os.path.exists(os.path.join(d, "out", n)))
    judge("results", p, here == p.stdout and here.count(b"\n") == 9, f"here {here.count(bytes([10]))} files, there {p.stdout.count(bytes([10]))}, same {here == p.stdout}")
    count_it = f"cat {mark} 2>/dev/null | wc -l; sudo rm -f {mark}"
    ran = str(int(there(count_it) or 0) + int(subprocess.run(count_it, shell=True, capture_output=True, text=True).stdout))
    with lock:
        if ran not in ("0", "1") or p.returncode == 0 and ran != "1":
            bad.append(f"results: the command ran {ran} times, code {p.returncode}")
        if p.returncode == 125 and ran == "1" and b"bleet back" not in p.stderr and b"Nobody knows" not in p.stderr:
            bad.append(f"results: it ran, and nobody said where the results are: {p.stderr[-300:]!r}")
        if any(x.startswith(".bleet-") for x in os.listdir(d)):
            bad.append(f"results: something half done was left: {os.listdir(d)}")
    shutil.rmtree(d)


def sent(k, files, size):
    """A folder that the machine has never seen. The job must find every file, whole, and none that is not ours."""
    d = folder()
    for i in range(files):
        os.makedirs(f"{d}/{i % 7}", exist_ok=True)
        open(f"{d}/{i % 7}/{i}", "wb").write(os.urandom(size) if i % 2 else b"%d %d\n" % (k, i) * (size // 12))
    look = "find . -type f | LC_ALL=C sort | xargs sha256sum"
    want = subprocess.run(["sh", "-c", look], cwd=d, capture_output=True).stdout
    p = subprocess.run([*RUN, "--", look], cwd=d, capture_output=True, timeout=400)
    judge("folder", p, p.stdout == want, f"the job saw {p.stdout.count(bytes([10]))} of {files + 1} files, or other ones")
    shutil.rmtree(d)


def typed(k, lines, pause):
    """Numbered lines go in slowly or fast. The job must see every one of them, once and in order."""
    d = folder()
    p = subprocess.Popen([*RUN, "--stdin", "--", "cat > got; wc -l < got; sha256sum < got"], cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    h = hashlib.sha256()

    def feed():
        try:
            if pause:
                for i in range(lines):
                    b = b"%d %d\n" % (k, i)
                    p.stdin.write(b), p.stdin.flush(), h.update(b)
                    time.sleep(pause)
            else:
                b = b"".join(b"%d %d\n" % (k, i) for i in range(lines))
                h.update(b), p.stdin.write(b)
            p.stdin.close()
        except BrokenPipeError:
            pass
    t = threading.Thread(target=feed)
    t.start()
    p.stdin_ = p.stdin
    out = p.stdout.read()
    p.stderr_text = p.stderr.read()
    p.wait(400), t.join()

    class Done:
        returncode, stderr = p.returncode, p.stderr_text
    want = b"%d\n%s  -\n" % (lines, h.hexdigest().encode())
    judge("input", Done, out == want, f"the job saw {out[:20]!r} of {lines} lines")
    shutil.rmtree(d)


def printed(k, lines):
    d = folder()
    p = subprocess.run([*RUN, "--", f"for i in $(seq {lines}); do echo {k} $i; sleep 0.01; done"], cwd=d, capture_output=True, timeout=400)
    judge("output", p, p.stdout == b"".join(b"%d %d\n" % (k, i) for i in range(1, lines + 1)), f"{p.stdout.count(bytes([10]))} of {lines} lines")
    shutil.rmtree(d)


def sweep():
    """One break per job, a little later each time, from before the first word to after the last."""
    for name, job, end, step in (("folder", lambda k: sent(k, 60, 400_000), 0.6, 0.0075), ("results", lambda k: results(k, 3_000_000), 0.75, 0.0075), ("anywhere", lambda k: results(k, 300_000, ANY), 0.5, 0.0075), ("input", lambda k: typed(k, 4000, 0), 0.4, 0.008)):
        for restart in (False, True):
            n = int(end / step) if not restart else 24
            for i in range(n):
                t = threading.Thread(target=job, args=(i,))
                t.start()
                time.sleep(i * (step if not restart else end / n))
                (restart_agent if restart else kill_connections)()
                t.join()
        print(f"sweep over {name}: {count.get({'anywhere': 'results'}.get(name, name))}", flush=True)


def storm():
    """Many jobs at once, and breaks of every kind at any time."""
    stop = time.time() + 75
    jobs = []
    k = 1000

    def many(f, *a):
        nonlocal k
        while time.time() < stop:
            k += 1
            f(k, *a)
    for f, *a in ((results, 40_000_000), (results, 200_000), (results, 200_000, ANY), (sent, 300, 100_000), (typed, 500, 0.01), (typed, 300_000, 0), (typed, 60, 0.1), (printed, 400)):
        t = threading.Thread(target=many, args=(f, *a))
        t.start()
        jobs.append(t)
    while time.time() < stop:
        time.sleep(R.uniform(0.05, 3))
        x = R.random()
        if x < .72:
            kill_connections()
        elif x < .88:
            restart_agent()
        else:
            silence(R.choice([1, 4, 19]))
    [t.join() for t in jobs]
    print(f"storm: {count}", flush=True)


def gone():
    """The caller itself is killed. Its results wait, and a job that it typed into does not end as if all was well."""
    d = folder()
    p = subprocess.Popen([*RUN, "--back", "out", "--", "sleep 1; mkdir out; echo result > out/r"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(0.6), p.send_signal(signal.SIGKILL), p.wait()
    time.sleep(2)
    restart_agent()
    time.sleep(2)
    notes = [n[5:15] for n in os.listdir(os.path.expanduser("~/.cache/bleet")) if n.startswith("back-") and n.endswith(".json")]
    got = [subprocess.run(["bleet", "back", n], capture_output=True, text=True) for n in notes]
    if not os.path.exists(d + "/out/r") or open(d + "/out/r").read() != "result\n":
        bad.append(f"gone: bleet back did not bring it: {[(g.returncode, g.stderr[-150:]) for g in got]}")
    again = [subprocess.run(["bleet", "back", n], capture_output=True, text=True).returncode for n in notes]
    if 0 in again:
        bad.append("gone: the results came twice")
    name = "half" + os.urandom(3).hex()
    mark = f"/var/tmp/mark-{name}"
    p = subprocess.Popen([*RUN, "--stdin", "--name", name, "--", f"cat > got; echo whole > {mark}"], cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    p.stdin.write(b"half of it\n"), p.stdin.flush()
    time.sleep(1), p.send_signal(signal.SIGKILL), p.wait()
    for _ in range(100):
        time.sleep(2)
        line = [x for x in subprocess.run(["bleet", "ps", "--all"], capture_output=True, text=True).stdout.split("\n") if name in x]
        if line and "running" not in line[0]:
            break
    if there(f"cat {mark} 2>/dev/null; sudo rm -f {mark}").strip():
        bad.append("gone: a job took half an input for a whole one")
    if not line or "failed" not in line[0]:
        bad.append(f"gone: the job with half an input is {line[0][:60] if line else 'unknown'}")
    print("gone:", line[0][:60] if line else "no such job", flush=True)
    shutil.rmtree(d)


def early():
    """Interrupted at every moment of its start. Nothing may go on alone."""
    d = folder()
    name = "early" + os.urandom(3).hex()
    codes = {}
    for i in range(150):
        p = subprocess.Popen([*RUN, "--name", name, "--", "sleep 60"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(i % 75 * 0.0012), p.send_signal(signal.SIGINT)
        try:
            codes[p.wait(20)] = codes.get(p.wait(), 0) + 1
        except subprocess.TimeoutExpired:
            bad.append("early: an interrupted job goes on"), p.kill()
    time.sleep(2)
    left = [x for x in subprocess.run(["bleet", "ps"], capture_output=True, text=True).stdout.split("\n") if name in x]
    if left:
        bad.append(f"early: {len(left)} go on although their caller was interrupted")
    # -2 is a caller that was interrupted before it had asked anybody.
    if set(codes) - {130, -2}:
        bad.append(f"early: codes {codes}")
    print("early:", codes, flush=True)
    shutil.rmtree(d)


print("seed", SEED, flush=True)
for w in WHAT:
    {"sweep": sweep, "storm": storm, "gone": gone, "early": early}[w]()
print(f"{len(bad)} faults")
for b in bad[:20]:
    print(" ", b)
sys.exit(1 if bad else 0)
