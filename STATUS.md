# Status

December 23, 2026. The agent, `run`, `ps`, `logs`, `stop`, the page with outages, agents' runs, full disks and logins, and boat VMs work on Linux. The agent and its page run on one Mac. No machine that matters takes jobs, and none should until the faults below are gone.

## Known faults

Somebody else went through 793257e and made each of these happen on machines of their own. All but the ones marked as fixed are still there.

1. **A power cut on the job machine can empty your own files.** After it, `bleet back` brings home every file of the folder that the cut left empty, over your good ones, and says that all went well. Results themselves can be empty too.
2. **`--back` replaces a file that was never sent.** A job that makes a `.env` replaces the one that was kept here because of its name.
3. **Another user of the job machine, or another job, can fake a job.** Its pipes in `/tmp` can be found and opened by anybody: a job that failed counts as good, one that never ran too, typed input is taken away, and foreign lines show up in the output.
4. **A job can have the agent itself killed,** by giving the agent's number as its own through such a pipe.
5. **A job can leave something running without limits,** by writing into the login script of the jobs' user. The next helper starts it outside any job.
6. ~~A job that closes its input early was called lost.~~ Fixed in 6ef7196.
7. **`--again` with `--stdin`:** the second run gets only the input that was left, and ends with 0.
8. **`--back dist/` and `--back ./dist`** are refused after the job has run, and `bleet back` can't bring them either.
9. **A cut while a large result comes home** can end in 125 "more bytes came than were asked for", and leaves a file `.bleet-<id>` behind.
10. **Lost output isn't told.** A job that prints more than 1 GB, or while the disk is full, ends with its own code although output is missing.
11. **A machine without a route to it** fails the run, although another one has room, or ends it after 16 seconds without saying how to get the results.
12. **A file that changes while it is being sent** can reach the job as zeros.
13. **`bleet logs` on a job whose files are still on their way** ends that job.
14. **When its own output is a pipe that doesn't block,** `bleet run` ends after 64 KB.
15. **Results are dropped** when the clock jumps by days and the agent restarts.
16. **A caller that was killed never said the job's number,** and after 30 more jobs `bleet ps --all` doesn't show it.
17. **Small and wrong:** the page's list of programs counts shared memory once for each process of a job. `jobs_user` may be root or the owner. A page key under 16 characters is refused at the door and accepted in a cookie.
18. **After one cut,** a large result comes home ten times slower and more.
19. **When the agent restarts,** 4 of 477 jobs were refused with "cannot put the job inside its limits".
20. **`--stdin` from something that can't be read,** such as a folder, counts as an empty input.

The tests missed most of this. Of ten old mistakes that were put back on purpose, seven went unnoticed. Nothing covers `--again`, the page over the network, a missing user for jobs, or a power cut. `test/cuts.py` names a machine for every job, so it can't see one that starts twice.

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

`blood test`: 50 pass. `blood test src/files.blood -k "random edits" --seeds 5000:45` tries new random edits.

## Which test proves what

Two machines that nobody needs are enough: one that sends jobs, and one that takes them and is reached as `ssh worker`.

| Claim | Test |
|---|---|
| A job runs as a user of its own. It cannot read the owner's home, the key or the agent's environment, signal the agent itself, use `sudo`, replace bleet, or leave its limits. What it leaves running ends with it. Not covered: faults 3 to 5 | `test/safety.py` |
| A key that is not listed, a copied key on another listed machine, a recorded job sent again and plain noise get nothing done | `test/safety.py`, and between two ends in one process in `src/wire.blood` |
| The agent refuses to run as root or on a public address, and listens on its private one only | `test/safety.py`, `src/config.blood` |
| Input, output and results arrive whole or the job fails and says so, when a connection is cut, the network goes silent or the agent restarts. Not covered: faults 1 to 3, 7, 9, 10, 12 and 20. A command runs at most once on the machine that `--on` names | `test/cuts.py` |
| Results wait for a caller that was killed. A job doesn't take half an input for a whole one when its caller is killed. One that is interrupted does not go on alone | `test/cuts.py`, parts `gone` and `early` |
| The agent collects every process it starts, and a command whose keeper was killed ends by itself | `test/safety.py` |
| The page's server outlives browsers that vanish in the middle of anything | `test/vanish.py` |
| Every line of many quick jobs arrives | `test/many.sh` |
| A folder arrives as it is, whatever changed on either side | `blood test src/files.blood -k "random edits"` |
| Nothing personal is in the page's data | `src/page.blood` |

Machines take jobs only from those in their own `from`: `test/safety.py` has a line for it that passes without the check too, so it proves nothing yet.

Not in a test here, only tried by hand: a power loss in the middle of a job, a disk without room for bytes or for files (old folders go until there is room, and the job waits meanwhile), a clock that is hours off, replacing and withdrawing keys, and cloud machines.

## Not done

- **macOS.** The agent and the page have run on one Mac since December 23. `docs/build-mac.sh` links the whole program on Linux: 5.4 MB, of which 2.7 MB is OpenSSL. It asks for nothing but the system's own library. There the agent reads processor, memory, swap, disk and programs from the system, takes no jobs, and says nothing about services or heat. What it reads has hardly been compared with other tools there.
- **Logins other than Tailscale's** need somebody to write their file. Nothing does so yet.

## Good to know

- T3 can change its tables. bleet then says that a machine's threads could not be read. It needs `sqlite3` on the machine.
- Stopping an agent for a minute or more looks like an outage of its machine.
- Jobs don't see the owner's tools in `~`, such as nvm or cargo. What they need has to be installed for everybody, or for `bleet-jobs`.
- A cloud machine is a plain boat VM. A job there installs what it needs, or it has to come from a snapshot, which is not built.
- The bill counts the whole account, from the agent's first reading of the day. boat tells no more than a total.
- Short-lived programs, such as a compiler's, use more than the list of programs shows, because it looks every ten seconds. The machine's and each job's own numbers are exact.
- Jobs wait in the order they asked, per machine. A big one that waits holds back smaller ones behind it on that machine.
- A job goes on when its caller is killed, unless it still waits for typed input. `bleet stop` ends it.
- Results that nobody fetched wait for a day, and their folder with them. On a cloud machine they go with it, after ten idle minutes.
- Fetching one large result starts from its beginning after a cut. Files that were complete are not sent again.
- `blood build` can refuse what `blood check` accepts: a long function with many index loops failed with "unverified BIR proof (index bounds)". Splitting it helps.
- `src/mutual.blood` is also used by another project, btools, as `openssl/mutual.blood`. A change to one belongs in both.
