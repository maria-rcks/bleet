# Numbers

Measured 2026-12-24 at commit c29ab82, between two rented virtual machines with 16 cores (AMD EPYC), 32 GB of memory and Ubuntu 24.04, 1 ms apart on a WireGuard network of their own. Every tool uses the same network.

`bench/setup.sh` makes two throwaway machines ready, and `python3 bench/compare.py` repeats all of it. `bench/table.py` writes this page and the README's picture.

Until December 23 the machines had 8 cores, so older numbers don't compare. bleet runs with its default, which leaves two of a machine's cores to its owner: 14 jobs of one core at once here. HyperQueue's worker takes all 16. ssh and GNU parallel are told to run eight at once.

Rented machines share their processors with others. The measuring began once one process could wake another within 0.06 ms three times in a row, and then all of it ran twice. This is the second time, as was decided before. By then other customers used more of the same hosts, and bleet lost more time by that than ssh and tar. Why is not known yet. The [log of the climb](climb.md) has both.

The tools take turns, so a slow minute hits all of them. Before each first sending, what the same tool sent the last time is deleted. Until December 24 the script missed bleet's folder, so only bleet wrote to unused disk space, which is two to three times slower for any tool. The repair helped bleet. Each answer is checked, and a wrong one counts as a failure and not as a time. No tool gave a wrong answer. "Level" means less than 10% apart, which is about what the same tool differs by from one run to the next.

| | bleet | ssh with rsync | ssh with tar | Mutagen | GNU parallel | HyperQueue | Nomad | Netdata | Beszel | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|
| A small job, start to finish | **25 ms** | 83 ms |  |  | 1.11 s | 95 ms | 1.07 s |  |  | 3.4x faster |
| 100 small jobs | 492 ms | 452 ms |  |  | 1.07 s | **351 ms** | 5.58 s |  |  | 1.4x slower |
| Send 1,000 files for the first time | 150 ms | 152 ms | **61 ms** | 176 ms |  |  |  |  |  | 2.5x slower |
| Send 1,000 files again, nothing changed | 66 ms | 101 ms |  | **47 ms** |  |  |  |  |  | 1.4x slower |
| Send 40,000 files for the first time | **1.09 s** | 3.26 s | 3.38 s | 5.85 s |  |  |  |  |  | 3.0x faster |
| Send 40,000 files again, nothing changed | **259 ms** | 509 ms |  | 328 ms |  |  |  |  |  | 1.3x faster |
| Send 1,000 files over 5 Mbit/s and 150 ms | **1.64 s** | 3.33 s | 1.92 s | 3.82 s |  |  |  |  |  | 1.2x faster |
| Type a line into a job and read its answer | 3.0 ms | **1.9 ms** |  |  |  |  |  |  |  | 1.6x slower |
| 200 MB of output | 2.08 s | **1.48 s** |  |  | 3.01 s |  |  |  |  | 1.4x slower |
| Memory on a worker at rest | 5.4 MB | **2.0 MB** |  |  |  | 10.8 MB | 427 MB | 523 MB | 19.1 MB | 2.8x more |
| Processor on a worker at rest | 0.05% | **0.00%** |  |  |  | 0.02% | 4.10% | 7.66% | 0.05% | 0.05 points more |
| Size on a worker's disk | **2.3 MB** | 2.4 MB |  |  |  | 23.9 MB | 152 MB | 1,095 MB | 10.8 MB | level |
| The page, all that is loaded | **59 KB** |  |  |  |  |  |  | 7,094 KB | 1,072 KB | 18.0x less |
| The page, until both machines show | **78 ms** |  |  |  |  |  |  | 3.96 s | 304 ms | 3.9x faster |
| Until a dead machine is noticed | 15 s |  |  |  |  |  | 24 s | 61 s | **14 s** | level |

Behind in: 100 small jobs; send 1,000 files for the first time; send 1,000 files again, nothing changed; type a line into a job and read its answer; 200 MB of output; memory on a worker at rest; processor on a worker at rest. The [log of the climb](climb.md) says what limits each and what comes next.

## Spread

