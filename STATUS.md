# Status

December 23, 2026. The agent, `run`, `ps`, `logs`, `stop`, the page with outages, agents' runs, full disks and logins, and boat VMs work on Linux. The agent and its page run on one Mac. No machine that matters takes jobs yet.

## Faults and repairs

After an uncertain `boat new`, bleet used to treat a failed `boat list` as proof that the machine was gone. It now checks the plan's label before each deletion and waits for a successful list to confirm absence. If 60 retries fail, the machine may still be running. The agent keeps the failed plan and resumes cleanup on restart without requesting another machine. The tests in `src/boat.blood` use synthetic replies.

The caller's agent used to cut off a first upload after 20 seconds without a reply, even while the worker was receiving files. The worker now pings back as bytes arrive. In an offline check with a controlled clock, 100 MB at 3 MB/s arrived in one attempt. The same check used to stop at 60 MB on each of five attempts.

Jobs now keep the first environment variable even when a login script prints a banner without a newline. The helper ignores cached answers from before this fix. The test is in `src/keeper.blood`.

A caller from before 4b25ae2 could hear "0 files came back" and lose its results. This was fixed after f4567d5. The machine now waits for the caller to name the files before it stores the list. If it loses power before then, it refuses the fetch. The test is in `src/hands.blood`.

An interrupted run used to suggest `bleet back <id>` even when it could not save the note that command needs. An empty `XDG_CACHE_HOME` now uses `~/.cache`. If either part of the note cannot be written, the run still tries to bring the results home. Unless you used `--quiet`, it warns you to keep it open. The test is in `src/run.blood`.

`--env` accepts names starting with an ASCII letter or `_`, followed by ASCII letters, digits or `_`, without the old 32-byte limit. The worker also keeps the older rule for names like `9FIRST` and `A_B-C`. These can have up to 32 ASCII letters, digits, underscores or dashes and must start with a letter or digit. The test in `src/jobs.blood` checks what reaches the helper.

Only `bleet serve` uses the agent's log format for errors. A command such as `bleet run -- npm run serve` now prints an ordinary command-line error.

From `sub`, both `--with .env` and `--with ./.env` now select `sub/.env`. If it is missing, the command fails even if the checkout has a top-level `.env`. The test in `src/run.blood` checks the first scan and a scan with a saved cache.

If `boat billing` fails or gives no usable reading, the machine list can still update. The last cost keeps its original time. Only the first successful reading of the day sets the starting total. The test in `src/boat.blood` covers a failure across midnight and a successful retry.

Somebody else went through dfa4894 and made twenty faults happen on machines of their own. What each was, and what is done about it:

| | Fault | Now |
|---|---|---|
| 1 | A power cut on the job machine could empty your own files, through `bleet back` | repaired: `power` |
| 2 | `--back` replaced a file that was never sent, such as `.env` | repaired: `secret`, `ignored` |
| 3 | Another user or another job could fake a job's end, take its input and write into its output | repaired for other users: `fake`, `steal`, `inject`. For other jobs see below |
| 4 | A job could have the agent killed | repaired: `fake` |
| 5 | A job could leave something running without limits, through the login script | repaired: `profile` |
| 6 | A job that closed its input early was called lost | repaired: `closing` |
| 7 | `--again` with `--stdin` gave the second run only what was left | repaired: `again` |
| 8 | `--back dist/` was refused after the job had run | repaired: `names` |
| 9 | A cut while a large result came home could end in 125 | repaired: `cut-result` |
| 10 | Lost output wasn't told | repaired, the job is stopped and ends with 125: `lost-output`, `full` |
| 11 | A machine without a route failed the run | repaired: `no-way` |
| 12 | A file that changed while it was sent could arrive as zeros | repaired, it is sent again: `changing` |
| 13 | `bleet logs` ended a job whose files were on their way | repaired: `looking` |
| 14 | `bleet run` ended after 64 KB when its output was a pipe that doesn't block | repaired: `nonblocking` |
| 15 | Results were dropped when the clock jumped | repaired: `clock` |
| 16 | The number of a job was lost with its caller | repaired: `number` |
| 17 | The page counted shared memory once for each process of a job | repaired: `memory` |
| | `jobs_user` could be root or the owner | repaired: `as-whom` |
| | A short page key was accepted in a token | repaired: a unit test in `src/page.blood` |
| 18 | After one cut a large result came home far slower | repaired: `cut-result` |
| 19 | "cannot put the job inside its limits" when the agent restarts | repaired, it waits up to four seconds for the group: `restarts`, `test/cuts.py` |
| 20 | An input that cannot be read counted as empty | repaired: `unreadable` |

