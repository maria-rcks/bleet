# Status

December 23, 2026. The first part works between four Linux VMs: the agent, `run`, `ps`, `logs`, `stop` and the page. It is installed nowhere else.

## Tested between VMs

Four VMs in different places, 6 to 22 ms apart, on a private WireGuard network that stands in for Tailscale.

| What happened | Result |
|---|---|
| A small job, its folder already there | 0.13 s in all |
| 72 quick jobs, 6 at a time | every line of every one arrived, 1.1 s in all |
| The network cut for 24 s mid-job | 400 of 400 lines, once and in order, right exit code |
| The agent restarted mid-job | the job went on, whole output, right exit code |
| A machine lost its power mid-job | the caller is told and gets 125; with `--again` the job ran elsewhere |
| ... and came back | its agent waits for the private network and joins again by itself |
| Two agents asked for 9 cores of one machine's 14 | one ran, the other waited and then ran |
| A disk too full: before, during and because of a job | refused, handed back with a reason, and seen by the job itself |
| 5 Mbit/s and 150 ms | 19 MB of text in 4.7 s |
| The caller's clock three days ahead | no difference |
| A job over its memory limit | killed, and the caller is told why |
| The owner starts work on 5 of 8 cores | jobs go from 6.0 cores to 3.4 |
| An unknown key, noise on the port, a foreign website | no answer, no answer, 401 |
| The agent when idle | 0.18% of one core, 5 MB |

`blood test`: 25 pass, among them the published test vector for the handshake.

## Not done

- **Boat VMs**: starting, reusing and deleting them, and what they cost today.
- **T3 threads**. Agents are counted by program name only, and no VM ran one, so that list has only been seen empty.
- **macOS**. The code compiles to LLVM IR for it. It is neither linked nor run, and the agent cannot measure a Mac yet, because it reads `/proc`.
- **What fills a disk**, logins about to expire, and telling the owner that a machine is down when no page is open. `run` and `ps` do say it.
- **System health from bloodos**: `bloodos status --json`, on machines that have it. It says whether the machine is fit for use (home, SSH, network, T3 Code), and about updates and backups. bleet keeps judging reachability, load, memory and disk. No command there means unknown, not unhealthy. The page shows its known problem phrases, and of `drift` and `events` only how many and how old, because they can name files. Waits for its field description.
- Blood has no audited cryptography.

## Good to know

- Short-lived programs, such as a compiler's, use more than the list of programs shows, because it looks every ten seconds. The machine's and each job's own numbers are exact.
- Jobs wait in the order they asked, per machine. A big one that waits holds back smaller ones behind it on that machine.
- A job goes on when its caller is killed. `bleet stop` ends it.
- `blood build` can refuse what `blood check` accepts: a long function with many index loops failed with "unverified BIR proof (index bounds)". Splitting it helps.
- `src/tree.blood` comes from bloodtools' `remote/`, at the commit it names. DESIGN.md says why files do not travel over rsync.
