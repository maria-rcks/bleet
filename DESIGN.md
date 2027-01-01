# bleet

One binary, `bleet`, on every machine. It runs heavy commands on other machines, and shows how every machine is doing. Written in Blood 0.0.30.

- **Agent**, `bleet serve`: measures its machine, takes jobs within limits, tells the others, serves the page.
- **Commands**: `bleet run --cores 4 --memory 8g -- <command>`, `ps`, `logs`, `stop`.
- **Page**, `http://<machine>:7118`: the same on every machine, so it outlives any one of them.

There is no central server. Agents connect to each other and exchange their state every two seconds while a job runs or somebody looks, and every twenty seconds otherwise. In between they say that they are there.

## A job

1. `run` asks every machine at once. One with room **offers** and holds that room for a few seconds, one without puts the job in its queue, one that is too small refuses. So two agents that ask together never get the same cores.
2. `run` takes the offer with the least delay: time to send what is missing, plus load, plus `cost`, the seconds the owner would rather wait than use that machine.
3. It sends a list of files with hashes, and the machine asks for what it lacks. A folder that was never sent goes at once, without asking, and is hashed on the way.
4. While the files travel, the machine writes the job into a ledger, for good, makes its control group and puts a waiting process inside. The last file lets it go. So the command starts in its own control group. A small supervisor writes its output to a log, so the command goes on when a connection is lost or the agent restarts. A job that prints more than 1 GB, or while the disk is full, is stopped and ends with 125.
5. `run` prints that log. After a cut it goes on from the same byte. Signals go there, the exit code comes back, and bleet's own failures exit with 125.

If the machine dies, `run` looks for it for two minutes, then says so. It repeats a command only with `--again`, because a command can have effects outside its folder. The output then comes at the end, from the run that counts. When the connection breaks in the moment a job starts, `run` asks the machine whether it did before it looks for another one.

**With one machine to choose from** the job goes right behind the question, and its files behind that. If there is no room at once, the machine ignores them, and all of it is said again after the offer. The caller chooses the job's number itself then: when the connection breaks before an answer, it asks for that number, and a number that was asked for in vain never starts any more. So nothing runs twice.

**Less to send.** Files go as they are while the network keeps up, and compressed with zstd when it doesn't. For a machine that is 15 ms or more away, text is packed by `src/tight.blood`, which sorts each block before it codes it. That takes longer and sends about a third less. Machines tell each other what they understand, so versions can differ.

**The ledger** is one file with a place for each job that runs, on the disk from the start. To write into it waits for nothing else, while a new file would wait for whatever anybody wrote shortly before. After a power cut it tells which jobs may have begun, although their own files are gone. A place is free again once those files are on the disk.

**The way there** leads through the agent on the caller's own machine. It holds connections to the others that are open and checked already, lends one to each command, and has the other side forget it afterwards. It also knows which machines are down, so nobody waits for them. Its door is a socket file that only its owner can open, and it asks the kernel who is calling. Without an agent a command calls the others itself, with the machine's own key.

**Input** (`--stdin`) has positions. The machine confirms what it has stored, and `run` keeps the rest and goes on from there after a cut. If something cannot be stored, or whoever typed is gone for good, the job is stopped with a reason. It never sees an end of its input that was not the real one. With `--again` the input is kept here, for a second run.

**Results** (`--back`) stay on the machine until `run` has them all, has compared their hashes and has said so. The machine stores them for good as soon as the job has ended, with a list of what the job changed and its hashes. Only what is on that list goes home, and only while it still matches. After a power cut a file can look changed and be empty. Here they are stored too before they replace anything. After a cut or a restart of the agent it asks again for what is missing. When it cannot wait any longer, they stay for a day. To fetch them later with `bleet back <job>`, the caller needs both the job's note and the list of files it sent. If it cannot save them, keep `run` open until the results arrive.

**Files.** What git would show goes. `.git` stays home. To include ignored files or names that look secret, use `--with <path>` relative to the folder where you run bleet. The folder stays there for next time with its ignored files, and everything else is put back to what was sent. A file that changes while it is being sent is sent again. `--back <path>` brings results home. It leaves alone what has changed here since, and what was never sent, unless you asked for it by name. It says which.

**Room.** Only what is really there is given: cores the provider takes away ("steal") and the owner's own work are subtracted, and the lid over all jobs follows every two seconds while there are any. Each job has a hard memory limit and no swap.

## Trust

