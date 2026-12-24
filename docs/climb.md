# The climb

Each row of the [comparison](numbers.md) gets better by small changes, each measured alone: old and new in turn on the same two machines, `bench/compare.py`. This is what was tried. All numbers are from two rented virtual machines with 8 cores each, 3 ms apart.

Start, December 23, 2026, at 694d2c7: small job 90 ms, 100 small jobs 0.77 s, 40,000 files for the first time 4.3 s and unchanged 1.64 s, a line 5.0 ms, 200 MB of output 5.6 s.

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

## December 24, on other machines with 16 cores each, 1 ms apart

Medians of runs in turns, with the best other in the same turns. Each pair of numbers comes from the same machines and the same minutes, different lines do not.

| Row | What was changed | Before | After | Best other |
|---|---|---|---|---|
| Files for the first time | the job and its files go right behind the question. The job's note is stored, its limits are made and its process waits before the last file is there. That was 6 ms for the disk and 5 ms for the control group, one after the other | 1,000 files: 79 ms | 44 ms | tar 44 ms |
| 40,000 files, first time | files are read, hashed and compressed on eight cores, and unpacked beside the writing. One core had compressed 160 MB/s, less than the network takes | 1.14 s | 0.76 s | tar 0.69 s |
| Files for the first time | files are made on eight cores where the kernel is faster that way, 6.17 and later. On older ones it was slower, so a large folder tries both | 1,000 files: 27.7 ms. 40,000: 0.55 s | 25.0 ms, 0.51 s | tar 35.0 ms, 0.62 s |
| 1,000 files, first time | the note that a job began has a place in a ledger that is on the disk already. As a file of its own it waited for everything written shortly before, by anybody: 9 to 40 ms right after 12,000 new files, and now 0.4 to 4 ms | 50.0 ms | 32.9 ms | tar 39.4 ms |
| 40,000 files, unchanged | a folder is looked at on all cores, on both sides | 284 ms | 202 ms | Mutagen 301 ms |
| 40,000 files, unchanged | the worker walks its folder once and not twice, and tries to take away only folders in which it saw nothing | 161 ms | 153 ms | Mutagen 225 ms |
| 1,000 files on a slow, far line | nothing waits for the offer | 2.1 s | 1.93 s | tar 1.92 s |
| 1,000 files on a slow, far line | text is packed by sorting blocks: 587 KB, where zstd makes 836 | 1.93 s | 1.63 s | tar 1.93 s |
| At rest | the agent measures three times a minute while nobody looks, gives memory back, and hears of services over the message bus. `systemctl` twice every 30 s had taken more than the agent itself | 0.16%, 7.0 MB of its own | 0.02%, 2.0 MB of its own | sshd 0.00% |

Tried and taken back:

- **A line typed into a job**: keeping the files open, sending before anything else and one system call less here and there: 1.46 and 1.44 ms. The worker's agent did work that nobody needed: for each line it went through all of the thousand ended jobs it knows, and cleared 256 KB to read 11 bytes. Without that a line is faster in 10 of 12 turns against the build before, on a busy pair: 4.89 to 4.73 ms and 4.57 to 4.14 ms, where the network alone takes about 3.
- **100 small jobs**: keepers that serve one job after the other, so that the agent starts no process for each: 162 and 153 ms, within the spread. A job that waits for a place and keeps what it has sent: not faster either.

What the measuring itself taught:

- **The benchmark was unfair to bleet.** Before each first sending it deleted what ssh, tar and Mutagen had sent the last time, but looked for bleet's folder under a name that it does not have. So only bleet wrote into space that was never used. tar alone takes 0.65 to 0.96 s for 40,000 files where a folder was just deleted, and 1.9 to 3.2 s in a new one. Now all of them are deleted.
- **A disk that is left in peace between runs hides what real use costs.** With a `sync` before each run the ledger seemed to gain nothing. In the order of the benchmark, where other tools have just written 40,000 files, it decides the row.
- **Rented machines are not always quiet.** On some, waking a process took 0.2 ms and a third of the processor time went to others. bleet loses more time there than tar does. Before measuring: one process wakes another, and half of the time that has to take less than 0.05 ms.

The whole table was measured twice in the evening, one right after the other, on the same build. The [second one](numbers.md) is the one that counts, and that was decided before. The machines were quiet when the first began. At the start of the second it took twice as long to wake a process.

