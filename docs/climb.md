# The climb

The climb stopped on December 23 for the [known faults](../STATUS.md#known-faults). Each row of the [comparison](numbers.md) gets better by small changes, each measured alone: old and new in turn on the same two machines, `bench/compare.py`. This is what was tried. All numbers are from two rented virtual machines with 8 cores each, 3 ms apart.

Start, December 23, 2026, at 5dfd362: small job 90 ms, 100 small jobs 0.77 s, 40,000 files for the first time 4.3 s and unchanged 1.64 s, a line 5.0 ms, 200 MB of output 5.6 s.

| Row | What was changed | Before | After | |
|---|---|---|---|---|
| A line typed into a job | the kernel says when a job has printed something, instead of a look every 30 ms | 34.5 ms | 5.2 ms | kept |
| 40,000 files, first time | the caller reads and hashes files on all cores, with a buffer as large as the file | 4.9 s | 4.1 s | kept |
| A small job | the caller's connection sends small messages at once (`TCP_NODELAY`), and the helper of a finished job serves the next one, which saves a `sudo` | 92 ms | 49 ms | kept |
| 200 MB of output | the agent sends all that the network takes, and does not sleep while there is more in the log. The bell above had made this far worse | 45 s | 5.6 s | kept |
| 100 small jobs | other machines hear of changes four times a second at most | 1.06 s | 1.06 s | kept: no win here, but the work no longer grows with the square of the number of jobs |
| 100 small jobs, a small job, a line | the helper starts the command itself. That saves a second `sudo` and a login shell for each job: 8 to 12 ms of processor time on the worker, and 30 to 40 before | 0.75 s, 51 ms, 5.6 ms | 0.65 s, 44 ms, 3.7 ms | kept |
| A small job, 1,000 files unchanged | commands go through the agent on their own machine, which has open connections: no OpenSSL to load, no handshake, two round trips less | 68 ms, 84 ms | 47 ms, 52 ms | kept |
| 40,000 files, unchanged | each folder is looked at once, not once for every file in it | 0.80 s | 0.55 s | kept |

The tree of 40,000 files had nearly one folder for each file until here. It has one for every ten now, as most projects do, so numbers from before don't compare with later ones.
| 40,000 files, unchanged | the worker surveys its copy while the caller surveys the original | 1.11 s | 0.48 s | kept, measured between two other machines |
| A line typed into a job | typed input has a folder of its own, so that storing it does not ring the agent's bell and make it rest just before the answer | | 1.0 ms without a network | kept |
| 1,000 files on a slow, far line | a machine that has never seen the folder gets all files right behind the list, without asking which it lacks | 2.80 s | 2.67 s | kept. On a fast network it makes no difference |
| 1,000 files on a slow, far line | a machine that takes 15 ms or more to answer is far away: the list and the first files are compressed too. Before, the first 128 KB went as they were, because the agent on the caller's own machine took them at once and hid that the line is slow. 945 KB cross the line, not 1,059 | 2.06 s | 1.87 s | kept. `tar` with zstd took 2.21 s in the same runs, but the full measurement later has it ahead, 1.95 s against 2.19 s: see below |
| 100 small jobs | the agent has one thread, and stood still four times for each job until the disk had confirmed a small file. Now the job's own keeper waits for the disk before it lets the command go, so a job that started is still never forgotten. The rest is not waited for: after a power loss the keeper's note says how a job ended | 0.74 s | 0.52 s | kept |

What limits the rows we lose:

- **100 small jobs**: each needs three processes of bleet's own on the worker and one on the caller, a control group, which takes the kernel a millisecond, and about 3 ms of the agent's only thread. ssh over a kept connection only starts the command. HyperQueue starts all hundred from one command and one process. Next: a place on the worker is empty while its offer and the answer are on their way.
- **1,000 files for the first time**: each new folder costs a question and an answer more than `tar`, which just sends. Next: send small folders along with the question.
- **1,000 files on a slow, far line**: `tar` with zstd is ahead by a tenth. In a direct comparison bleet took 1.87 s and was ahead. Since then it takes 2.17 s in most runs and 1.82 s in a few, and the pause before a run makes no difference. The cause is not known yet. The first version of this table called this row won with 0.74 s. That was a mistake in the benchmark: the folder had a name from an earlier row, so the worker had the files already.
- **40,000 files**: the first time `tar` only sends, and bleet also hashes every file on both sides. When nothing changed, bleet looks at every file, and Mutagen is told by the system what changed.
- **200 MB of output**: it goes through a log on the worker, so that nothing is lost when the network breaks.
- **A line typed into a job**: it goes through a file on the worker, so that nothing is lost when the network breaks. ssh only passes it on.
- **At rest**: `sshd` and HyperQueue's worker do nothing at all then. Next: measure less often while nobody looks at the page.
- **Size**: 3 MB for one program with its page. `sshd`, `ssh` and `rsync` together have 2.4 MB.