The names are cases of `test/faults.py`. Each was seen to fail on a build that has the fault. Nine more old mistakes were put back one at a time, and the tests found every one.

On December 23 they looked again. For c224bd3 they say that the eight they had called urgent are gone, and so is the one with `.env`, most of them after new attacks of their own. For the rest they ran the tests named above, at 3837e8e. They had found one more on the way there: the agent never collected the process that brings a signal to a job, so each interrupted job left a dead one behind (`test/safety.py`).

Found and repaired on the way: a caller could wait for ever for results that went into its old, broken connection (`no-way`).

**All jobs of a machine share one user.** So a job can still read and change another job's folder, stop its processes, and open the input and output of the commands in it. bleet's own processes beside them are closed to it, so it cannot speak for another job's end or number. Send jobs that must not trust each other to different machines.

## Tested

Between four VMs in different places on a private WireGuard network that stands in for Tailscale. The boat part ran from the machine that has the login.

| What happened | Result |
|---|---|
| A small job, its folder already there | 0.33 s in all |
| 36 quick jobs, 3 at a time on one machine | every line of every one arrived |
| The network cut for 24 s mid-job | 400 of 400 lines, once and in order, right exit code |
| The agent restarted or replaced mid-job | the job went on |
| A machine lost its power mid-job | the caller is told and gets 125; with `--again` the job ran elsewhere, all of its output there |
| Two agents asked for 9 cores of one machine's 14 | one ran, the other waited and then ran |
| Connections cut at 150 moments of a job from before its first word to after its last, 48 restarts of the agent, then six jobs at a time under random cuts, restarts and silences of up to 19 s | 1,584 jobs: 464 whole, and 1,120 that asked while the machine was silent or its agent was starting again, and were told so at once. None lost, doubled or mixed anything, or claimed more than was true |
| 600 jobs interrupted at every moment of their start | none went on alone |
| Random edits on both sides of a sync, compared by content after each: 1,080 seeds, 64,800 rounds | no wrong, missing or leftover file. The same test caught three faults put in on purpose |
| 41,001 files with nothing changed | 0.55 s for the whole call, on one machine |
| A disk too full: before, during and because of a job | refused or handed back with a reason. Two folders that only fit one at a time can both be handed back |
| 5 Mbit/s and 150 ms | 19.6 MB of text in 8.9 s, 1.4 MB on the wire |
| 60 MB that cannot be compressed | 17.2 s, where the bare network took 13.8 s |
| A job tried the owner's home, key and `sudo` | all denied |
| A copied key used from another listed machine | not answered |
| A recorded job sent again, three times | nothing ran |
| Noise from a listed address | no byte came back |
| A key replaced while machines had different lists | jobs went on, and the old key stopped working at the end |
| A machine taken off the list | shut out, and its running job killed |
| A broken list | the old one stayed in force |
| A clock four hours behind | jobs still ran from there, and the page warns |
| An agent frozen, and the usual teller down | the next machine alerted after one minute, and said when both were back |
| Real steal of 12% on one VM | shown, and subtracted from its room |
| No machine had room | a cloud VM ran the job: 16 s from nothing with 3.6 MB of files (4 of 4), 2.5 s on one that was up, 43 s with 85 MB |
| boat's tunnel killed mid-job | whole output, right exit code |
| A VM idle for its time; the agent gone for good | deleted both times, no other VM touched |
| A machine frozen for 84 s | at the top while it lasted, and with its duration afterwards on three pages. One click on one of them cleared all three |
| The watching agent restarted during an outage of 79 s | the outage was kept |
| A machine silent for 30 s | gone from the page once it was back |
| T3's threads | read from a real database of 6 GB in 20 ms, titles only on a click |
| A day of agents' runs, from that database | 0.4 s the first time, 6 ms after that |
| The page with 1,093 runs on three machines, in a real browser | no title, folder or account name in its data before a click, and none left after the window lost its focus |
| `bloodos status --json` missing, failing, hanging, of a newer schema, or with unknown problems | absent, unknown, unknown after 3 s without holding up the agent, unknown, "Not healthy". Checked with stand-ins, and with a line that a real bloodos machine printed. The two have not met on one machine yet |
| A scan of a disk with 358,000 files, nothing cached | 221 s at 5% of one core and 5 MB. Its sum was within 0.02% of `du`'s, and what had grown or shrunk since the scan before was right |
| Logins from made-up files | shown by when they end. A file with a token field and a link to another file were refused. Names only on a click |
| The agent in a container on a Tailscale network, its host passing the port on | jobs both ways, each seen with its caller's own address, also after Tailscale restarted. Without the host's rule for that, the caller was refused |
| OpenSSL cut down to what bleet uses, as in the Mac's program | jobs with every other machine, tried on Linux |
| The agent | 0.11 to 0.24% of one core idle, up to 0.33% with its helpers. 11 MB after its start, 23 to 31 MB after heavy use |