| Row | First table | Second table |
|---|---|---|
| A small job | 42 ms, ssh 72 ms | 25 ms, ssh 83 ms |
| 100 small jobs | 222 ms, ssh 238 ms | 492 ms, HyperQueue 351 ms |
| 1,000 files, first time | 40 ms, tar 48 ms | 150 ms, tar 61 ms |
| 1,000 files, unchanged | 31 ms, Mutagen 31 ms | 66 ms, Mutagen 47 ms |
| 40,000 files, first time | 0.65 s, tar 0.84 s | 1.09 s, ssh with rsync 3.26 s, tar 3.38 s |
| 40,000 files, unchanged | 205 ms, Mutagen 335 ms | 259 ms, Mutagen 328 ms |
| 1,000 files on a slow, far line | 1.63 s, tar 1.92 s | 1.64 s, tar 1.93 s |
| A line typed into a job | 1.6 ms, ssh 1.2 ms | 3.0 ms, ssh 1.9 ms |
| 200 MB of output | 0.99 s, ssh 1.06 s | 2.08 s, ssh 1.48 s |
| A dead machine | 14.1 s, Beszel 12.4 s | 14.7 s, Beszel 14.3 s |

A run before these two was stopped after four rows, on machines as busy as in the second table, and looked like it.

## Later that evening, at f4567d5

Two machines that stayed quiet, 1 ms apart, by the same rule: two whole tables, and the [second one](numbers.md) counts. Each time the best other tool stands beside bleet.

| | first | second |
|---|---|---|
| A small job | 15 ms, ssh 69 ms | 14 ms, ssh 58 ms |
| 100 small jobs | 98 ms, ssh 176 ms | 171 ms, ssh 162 ms |
| 1,000 files, first time | 28 ms, tar 32 ms | 29 ms, tar 41 ms |
| 1,000 files, unchanged | 14 ms, Mutagen 23 ms | 14 ms, Mutagen 20 ms |
| 40,000 files, first time | 485 ms, tar 608 ms | 498 ms, tar 656 ms |
| 40,000 files, unchanged | 160 ms, Mutagen 223 ms | 157 ms, Mutagen 224 ms |
| 1,000 files on a slow, far line | 1.64 s, tar 1.92 s | 1.63 s, tar 1.92 s |
| A line typed into a job | 1.2 ms, ssh 1.0 ms | 1.0 ms, ssh 0.8 ms |
| 200 MB of output | 1.78 s, ssh 1.78 s | 1.93 s, ssh 1.96 s |
| A dead machine | 14.7 s, Nomad 26.9 s | 14.1 s, Nomad 27.8 s |

Until then bleet was best in 6 of 15 tests, level in 2 and behind in 7. How much of the change comes from the program and how much from quieter machines, these tables can't tell. The comparisons in turns below can. 100 small jobs swing the most: ahead in the first table, level in the second.

What limits the rows that are not won:

- **100 small jobs, 1,000 files and the output, when other customers use the same host**: bleet loses more time than ssh and tar. For 1,000 files one cause was found on such a pair of machines. An agent measured how far away another machine is with a single question, and its own work was part of that time. One late answer made a machine 3 ms away a far one for half a minute, and files for a far machine are packed small and slowly: 201 ms instead of 75. Now the shortest of the last eight answers counts. In four turns each on that pair the old build took the machine for a far one in 20 to 39 of 140 questions and needed 90 ms (quartiles 75 to 183), the new one never did and needed 80 (74 to 93). tar needed 198. The 100 small jobs wait in line for the worker's agent, which starts one keeper after the other. A helper process that starts them gained nothing outside the noise (faster in 3 of 6 turns) and was taken out again. This page first said that bleet wakes more processes. Counting them showed that this is wrong: 303 times for 1,000 files, where tar through ssh takes 552, and 33 for a small job, where ssh with rsync takes 42. It is not load on the machine itself either. With 20 processes at work on its 16 cores bleet is ahead: 100 small jobs in 0.32 to 0.36 s, ssh 0.50 to 0.59 and HyperQueue 0.42 to 0.60. 1,000 files in 81 to 87 ms, tar 103 to 174.
- **A line typed into a job**: it goes through two agents, a file and the job's keeper, so that nothing is lost when the network breaks. Each of them has to wake up. ssh only passes it on.
- **200 MB of output**: the network's time. The kernel encrypts the tunnel on one core, for every tool. No process of bleet's is busy then.
- **Memory at rest**: 1.4 MB is the agent's own, where `sshd` has 1.1, and 3.1 MB are its program and OpenSSL's, mapped from the disk. A thousand ended jobs, which it knows for a day, take 0.7 MB more. That was 1.3 MB while each kept its command, environment and paths.
- **Processor at rest**: 9 ms a minute, for saying that the machine is there and measuring it. `sshd` does nothing at all.
- **Size**: 2.3 MB, and `sshd`, `ssh` and `rsync` together have 2.4. It was 3.5: a quarter of it was code that the compiler makes to read and write JSON, a whole reader for each of 91 types. `src/json.blood` has a derive of our own that makes one call for each field, and is held against the library's by a test. That is 0.7 MB. Building for size is the rest, and costs 3 to 6% of the speed, less than two runs differ.
