# Numbers

Measured 2026-12-24 at commit f4567d5, between two rented virtual machines with 16 cores (AMD EPYC), 32 GB of memory and Ubuntu 24.04, 1 ms apart on a WireGuard network of their own. Every tool uses the same network.

`bench/setup.sh` makes two throwaway machines ready, and `python3 bench/compare.py` repeats all of it. `bench/table.py` writes this page and the README's picture.

Until December 23 the machines had 8 cores, so older numbers don't compare. bleet runs with its default, which leaves two of a machine's cores to its owner: 14 jobs of one core at once here. HyperQueue's worker takes all 16. ssh and GNU parallel are told to run eight at once.

Rented machines share their processors with others. The measuring began once one process could wake another within 0.06 ms three times in a row, and then all of it ran twice. This is the second time, as was decided before. The [log of the climb](climb.md) has both.

The tools take turns, so a slow minute hits all of them. Before each first sending, what the same tool sent the last time is deleted. Until December 24 the script missed bleet's folder, so only bleet wrote to unused disk space, which is two to three times slower for any tool. The repair helped bleet. Each answer is checked, and a wrong one counts as a failure and not as a time. No tool gave a wrong answer. "Level" means less than 10% apart, which is about what the same tool differs by from one run to the next.

| | bleet | ssh with rsync | ssh with tar | Mutagen | GNU parallel | HyperQueue | Nomad | Netdata | Beszel | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|
| A small job, start to finish | **14 ms** | 58 ms |  |  | 733 ms | 64 ms | 1.06 s |  |  | 4.0x faster |
| 100 small jobs | 171 ms | **162 ms** |  |  | 400 ms | 193 ms | 4.31 s |  |  | level |
| Send 1,000 files for the first time | **29 ms** | 106 ms | 41 ms | 112 ms |  |  |  |  |  | 1.4x faster |
| Send 1,000 files again, nothing changed | **14 ms** | 68 ms |  | 20 ms |  |  |  |  |  | 1.5x faster |
| Send 40,000 files for the first time | **498 ms** | 1.24 s | 656 ms | 2.99 s |  |  |  |  |  | 1.3x faster |
| Send 40,000 files again, nothing changed | **157 ms** | 347 ms |  | 224 ms |  |  |  |  |  | 1.4x faster |
| Send 1,000 files over 5 Mbit/s and 150 ms | **1.63 s** | 3.27 s | 1.92 s | 3.77 s |  |  |  |  |  | 1.2x faster |
| Type a line into a job and read its answer | 1.0 ms | **0.8 ms** |  |  |  |  |  |  |  | 1.2x slower |
| 200 MB of output | **1.93 s** | 1.96 s |  |  | 2.77 s |  |  |  |  | level |
| Memory on a worker at rest | 5.4 MB | **1.9 MB** |  |  |  | 10.5 MB | 312 MB | 512 MB | 17.9 MB | 2.8x more |
| Processor on a worker at rest | 0.08% | **0.00%** |  |  |  | 0.02% | 3.62% | 8.47% | 0.05% | 0.08 points more |
| Size on a worker's disk | **2.3 MB** | 2.4 MB |  |  |  | 23.9 MB | 152 MB | 1,095 MB | 10.8 MB | level |
| The page, all that is loaded | **59 KB** |  |  |  |  |  |  | 7,091 KB | 1,072 KB | 18.1x less |
| The page, until both machines show | **50 ms** |  |  |  |  |  |  | 2.96 s | 177 ms | 3.5x faster |
| Until a dead machine is noticed | **14 s** |  |  |  |  |  | 28 s | 61 s | 36 s | 2.0x faster |

Behind in: type a line into a job and read its answer; memory on a worker at rest; processor on a worker at rest. The [log of the climb](climb.md) says what limits each and what comes next.

## Spread

