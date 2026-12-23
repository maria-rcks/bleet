#!/usr/bin/env python3
"""The safety claims of the README and DESIGN.md, each tried against a running agent.

  test/safety.py <machine>

Runs on a throwaway machine that may send jobs to <machine>, may use sudo here, and reaches it as `ssh worker`
with the user that its agent runs as. It copies this machine's key there for a moment, so never use it with
machines you care about.
"""
import json, os, shutil, socket, subprocess, sys, tempfile, threading, time

ON = sys.argv[1]
CONF = os.path.expanduser(os.environ.get("BLEET_CONFIG", "~/.config/bleet"))
LIST = json.load(open(CONF + "/bleet.json"))
ME = next(m for m in LIST["machines"] if m["name"] != ON)
WORKER = next(m for m in LIST["machines"] if m["name"] == ON)
HOST, PORT = WORKER["address"].rsplit(":", 1)
RUN = ["bleet", "run", "--quiet", "--on", ON, "--cores", "1", "--memory", "256m"]
work = tempfile.mkdtemp(prefix="safety-")
open(work + "/x", "w").write("x\n")
bad = 0


def there(cmd, **more):
    return subprocess.run(["ssh", "-T", "worker", cmd], capture_output=True, text=True, **more)


def job(cmd, env=None, timeout=60):
    return subprocess.run([*RUN, "--", cmd], cwd=work, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})})


def claim(words, held, more=""):
    global bad
    bad += not held
    print(f"{'holds ' if held else 'BROKEN'}  {words}{'' if held else ': ' + str(more)[:300]}", flush=True)


def folder(machines, key):
    """A config of its own, with another list or key."""
    d = tempfile.mkdtemp(prefix="safety-conf-")
    json.dump({**LIST, "machines": machines, "dir": d + "/data", "page_port": 0}, open(d + "/bleet.json", "w"))
    shutil.copy(key, d + "/key")
    os.chmod(d + "/key", 0o600)
    return d


AGENT = "XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user show bleet -p MainPID --value"
owner, home, agent = there("id -un; echo $HOME; " + AGENT).stdout.split()
# A command whose keeper is gone: nobody ever opens the other ends of its pipes. It is looked at again at the end.
there("mkdir -m 711 /tmp/safety-alone && cd /tmp/safety-alone && mkfifo -m 666 out err say in go; (sudo -n -u bleet-jobs /usr/local/bin/bleet __run /tmp/safety-alone /tmp 0 true > /dev/null 2>&1 < /dev/null &)")
alone, alone_since = there("pgrep -u bleet-jobs -f safety-alon[e]").stdout.split(), time.time()
p = job("id -un; echo works")
claim("a job runs, as a user of its own", p.returncode == 0 and p.stdout.split()[0] not in (owner, "root") and "works" in p.stdout, p)
for what, cmd in (("read the owner's home folder", f"ls {home}"), ("read the machine's key", f"cat {home}/.config/bleet/key"), ("read the environment of the agent", f"cat /proc/{agent}/environ"),
                  ("signal the agent", f"kill -9 {agent}"), ("use sudo", "sudo -n true"), ("replace bleet", "echo x > /usr/local/bin/bleet"), ("leave its limits", "echo $$ > /sys/fs/cgroup/cgroup.procs"),
                  ("write into the owner's folder of jobs", f"touch {home}/.local/share/bleet/jobs/x")):
    p = job(f"{cmd} >/dev/null 2>&1 && echo DID")
    claim(f"a job cannot {what}", "DID" not in p.stdout and p.returncode != 125, p)
claim("the agent still runs", there(AGENT).stdout.strip() == agent)

p = job("setsid sh -c 'sleep 30' >/dev/null 2>&1 & echo started")
time.sleep(1.5)
claim("what a job leaves running ends with it", there("pgrep -u bleet-jobs -x sleep").stdout.strip() == "", p)

# A key that nobody listed: we know the worker, and it does not know us.
d = tempfile.mkdtemp(prefix="safety-conf-")
fresh = subprocess.run(["bleet", "key"], capture_output=True, text=True, env={**os.environ, "BLEET_CONFIG": d}).stdout.strip()
stranger = folder([{**ME, "key": fresh}, WORKER], d + "/key")
p = job("echo DID", {"BLEET_CONFIG": stranger})
claim("a key that is not on the list gets nothing done", "DID" not in p.stdout and p.returncode == 125, p)

# Our own key, on another machine that is on the list too.
there("mkdir -p /tmp/safety-copy/w && chmod 700 /tmp/safety-copy && cd /tmp/safety-copy && cat > key && chmod 600 key && echo x > w/x", input=open(CONF + "/key").read())
there("cat > /tmp/safety-copy/bleet.json", input=json.dumps(LIST))
p = there(f"cd /tmp/safety-copy/w && BLEET_CONFIG=/tmp/safety-copy timeout 20 bleet run --quiet --on {ON} --cores 1 --memory 256m -- 'echo DID'; rm -rf /tmp/safety-copy")
claim("a copied key does nothing on another machine", "DID" not in p.stdout, p)

