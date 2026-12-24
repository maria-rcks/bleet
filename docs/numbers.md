# Numbers

Measured 2026-12-24 at commit 03d458a, between two rented virtual machines with 16 cores (AMD EPYC), 32 GB of memory and Ubuntu 24.04, 1 ms apart on a WireGuard network of their own. Every tool uses the same network.

`bench/setup.sh` makes two throwaway machines ready, and `python3 bench/compare.py` repeats all of it. `bench/table.py` writes this page and the README's picture.

The tools take turns, so a slow minute hits all of them. Each answer is checked, and a wrong one counts as a failure and not as a time. No tool gave a wrong answer. "Level" means less than 10% apart, which is about what the same tool differs by from one run to the next.

| | bleet | ssh with rsync | ssh with tar | Mutagen | GNU parallel | HyperQueue | Nomad | Netdata | Beszel | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|
| A small job, start to finish | **16 ms** | 64 ms |  |  | 778 ms | 72 ms | 1.06 s |  |  | 4.0x faster |
| 100 small jobs | **169 ms** | 185 ms |  |  | 432 ms | 231 ms | 4.53 s |  |  | level |
| Send 1,000 files for the first time | **31 ms** | 103 ms | 40 ms | 119 ms |  |  |  |  |  | 1.3x faster |
| Send 1,000 files again, nothing changed | **15 ms** | 71 ms |  | 25 ms |  |  |  |  |  | 1.6x faster |
| Send 40,000 files for the first time | 685 ms | 1.09 s | **637 ms** | 2.92 s |  |  |  |  |  | level |
| Send 40,000 files again, nothing changed | **153 ms** | 314 ms |  | 218 ms |  |  |  |  |  | 1.4x faster |
| Send 1,000 files over 5 Mbit/s and 150 ms | **1.65 s** | 3.30 s | 1.94 s | 3.76 s |  |  |  |  |  | 1.2x faster |
| Type a line into a job and read its answer | 0.9 ms | **0.8 ms** |  |  |  |  |  |  |  | 1.1x slower |
| 200 MB of output | 856 ms | **802 ms** |  |  | 1.65 s |  |  |  |  | level |
| Memory on a worker at rest | 7.1 MB | **1.9 MB** |  |  |  | 10.5 MB | 733 MB | 514 MB | 17.2 MB | 3.8x more |
| Processor on a worker at rest | 0.03% | 0.00% |  |  |  | 0.00% | 5.35% | 5.50% | **0.00%** | 0.03 points more |
| Size on a worker's disk | 3.5 MB | **2.4 MB** |  |  |  | 23.9 MB | 152 MB | 1,095 MB | 10.8 MB | 1.5x larger |
| The page, all that is loaded | **93 KB** |  |  |  |  |  |  | 7,093 KB | 1,072 KB | 11.6x less |
| The page, until both machines show | **48 ms** |  |  |  |  |  |  | 2.56 s | 163 ms | 3.4x faster |
| Until a dead machine is noticed | **14 s** |  |  |  |  |  | 15 s | 61 s | 42 s | level |

Behind in: type a line into a job and read its answer; memory on a worker at rest; processor on a worker at rest; size on a worker's disk. The [log of the climb](climb.md) says what limits each and what comes next.

## Spread