| | | median | best | worst | tries |
|---|---|---|---|---|---|
| A small job, start to finish | bleet | 14 ms | 11 ms | 54 ms | 9 |
| A small job, start to finish | ssh with rsync | 58 ms | 56 ms | 71 ms | 9 |
| A small job, start to finish | GNU parallel | 733 ms | 711 ms | 933 ms | 9 |
| A small job, start to finish | HyperQueue | 64 ms | 60 ms | 92 ms | 9 |
| A small job, start to finish | Nomad | 1.06 s | 483 ms | 1.06 s | 9 |
| 100 small jobs | bleet | 171 ms | 158 ms | 235 ms | 5 |
| 100 small jobs | ssh with rsync | 162 ms | 160 ms | 179 ms | 5 |
| 100 small jobs | GNU parallel | 400 ms | 397 ms | 415 ms | 5 |
| 100 small jobs | HyperQueue | 193 ms | 187 ms | 410 ms | 5 |
| 100 small jobs | Nomad | 4.31 s | 4.07 s | 4.35 s | 5 |
| Send 1,000 files for the first time | bleet | 29 ms | 23 ms | 104 ms | 9 |
| Send 1,000 files for the first time | ssh with rsync | 106 ms | 97 ms | 116 ms | 9 |
| Send 1,000 files for the first time | ssh with tar | 41 ms | 31 ms | 110 ms | 9 |
| Send 1,000 files for the first time | Mutagen | 112 ms | 105 ms | 171 ms | 9 |
| Send 1,000 files again, nothing changed | bleet | 14 ms | 12 ms | 18 ms | 9 |
| Send 1,000 files again, nothing changed | ssh with rsync | 68 ms | 64 ms | 72 ms | 9 |
| Send 1,000 files again, nothing changed | Mutagen | 20 ms | 19 ms | 26 ms | 9 |
| Send 40,000 files for the first time | bleet | 498 ms | 493 ms | 2.62 s | 3 |
| Send 40,000 files for the first time | ssh with rsync | 1.24 s | 1.18 s | 2.03 s | 3 |
| Send 40,000 files for the first time | ssh with tar | 656 ms | 610 ms | 1.39 s | 3 |
| Send 40,000 files for the first time | Mutagen | 2.99 s | 2.85 s | 4.25 s | 3 |
| Send 40,000 files again, nothing changed | bleet | 157 ms | 152 ms | 181 ms | 5 |
| Send 40,000 files again, nothing changed | ssh with rsync | 347 ms | 313 ms | 354 ms | 5 |
| Send 40,000 files again, nothing changed | Mutagen | 224 ms | 214 ms | 238 ms | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | bleet | 1.63 s | 1.63 s | 1.63 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with rsync | 3.27 s | 3.18 s | 3.31 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with tar | 1.92 s | 1.92 s | 1.93 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | Mutagen | 3.77 s | 3.77 s | 3.77 s | 3 |
| Type a line into a job and read its answer | bleet | 1.0 ms | 0.7 ms | 1.0 ms | 9 |
| Type a line into a job and read its answer | ssh with rsync | 0.8 ms | 0.6 ms | 1.0 ms | 9 |
| 200 MB of output | bleet | 1.93 s | 1.86 s | 2.94 s | 5 |
| 200 MB of output | ssh with rsync | 1.96 s | 1.92 s | 28 s | 5 |
| 200 MB of output | GNU parallel | 2.77 s | 2.55 s | 8.35 s | 5 |
| Memory on a worker at rest | bleet | 5.4 MB | 5.4 MB | 5.4 MB | 1 |
| Memory on a worker at rest | ssh with rsync | 1.9 MB | 1.9 MB | 1.9 MB | 1 |
| Memory on a worker at rest | HyperQueue | 10.5 MB | 10.5 MB | 10.5 MB | 1 |
| Memory on a worker at rest | Nomad | 312 MB | 312 MB | 312 MB | 1 |
| Memory on a worker at rest | Netdata | 512 MB | 512 MB | 512 MB | 1 |
| Memory on a worker at rest | Beszel | 17.9 MB | 17.9 MB | 17.9 MB | 1 |
| Processor on a worker at rest | bleet | 0.08% | 0.08% | 0.08% | 1 |
| Processor on a worker at rest | ssh with rsync | 0.00% | 0.00% | 0.00% | 1 |
| Processor on a worker at rest | HyperQueue | 0.02% | 0.02% | 0.02% | 1 |
| Processor on a worker at rest | Nomad | 3.62% | 3.62% | 3.62% | 1 |
| Processor on a worker at rest | Netdata | 8.47% | 8.47% | 8.47% | 1 |
| Processor on a worker at rest | Beszel | 0.05% | 0.05% | 0.05% | 1 |
| Size on a worker's disk | bleet | 2.3 MB | 2.3 MB | 2.3 MB | 1 |
| Size on a worker's disk | ssh with rsync | 2.4 MB | 2.4 MB | 2.4 MB | 1 |
| Size on a worker's disk | HyperQueue | 23.9 MB | 23.9 MB | 23.9 MB | 1 |
| Size on a worker's disk | Nomad | 152 MB | 152 MB | 152 MB | 1 |
| Size on a worker's disk | Netdata | 1,095 MB | 1,095 MB | 1,095 MB | 1 |
| Size on a worker's disk | Beszel | 10.8 MB | 10.8 MB | 10.8 MB | 1 |
| The page, all that is loaded | bleet | 59 KB | 59 KB | 62 KB | 5 |
| The page, all that is loaded | Netdata | 7,091 KB | 7,091 KB | 7,092 KB | 5 |
| The page, all that is loaded | Beszel | 1,072 KB | 1,072 KB | 1,072 KB | 5 |
| The page, until both machines show | bleet | 50 ms | 43 ms | 65 ms | 5 |
| The page, until both machines show | Netdata | 2.96 s | 2.41 s | 4.22 s | 5 |
| The page, until both machines show | Beszel | 177 ms | 154 ms | 191 ms | 5 |
| Until a dead machine is noticed | bleet | 14 s | 14 s | 14 s | 1 |
| Until a dead machine is noticed | Nomad | 28 s | 28 s | 28 s | 1 |
| Until a dead machine is noticed | Netdata | 61 s | 61 s | 61 s | 1 |
| Until a dead machine is noticed | Beszel | 36 s | 36 s | 36 s | 1 |