# Everything one job said, recorded on its way and sent again.
said = []


def relay(listener):
    while True:
        try:
            a, _ = listener.accept()
        except OSError:
            return
        b = socket.create_connection((HOST, int(PORT)))
        rec = bytearray()
        said.append(rec)

        def pipe(x, y, keep):
            try:
                while data := x.recv(65536):
                    if keep:
                        rec.extend(data)
                    y.sendall(data)
            except OSError:
                pass
            for s in (x, y):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        threading.Thread(target=pipe, args=(a, b, True), daemon=True).start()
        threading.Thread(target=pipe, args=(b, a, False), daemon=True).start()


mine = ME["address"].rsplit(":", 1)[0]
listener = socket.create_server((mine, 7999))
threading.Thread(target=relay, args=(listener,), daemon=True).start()
mark = f"/var/tmp/safety-{os.urandom(5).hex()}"
through = folder([ME, {**WORKER, "address": f"{mine}:7999"}], CONF + "/key")
p = job(f"echo ran >> {mark}", {"BLEET_CONFIG": through})
first = there(f"cat {mark} | wc -l").stdout.strip()
answers = []
for _ in range(3):
    for rec in list(said):
        with socket.create_connection((HOST, int(PORT)), timeout=5) as s:
            s.settimeout(2)
            try:
                s.sendall(bytes(rec))
                while s.recv(65536):
                    pass
            except OSError:
                pass
time.sleep(1)
claim("a recorded job that is sent again does not run again", first == "1" and there(f"cat {mark} | wc -l").stdout.strip() == "1", (p, first))
there(f"sudo rm -f {mark}")
listener.close()

got = b""
with socket.create_connection((HOST, int(PORT)), timeout=5) as s:
    s.settimeout(3)
    try:
        s.sendall(os.urandom(4000))
        while x := s.recv(65536):
            got += x
    except OSError:
        pass
claim("noise gets at most a TLS alert and no word", len(got) <= 16, got[:40])
claim("and the agent still runs", there(AGENT).stdout.strip() == agent)

p = subprocess.run(["sudo", "env", f"BLEET_CONFIG={CONF}", "timeout", "5", "bleet", "serve"], capture_output=True, text=True)
claim("the agent refuses to run as root", p.returncode not in (0, 124) and "root" in p.stderr, p)
public = folder([{**ME, "address": "8.8.8.8:7117"}, WORKER], CONF + "/key")
p = subprocess.run(["timeout", "5", "bleet", "serve"], capture_output=True, text=True, env={**os.environ, "BLEET_CONFIG": public})
claim("the agent refuses a public address", p.returncode not in (0, 124) and "public" in p.stderr, p)
heard = [x.split()[3] for x in there("sudo ss -Hltnp | grep '\"bleet\"'").stdout.splitlines()]
claim("the agent listens on its private address only", heard and all(h.rsplit(":", 1)[0] in (HOST, "127.0.0.1") for h in heard), heard)

# The worker is on the list, but we take no jobs from it. Its own copy of the list says otherwise.
lie = {**LIST, "machines": [{**m, "from": [ON]} if m["name"] == ME["name"] else m for m in LIST["machines"]]}
there("mkdir -p /tmp/safety-lie/w && chmod 700 /tmp/safety-lie && cat > /tmp/safety-lie/bleet.json && cp ~/.config/bleet/key /tmp/safety-lie/key && echo x > /tmp/safety-lie/w/x", input=json.dumps(lie))
p = there(f"cd /tmp/safety-lie/w && BLEET_CONFIG=/tmp/safety-lie timeout 20 bleet run --quiet --on {ME['name']} --cores 1 --memory 256m -- 'echo DID'; echo code $?; rm -rf /tmp/safety-lie")
claim("a machine takes jobs only from those in its own `from`", "DID" not in p.stdout and "code 125" in p.stdout, p)
for _ in range(12):
    job("true")
time.sleep(3)
p = there(f"ps -o stat=,args= --ppid $({AGENT}) | grep ^Z")
claim("the agent collects every process it started", p.stdout == "", p)
time.sleep(max(0, 32 - (time.time() - alone_since)))
p = there("pgrep -u bleet-jobs -f safety-alon[e]; rm -rf /tmp/safety-alone")
claim("a command whose keeper is gone ends by itself", alone and p.stdout == "", (alone, p))
shutil.rmtree(work)
print("all hold" if not bad else f"{bad} broken")
sys.exit(1 if bad else 0)