- Connections are TLS 1.3 by the system's OpenSSL, or on a Mac by one linked into the program. Each machine has its own key, and OpenSSL accepts only the certificates in the fleet's list, on both sides. Dates are not checked, so a wrong clock changes nothing.
- A key counts only from its own machine's address. A stranger's address gets no byte at all, and a stranger's key gets no further than the handshake.
- In a container whose host passes the port on, `listen` is where the agent listens and `address` stays what others call. The host must leave the caller's address as it is. Tailscale rewrites it on what it forwards, so the host has to take its mark off those packets, or nobody is answered.
- `from` says, per machine, who may send it jobs. Nobody may unless listed.
- Jobs and their files are handled only by a separate user, `bleet-jobs`. It can't read the owner's files, logins or the machine's key. One narrow `sudo` rule lets the agent start its helper as that user, and signal what runs as it. The helper starts the command too: it waits until the supervisor has put it inside the job's limits and has seen it there. The two talk over a private way that the agent gave to both and to nobody else. The kernel says who is at the other end, so nobody can name a process that is not theirs. The login script of `bleet-jobs`, which any job can change, only ever runs inside a job.
- A key is replaced with `bleet key --new`: the list holds both until every machine has it. Taking a machine off the list ends its connections and jobs within seconds, without a restart.
- The agent refuses to run as root or to listen on a public address.

## Outages

A machine that is silent for 15 seconds is down. That fills the top of the page and says since when, it goes into the tab's title and icon, and onto the screen of every `run` and `ps`.

An outage of a minute or more stays there with its duration after the machine is back, until the owner clicks it away. Every agent writes down the outages it saw and tells the others, together with the clicks. So each page shows the same, one click counts on all, and it doesn't matter which agent was itself off at the time. An agent that hears nobody writes nothing down, because it is probably the one cut off.

Nothing leaves the page. `alert` in the config can name a command that gets the same news. It is empty unless the owner sets it.

## What fills a disk

Every machine looks through its disks for itself: once a day when less than 30% is free, else once a week, one scan at a time. `"scan": false` turns it off. A scan reads names and sizes and opens no file. It is one process that takes one file after the other, rests nine times as long as it works, gets at most a tenth of a core, and stops while the machine waits for its disk or memory. After four hours it gives up and says so.

The page shows disks with less than 30% free: well-known names such as `node_modules` added up, the folders to look at first, and what grew since the scan before.

## Logins

Tailscale says when a machine's key ends. For any other login, whoever owns it can say so in a small file, `~/.config/bleet/logins/<any name>.json`:

```json
{ "kind": "GitHub", "label": "work account", "expires_s": 1798000000 }
```

A file with any other field is refused, so that a token file put there by mistake is never shown. bleet opens no file of a login itself, and renews nothing. The page warns two weeks ahead.

## Boat VMs

The machine with the boat login offers cloud machines like its own room, and starts one when somebody takes the offer. One small process looks after each: it writes down a random token first, labels the VM with it, and only ever deletes the VM with that token. It deletes it when idle, and also when the agent has been gone for ten minutes. If that fails too, the VM's own time runs out within the hour. The VM holds no login. It listens on loopback only, to that one agent, through boat's tunnel.

## The page

Its heart is the last day of agents: every run from T3 Code as one line from its start to its end, a band per machine. Below are the machines, and a click on one opens its processor and memory over time, what fills its disk, its biggest programs and its services. Amber is only for what needs somebody.

`src/page.blood` builds all the page is sent, and nobody gets it without the key or a trusted device. Commands, folders, thread titles and account names are not in it; a click fetches one, and hiding it drops it. Project names and models are.

**Runs** come from T3's own database, opened for reading only with the system's `sqlite3`, at the lowest priority. It can be tens of gigabytes, so the last day is read once, and after that every 15 seconds only rows that are new or were still open. They are not in the state that machines exchange every two seconds: each tells the others once, and then only what changed. The page asks the same way.

**Accounts** are there when a machine's `bapi` names a [bapi](https://github.com/maria-rcks/bapi). Only its neutral names, what is left of the week and when that starts again are taken over.

Service health is the system manager's word, read through `systemctl` when its message bus says that a service failed or that a watched one changed: systemd today, [bsys](https://github.com/maria-rcks/bsys) later. "Running" never claims that a service answers. Whether a machine is fit for use is the word of `bloodos status --json`, on machines that have it. The page shows only problems from its known list, and of what names files only how many. No answer means unknown, not unhealthy.
