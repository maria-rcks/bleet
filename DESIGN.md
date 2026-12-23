# bleet

One binary, `bleet`, on every machine. It runs heavy commands wherever there is room, and shows how every machine is doing. Written in Blood 0.0.19.

- **Agent**, `bleet serve`: measures its machine, takes jobs within limits, tells the others, serves the page.
- **Commands**: `bleet run --cores 4 --memory 8g -- <command>`, `ps`, `logs`, `stop`.
- **Page**, `http://<machine>:7118`: the same on every machine, so it outlives any one of them.

There is no central server. Agents connect to each other and exchange their state every two seconds.

## A job

1. `run` asks every machine at once. One with room **offers** and holds that room for a few seconds, one without puts the job in its queue, one that is too small refuses. So two agents that ask together never get the same cores.
2. `run` takes the offer with the least delay: time to send what is missing, plus load, plus `cost`, the seconds the owner would rather wait than use that machine. It prints which and why.
3. It sends a list of files with hashes, and the machine asks for what it lacks.
4. The command starts in its own control group. A small supervisor writes its output to a log, so a lost connection or a restarted agent doesn't touch it.
5. `run` prints that log. After a cut it goes on from the same byte. Signals go there, the exit code comes back, and bleet's own failures exit with 125.

If the machine dies, `run` looks for it for two minutes, then says so. It repeats a command only with `--again`, because a command can have effects outside its folder.

## Files

- What git would show goes, by `.gitignore` and `.bleetignore`. `.git` stays home. Names that look secret (`.env`, keys, `.npmrc`) stay too, and are listed; `--with <path>` sends one.
- The folder stays there for next time, with ignored files such as `node_modules`. Everything else is put back to exactly what was sent. A second job at once gets its own copy.
- `--back <path>` brings results home, `--back .` every changed file. A file that also changed here is never overwritten.
- Data that waits for a slow network is compressed.
- The rules come from the sync in bloodtools' `remote/`. Its transport, rsync over SSH, does not: it needs logins between machines and can't survive a cut.

## Limits

Per machine: `cores`, `memory_gb`, `min_free_gb`, `cost`, `take`. Each job has a hard memory limit and no swap. Every two seconds, the lid over all jobs moves to what the rest of the machine leaves over.

## Trust

- Every machine has an X25519 key, and the config lists the public ones. Connections use Noise IK, so both sides prove their key first. A stranger gets no answer, whatever its address.
- Whoever holds one key of the fleet can run commands on all of it, as with SSH keys.
- Nothing depends on the time of day. Ages travel as durations.
- The agent refuses to run as root or to listen on a public address.
- Blood's cryptography is not audited. Tailscale's lies underneath.

## The page

It has bloodapi's look, sign-in and rule for single trusted devices. A machine that is silent for 15 seconds is down: that goes above everything, into the tab, and onto the screen of every `run` and `ps`. `src/page.blood` builds all the page is sent. Commands and folders are not in it; a click fetches one, and hiding it drops it.

Service health is the system manager's word, read through `systemctl`: systemd today, [bsys](https://github.com/maria-rcks/bsys) later. "Running" never claims that a service answers. bleet itself only judges whether a machine can be reached.

## Boat VMs (next)

One agent with a boat login starts a VM when nobody has room, reuses it, and deletes it when idle, but only ids it wrote down when it created them. The VM listens on loopback; that agent passes connections through boat's tunnel and can't read them.
