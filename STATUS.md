# Status

December 23, 2026. The agent, `run`, `ps`, `logs`, `stop`, the page, alerts and boat VMs work on Linux. It is installed nowhere.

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
| The agent | 0.08% of one core idle, 0.8% with jobs, 11 to 15 MB |

`blood test`: 29 pass.

## Not done

- **Where alerts go.** `alert` runs any command. The owner has not chosen one.
- **T3 threads.** Agents are counted by program name only.
- **macOS.** The code compiles to LLVM IR for it. It is neither linked nor run. The agent cannot measure a Mac yet, because it reads `/proc`.
- **What fills a disk**, and logins about to expire.
- **System health from bloodos**: `bloodos status --json`, on machines that have it. It says whether the machine is fit for use (home, SSH, network, T3 Code), and about updates and backups. bleet keeps judging reachability, load, memory and disk. No command there means unknown, not unhealthy. The page shows its known problem phrases, and of `drift` and `events` only how many and how old, because they can name files. Waits for its field description.

## Good to know

- Jobs don't see the owner's tools in `~`, such as nvm or cargo. What they need has to be installed for everybody, or for `bleet-jobs`.
- A cloud machine is a plain boat VM. A job there installs what it needs, or it has to come from a snapshot, which is not built.
- The bill counts the whole account, from the agent's first reading of the day. boat tells no more than a total.
- Short-lived programs, such as a compiler's, use more than the list of programs shows, because it looks every ten seconds. The machine's and each job's own numbers are exact.
- Jobs wait in the order they asked, per machine. A big one that waits holds back smaller ones behind it on that machine.
- A job goes on when its caller is killed. `bleet stop` ends it.
- `blood build` can refuse what `blood check` accepts: a long function with many index loops failed with "unverified BIR proof (index bounds)". Splitting it helps.
- `src/tree.blood` comes from bloodtools' `remote/`. `src/mutual.blood` is shared: the same file is in btools' `openssl/`, so change both.
