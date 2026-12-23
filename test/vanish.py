#!/usr/bin/env python3
"""Browsers that vanish: opens the page in every way it can be dropped, for some minutes, and watches the agent.

  test/vanish.py <address:port of the page> [seconds] [file with the page's key]

Needs nothing but Python 3, so it also runs on a Mac. It only reads. The agent must be the same process at
the end, and answer.
"""
import json, os, random, socket, struct, subprocess, sys, threading, time

host, port = sys.argv[1].rsplit(":", 1)
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 120
keyfile = os.path.expanduser(sys.argv[3] if len(sys.argv) > 3 else "~/.config/bleet/page-key")
# A device in `trusted` needs no key, and may have none.
key = open(keyfile).read().strip() if os.path.exists(keyfile) else ""
count, stop = {}, time.time() + seconds


def agent():
    out = subprocess.run(["ps", "-axo", "pid=,args="], capture_output=True, text=True).stdout
    return [l.split()[0] for l in out.splitlines() if l.rstrip().endswith("bleet serve")]


def connect():
    s = socket.create_connection((host, int(port)), timeout=5)
    s.settimeout(3)
    return s


def ask(path, token="", body=None):
    head = f"{'POST' if body is not None else 'GET'} {path} HTTP/1.1\r\nHost: {host}:{port}\r\nX-Bleet: page\r\n"
    if token:
        head += f"Authorization: Bearer {token}\r\n"
    if body is not None:
        head += f"Content-Length: {len(body)}\r\n"
    return (head + "\r\n" + (body or "")).encode()


def whole(data):
    with connect() as s:
        s.sendall(data)
        got = b""
        while x := s.recv(65536):
            got += x
    return got


token = json.loads(whole(ask("/api/sign-in", body=json.dumps({"key": key}))).split(b"\r\n\r\n", 1)[1])["token"] if key else ""


def reset(s):
    """Gone at once, with an answer still on its way."""
    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    s.close()


def one(r):
    kind = r.choice(["silent", "half", "asked", "asked", "read-some", "events", "events", "events", "slow", "whole"])
    s = connect()
    if kind == "half":
        s.sendall(ask("/api/state", token)[:r.randrange(1, 60)])
    elif kind == "asked":
        s.sendall(ask(r.choice(["/", "/api/state", "/api/runs?since=0", "/api/history?range=week"]), token))
    elif kind == "read-some":
        s.sendall(ask("/api/history?range=week", token)), s.recv(r.randrange(1, 4000))
    elif kind == "events":
        s.sendall(ask("/api/events", token))
        if r.random() < .5:
            s.recv(300)
        time.sleep(r.choice([0, 0.01, 2.2]))
    elif kind == "slow":
        for b in ask("/api/state", token)[:20]:
            s.send(bytes([b])), time.sleep(0.002)
    elif kind == "whole":
        s.sendall(ask("/api/state", token))
        while s.recv(65536):
            pass
    reset(s) if r.random() < .6 else s.close()
    count[kind] = count.get(kind, 0) + 1


def many(seed):
    r = random.Random(seed)
    while time.time() < stop:
        try:
            one(r)
        except OSError as e:
            k = f"no connection ({type(e).__name__})"
            count[k] = count.get(k, 0) + 1
            time.sleep(0.05)


before = agent()
threads = [threading.Thread(target=many, args=(i,)) for i in range(24)]
[t.start() for t in threads], [t.join() for t in threads]
time.sleep(3)
after = agent()
try:
    fine = b"200" in whole(ask("/api/state", token))[:20]
except OSError as e:
    fine = False
print(json.dumps(count))
print("agent before", before, "and after", after, "| answers:", fine)
sys.exit(0 if before and before == after and fine else 1)