## What the tools were asked to do

- **ssh with rsync, ssh with tar**: OpenSSH 9.6p1 with rsync 3.2.8 and a kept connection; GNU tar 1.35 through the same connection, with zstd 1.5.5 on the slow one. They set no limits, don't choose a machine, and lose the output when the network breaks.
- **Mutagen** 0.18.1.
- **GNU parallel** 20231122.
- **HyperQueue** 0.27.0, with rsync and ssh for the folder and the output.
- **Nomad** 2.1.1, asked through its API, with the file as the job's payload.
- **Netdata** 2.13.1.
- **Beszel** 0.21.2.
- Nomad has no folder to send, so it is missing in those rows. HyperQueue has none either and is only in the rows for jobs. Mutagen only syncs.
- At rest means a worker with nothing to do, watched for a minute, ten minutes after a fresh start of every tool, with all of its processes. For ssh that is `sshd`. `sshd` and HyperQueue's worker only wait there. bleet says every five seconds that it is there and measures its machine every twenty while nobody looks and no job runs, else every two. Beszel measures every minute, and Netdata every second.
- Size is what has to be on a worker: for ssh `sshd`, `ssh` and `rsync`, for Netdata its whole folder.
- A dead machine: its network goes away without a word. The time is until the other machine's own page or API calls it down. ssh and the others that only run commands never tell.

## Left out

- **Slurm, HTCondor, Kubernetes, Ray, Dask**: clusters that need a shared disk, images or programs written for them.
- **distcc, icecream, sccache, Bazel's remote execution**: they run compilers, not any command.
- **Ansible, pdsh, rush, Fabric**: they start the same `ssh`, so they can't be faster than it.
- **Unison, Syncthing, lsyncd**: two-way or without an answer to when a folder has arrived.
- **btop, htop, Glances**: one machine at a time, or no page.