`blood test`: 51 pass. `blood test src/files.blood -k "random edits" --seeds 5000:45` tries new random edits.

## Which test proves what

Two machines that nobody needs are enough: one that sends jobs, and one that takes them and is reached as `ssh worker`.

| Claim | Test |
|---|---|
| A job runs as a user of its own. It cannot read the owner's home, the key or the agent's environment, signal the agent itself, use `sudo`, replace bleet, or leave its limits. What it leaves running ends with it | `test/safety.py`, `test/faults.py` |
| A key that is not listed, a copied key on another listed machine, a recorded job sent again and plain noise get nothing done | `test/safety.py`, and between two ends in one process in `src/wire.blood` |
| The agent refuses to run as root or on a public address, and listens on its private one only | `test/safety.py`, `src/config.blood` |
| Input, output and results arrive whole or the job fails and says so, when a connection is cut, the network goes silent or the agent restarts. A command runs at most once on the machine that `--on` names | `test/cuts.py`, `test/faults.py` |
| Results wait for a caller that was killed. A job doesn't take half an input for a whole one when its caller is killed. One that is interrupted does not go on alone | `test/cuts.py`, parts `gone` and `early` |
| The agent collects every process it starts, and a command whose keeper was killed ends by itself | `test/safety.py` |
| The page's server outlives browsers that vanish in the middle of anything | `test/vanish.py` |
| Every line of many quick jobs arrives | `test/many.sh` |
| A folder arrives as it is, whatever changed on either side | `blood test src/files.blood -k "random edits"` |
| Nothing personal is in the page's data | `src/page.blood` |

Machines take jobs only from those in their own `from`: `test/safety.py` has a line for it that passes without the check too, so it proves nothing yet.

| A job ends as it did when the agent starts again in that moment | `test/faults.py`, case `restarts` |
| After a power cut on the job machine nothing here is replaced by anything but what the job made | `test/faults.py`, case `power` |

Not in a test here, only tried by hand: a power loss in the middle of a job, a disk without room for files (old folders go until there is room, and the job waits meanwhile), replacing and withdrawing keys, and cloud machines.

## Not done

- **macOS.** The agent and the page have run on one Mac since December 23. `docs/build-mac.sh` links the whole program on Linux: 5.4 MB, of which 2.7 MB is OpenSSL. It asks for nothing but the system's own library. There the agent reads processor, memory, swap, disk and programs from the system, takes no jobs, and says nothing about services or heat. What it reads has hardly been compared with other tools there.
- **Logins other than Tailscale's** need somebody to write their file. Nothing does so yet.

## Good to know

- T3 can change its tables. bleet then says that a machine's threads could not be read. It needs `sqlite3` on the machine.
- Stopping an agent for a minute or more looks like an outage of its machine.
- Jobs don't see the owner's tools in `~`, such as nvm or cargo. What they need has to be installed for everybody, or for `bleet-jobs`.
- A cloud machine is a plain boat VM. A job there installs what it needs, or it has to come from a snapshot, which is not built.
- The bill counts increases in the whole account's usage from the agent's first reading of the day. If the total drops, bleet keeps the usage it already measured and counts from the lower reading. It cannot tell how much was used between the reset and that reading.
- Short-lived programs, such as a compiler's, use more than the list of programs shows, because it looks every ten seconds. The machine's and each job's own numbers are exact.
- Jobs wait in the order they asked, per machine. A big one that waits holds back smaller ones behind it on that machine.
- A job goes on when its caller is killed, unless it still waits for typed input. `bleet stop` ends it.
- Results that nobody fetched wait for a day, and their folder with them. On a cloud machine they go with it, after ten idle minutes.
- Fetching one large result starts from its beginning after a cut. Files that were complete are not sent again.
- `blood build` can refuse what `blood check` accepts: a long function with many index loops failed with "unverified BIR proof (index bounds)". Splitting it helps.
- `src/mutual.blood` is also used by another project, btools, as `openssl/mutual.blood`. A change to one belongs in both.