| | | median | best | worst | tries |
|---|---|---|---|---|---|
| A small job, start to finish | bleet | 25 ms | 16 ms | 45 ms | 9 |
| A small job, start to finish | ssh with rsync | 83 ms | 75 ms | 114 ms | 9 |
| A small job, start to finish | GNU parallel | 1.11 s | 998 ms | 1.27 s | 9 |
| A small job, start to finish | HyperQueue | 95 ms | 87 ms | 104 ms | 9 |
| A small job, start to finish | Nomad | 1.07 s | 1.02 s | 1.12 s | 9 |
| 100 small jobs | bleet | 492 ms | 464 ms | 3.16 s | 5 |
| 100 small jobs | ssh with rsync | 452 ms | 440 ms | 586 ms | 5 |
| 100 small jobs | GNU parallel | 1.07 s | 917 ms | 1.23 s | 5 |
| 100 small jobs | HyperQueue | 351 ms | 300 ms | 403 ms | 5 |
| 100 small jobs | Nomad | 5.58 s | 4.47 s | 12 s | 5 |
| Send 1,000 files for the first time | bleet | 150 ms | 135 ms | 159 ms | 9 |
| Send 1,000 files for the first time | ssh with rsync | 152 ms | 131 ms | 165 ms | 9 |
| Send 1,000 files for the first time | ssh with tar | 61 ms | 43 ms | 90 ms | 9 |
| Send 1,000 files for the first time | Mutagen | 176 ms | 147 ms | 183 ms | 9 |
| Send 1,000 files again, nothing changed | bleet | 66 ms | 24 ms | 148 ms | 9 |
| Send 1,000 files again, nothing changed | ssh with rsync | 101 ms | 92 ms | 112 ms | 9 |
| Send 1,000 files again, nothing changed | Mutagen | 47 ms | 28 ms | 55 ms | 9 |
| Send 40,000 files for the first time | bleet | 1.09 s | 783 ms | 12 s | 3 |
| Send 40,000 files for the first time | ssh with rsync | 3.26 s | 1.72 s | 3.33 s | 3 |
| Send 40,000 files for the first time | ssh with tar | 3.38 s | 1.01 s | 3.47 s | 3 |
| Send 40,000 files for the first time | Mutagen | 5.85 s | 4.29 s | 6.91 s | 3 |
| Send 40,000 files again, nothing changed | bleet | 259 ms | 218 ms | 545 ms | 5 |
| Send 40,000 files again, nothing changed | ssh with rsync | 509 ms | 473 ms | 530 ms | 5 |
| Send 40,000 files again, nothing changed | Mutagen | 328 ms | 311 ms | 333 ms | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | bleet | 1.64 s | 1.63 s | 1.68 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with rsync | 3.33 s | 3.19 s | 3.34 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with tar | 1.92 s | 1.92 s | 1.93 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | Mutagen | 3.82 s | 3.80 s | 3.85 s | 3 |
| Type a line into a job and read its answer | bleet | 3.0 ms | 2.7 ms | 3.2 ms | 9 |
| Type a line into a job and read its answer | ssh with rsync | 1.9 ms | 1.7 ms | 2.1 ms | 9 |
| 200 MB of output | bleet | 2.08 s | 1.28 s | 3.92 s | 5 |
| 200 MB of output | ssh with rsync | 1.48 s | 1.24 s | 1.77 s | 5 |
| 200 MB of output | GNU parallel | 3.01 s | 2.11 s | 3.98 s | 5 |
| Memory on a worker at rest | bleet | 5.4 MB | 5.4 MB | 5.4 MB | 1 |
| Memory on a worker at rest | ssh with rsync | 2.0 MB | 2.0 MB | 2.0 MB | 1 |
| Memory on a worker at rest | HyperQueue | 10.8 MB | 10.8 MB | 10.8 MB | 1 |
| Memory on a worker at rest | Nomad | 427 MB | 427 MB | 427 MB | 1 |
| Memory on a worker at rest | Netdata | 523 MB | 523 MB | 523 MB | 1 |
| Memory on a worker at rest | Beszel | 19.1 MB | 19.1 MB | 19.1 MB | 1 |
| Processor on a worker at rest | bleet | 0.05% | 0.05% | 0.05% | 1 |
| Processor on a worker at rest | ssh with rsync | 0.00% | 0.00% | 0.00% | 1 |
| Processor on a worker at rest | HyperQueue | 0.02% | 0.02% | 0.02% | 1 |
| Processor on a worker at rest | Nomad | 4.10% | 4.10% | 4.10% | 1 |
| Processor on a worker at rest | Netdata | 7.66% | 7.66% | 7.66% | 1 |
| Processor on a worker at rest | Beszel | 0.05% | 0.05% | 0.05% | 1 |
| Size on a worker's disk | bleet | 2.3 MB | 2.3 MB | 2.3 MB | 1 |
| Size on a worker's disk | ssh with rsync | 2.4 MB | 2.4 MB | 2.4 MB | 1 |
| Size on a worker's disk | HyperQueue | 23.9 MB | 23.9 MB | 23.9 MB | 1 |
| Size on a worker's disk | Nomad | 152 MB | 152 MB | 152 MB | 1 |
| Size on a worker's disk | Netdata | 1,095 MB | 1,095 MB | 1,095 MB | 1 |
| Size on a worker's disk | Beszel | 10.8 MB | 10.8 MB | 10.8 MB | 1 |
| The page, all that is loaded | bleet | 59 KB | 59 KB | 60 KB | 5 |
| The page, all that is loaded | Netdata | 7,094 KB | 7,094 KB | 7,095 KB | 5 |
| The page, all that is loaded | Beszel | 1,072 KB | 1,072 KB | 1,072 KB | 5 |
| The page, until both machines show | bleet | 78 ms | 59 ms | 106 ms | 5 |
| The page, until both machines show | Netdata | 3.96 s | 3.35 s | 4.58 s | 5 |
| The page, until both machines show | Beszel | 304 ms | 244 ms | 401 ms | 5 |
| Until a dead machine is noticed | bleet | 15 s | 15 s | 15 s | 1 |
| Until a dead machine is noticed | Nomad | 24 s | 24 s | 24 s | 1 |
| Until a dead machine is noticed | Netdata | 61 s | 61 s | 61 s | 1 |
| Until a dead machine is noticed | Beszel | 14 s | 14 s | 14 s | 1 |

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
