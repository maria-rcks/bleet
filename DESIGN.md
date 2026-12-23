# bleet

One binary, `bleet`, on every machine. It runs heavy commands wherever there is room, and shows how every machine is doing. Written in Blood 0.0.19.

| Part | Command | What it does |
|---|---|---|
| Agent | `bleet serve` | measures its machine, takes jobs within limits, tells the others, serves the page |
| Runner | `bleet run --cores 4 --memory 8g -- <command>` | sends the folder, runs the command elsewhere, behaves as if it ran here |
| | `bleet ps`, `bleet logs <job>`, `bleet stop <job>` | the jobs of the whole fleet |
| Page | `http://<machine>:7118` | the same on every machine, so it outlives any one of them |

There is no central server. Each agent holds one connection to every other one, and both sides send their state over it every two seconds.

## A job

1. `run` lists the folder and asks every machine at once. A machine with room **offers** and holds that room for a few seconds; one without room puts the job in its queue; one that is too small refuses.
2. `run` takes the best offer and drops the rest, which frees them. Two agents that ask at the same moment therefore never get the same cores.
3. It sends a list of files with their hashes. The machine asks only for what it lacks.
4. The command starts in a control group of its own. A small supervisor writes its output to a log, so neither a lost connection nor a restarted agent touches it.
5. `run` prints that log as it grows. After a cut it connects again and goes on from the byte where it stopped. Signals go to the job, and its exit code comes back. Failures of bleet itself exit with 125.

**Choosing.** Every offer gets a delay in seconds: sending what is missing, plus how loaded the machine is, plus `cost`, the seconds the owner would rather wait than use that machine. The lowest wins, and `run` prints the reason.

**A machine that dies.** `run` tries for two minutes, then says so and exits with 125. It never repeats a command by itself, because a command can have effects outside its folder; `--again` allows it.

## Files

- What git would show goes: tracked or not ignored, by `.gitignore` and `.bleetignore`. `.git` stays home.
- Files that look like secrets (`.env`, private keys, `.npmrc`, `.netrc` and the like) are left out and named on screen. `--with <path>` sends one anyway.
- The folder stays on the machine. The next job from it sends only changes and finds its ignored files (`node_modules`, build output) still there. Everything else is put back to exactly what was sent. A second job at the same time gets a copy of its own.
- `--back <path>` brings results home, and `--back .` every changed file that is not ignored. A file that also changed here is never overwritten, and none is deleted here.
- When the network is slower than the processor, what waits is compressed.
- The rules come from the sync in bloodtools' `remote/`. Its transport, rsync over SSH with a Python half, does not: it would need logins between machines, and could not survive a cut.

## Limits

Set per machine in the config: `cores`, `memory_gb`, `min_free_gb`, `cost`, `take`. Jobs run at the lowest priority, with a hard memory limit each and no swap. Every two seconds the cap on all jobs together shrinks to what the rest of the machine leaves over. `take: "never"` makes a machine that only gives work away.

## Trust

- Every machine has an X25519 key, and the config lists the public ones. Connections use Noise IK (`Noise_IK_25519_ChaChaPoly_SHA256`), so both sides prove their key before anything is read. An unknown key gets no answer, whatever its address.
- Nothing in it depends on the time of day, so clocks may disagree. Ages travel as durations, and each machine stamps history with its own clock.
- A machine can run anything as its own user on the others. Whoever holds one key of the fleet holds the fleet, as with SSH keys.
- `serve` refuses to run as root, and refuses to listen on any address that is not private (loopback, Tailscale or a private range).
- Blood's cryptography has not been audited. Tailscale's encryption lies underneath, and the keys here come on top of it.

## The page

It follows bloodapi: its look, its sign-in, and its rule for single trusted devices (listed address, `X-Bleet: page`, a listed `Host`, a matching `Origin`).

A machine nobody hears from for 15 seconds is down. That goes above everything else, into the tab's title and icon, and onto the screen of every `bleet run` and `bleet ps`, so it is seen even when nobody has the page open.

`src/page.blood` builds everything the page is sent. Commands, folders and thread titles are not in it. A click fetches one of them, and hiding it drops it again.

## Service health

The system manager decides whether a service is well: systemd today, [bsys](https://github.com/maria-rcks/bsys) later, which answers the same calls. bleet asks it with `systemctl`, read-only, and shows the answer. "Running" is what it says, never that a service answers. bleet itself decides one thing: whether a machine can be reached.

## Boat VMs (next)

The agent on one machine with a boat login starts a VM when nobody has room, reuses it, and deletes it when idle. It deletes only ids that it wrote down when it created them. The VM makes its own key and listens on loopback only; the agent reaches it through boat's tunnel and passes connections on without being able to read them.