| | | median | best | worst | tries |
|---|---|---|---|---|---|
| A small job, start to finish | bleet | 16 ms | 14 ms | 102 ms | 9 |
| A small job, start to finish | ssh with rsync | 64 ms | 61 ms | 86 ms | 9 |
| A small job, start to finish | GNU parallel | 778 ms | 745 ms | 1.21 s | 9 |
| A small job, start to finish | HyperQueue | 72 ms | 68 ms | 180 ms | 9 |
| A small job, start to finish | Nomad | 1.06 s | 820 ms | 1.07 s | 9 |
| 100 small jobs | bleet | 169 ms | 138 ms | 725 ms | 5 |
| 100 small jobs | ssh with rsync | 185 ms | 178 ms | 202 ms | 5 |
| 100 small jobs | GNU parallel | 432 ms | 409 ms | 467 ms | 5 |
| 100 small jobs | HyperQueue | 231 ms | 206 ms | 309 ms | 5 |
| 100 small jobs | Nomad | 4.53 s | 4.38 s | 6.41 s | 5 |
| Send 1,000 files for the first time | bleet | 31 ms | 27 ms | 199 ms | 9 |
| Send 1,000 files for the first time | ssh with rsync | 103 ms | 99 ms | 447 ms | 9 |
| Send 1,000 files for the first time | ssh with tar | 40 ms | 36 ms | 442 ms | 9 |
| Send 1,000 files for the first time | Mutagen | 119 ms | 111 ms | 673 ms | 9 |
| Send 1,000 files again, nothing changed | bleet | 15 ms | 13 ms | 22 ms | 9 |
| Send 1,000 files again, nothing changed | ssh with rsync | 71 ms | 70 ms | 74 ms | 9 |
| Send 1,000 files again, nothing changed | Mutagen | 25 ms | 22 ms | 28 ms | 9 |
| Send 40,000 files for the first time | bleet | 685 ms | 646 ms | 2.74 s | 3 |
| Send 40,000 files for the first time | ssh with rsync | 1.09 s | 865 ms | 2.53 s | 3 |
| Send 40,000 files for the first time | ssh with tar | 637 ms | 598 ms | 2.14 s | 3 |
| Send 40,000 files for the first time | Mutagen | 2.92 s | 2.80 s | 6.70 s | 3 |
| Send 40,000 files again, nothing changed | bleet | 153 ms | 142 ms | 186 ms | 5 |
| Send 40,000 files again, nothing changed | ssh with rsync | 314 ms | 292 ms | 326 ms | 5 |
| Send 40,000 files again, nothing changed | Mutagen | 218 ms | 206 ms | 225 ms | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | bleet | 1.65 s | 1.61 s | 1.66 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with rsync | 3.30 s | 3.18 s | 3.33 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with tar | 1.94 s | 1.93 s | 1.96 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | Mutagen | 3.76 s | 3.75 s | 3.77 s | 3 |
| Type a line into a job and read its answer | bleet | 0.9 ms | 0.7 ms | 1.3 ms | 9 |
| Type a line into a job and read its answer | ssh with rsync | 0.8 ms | 0.6 ms | 1.2 ms | 9 |
| 200 MB of output | bleet | 856 ms | 698 ms | 1.15 s | 5 |
| 200 MB of output | ssh with rsync | 802 ms | 741 ms | 1.05 s | 5 |
| 200 MB of output | GNU parallel | 1.65 s | 1.58 s | 1.76 s | 5 |
| Memory on a worker at rest | bleet | 7.1 MB | 7.1 MB | 7.1 MB | 1 |
| Memory on a worker at rest | ssh with rsync | 1.9 MB | 1.9 MB | 1.9 MB | 1 |
| Memory on a worker at rest | HyperQueue | 10.5 MB | 10.5 MB | 10.5 MB | 1 |
| Memory on a worker at rest | Nomad | 733 MB | 733 MB | 733 MB | 1 |
| Memory on a worker at rest | Netdata | 514 MB | 514 MB | 514 MB | 1 |
| Memory on a worker at rest | Beszel | 17.2 MB | 17.2 MB | 17.2 MB | 1 |
| Processor on a worker at rest | bleet | 0.03% | 0.03% | 0.03% | 1 |
| Processor on a worker at rest | ssh with rsync | 0.00% | 0.00% | 0.00% | 1 |
| Processor on a worker at rest | HyperQueue | 0.00% | 0.00% | 0.00% | 1 |
| Processor on a worker at rest | Nomad | 5.35% | 5.35% | 5.35% | 1 |
| Processor on a worker at rest | Netdata | 5.50% | 5.50% | 5.50% | 1 |
| Processor on a worker at rest | Beszel | 0.00% | 0.00% | 0.00% | 1 |
| Size on a worker's disk | bleet | 3.5 MB | 3.5 MB | 3.5 MB | 1 |
| Size on a worker's disk | ssh with rsync | 2.4 MB | 2.4 MB | 2.4 MB | 1 |
| Size on a worker's disk | HyperQueue | 23.9 MB | 23.9 MB | 23.9 MB | 1 |
| Size on a worker's disk | Nomad | 152 MB | 152 MB | 152 MB | 1 |
| Size on a worker's disk | Netdata | 1,095 MB | 1,095 MB | 1,095 MB | 1 |
| Size on a worker's disk | Beszel | 10.8 MB | 10.8 MB | 10.8 MB | 1 |
| The page, all that is loaded | bleet | 93 KB | 93 KB | 104 KB | 5 |
| The page, all that is loaded | Netdata | 7,093 KB | 7,093 KB | 7,093 KB | 5 |
| The page, all that is loaded | Beszel | 1,072 KB | 1,072 KB | 1,072 KB | 5 |
| The page, until both machines show | bleet | 48 ms | 42 ms | 78 ms | 5 |
| The page, until both machines show | Netdata | 2.56 s | 2.49 s | 2.72 s | 5 |
| The page, until both machines show | Beszel | 163 ms | 141 ms | 383 ms | 5 |
| Until a dead machine is noticed | bleet | 14 s | 14 s | 14 s | 1 |
| Until a dead machine is noticed | Nomad | 15 s | 15 s | 15 s | 1 |
| Until a dead machine is noticed | Netdata | 61 s | 61 s | 61 s | 1 |
| Until a dead machine is noticed | Beszel | 42 s | 42 s | 42 s | 1 |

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
