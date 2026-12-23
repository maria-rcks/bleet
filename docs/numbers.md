# Numbers

Measured 2026-12-23 at commit b79aca5, between two rented virtual machines with 8 cores (AMD EPYC), 16 GB of memory and Ubuntu 24.04, 3 ms apart on a WireGuard network of their own. Every tool uses the same network.

`bench/setup.sh` makes two throwaway machines ready, and `python3 bench/compare.py` repeats all of it. `bench/table.py` writes this page and the README's picture.

The tools take turns, so a slow minute hits all of them. Each answer is checked, and a wrong one counts as a failure and not as a time. No tool gave a wrong answer. "Level" means less than 10% apart, which is about what the same tool differs by from one run to the next.

| | bleet | ssh with rsync | ssh with tar | Mutagen | GNU parallel | HyperQueue | Nomad | Netdata | Beszel | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|
| A small job, start to finish | **30 ms** | 104 ms |  |  | 587 ms | 130 ms | 1.07 s |  |  | 3.5x faster |
| 100 small jobs | 749 ms | **607 ms** |  |  | 877 ms | 784 ms | 4.51 s |  |  | 1.2x slower |
| Send 1,000 files for the first time | 167 ms | 355 ms | **141 ms** | 240 ms |  |  |  |  |  | 1.2x slower |
| Send 1,000 files again, nothing changed | **34 ms** | 106 ms |  | 42 ms |  |  |  |  |  | 1.2x faster |
| Send 40,000 files for the first time | 2.01 s | 1.96 s | **1.52 s** | 3.92 s |  |  |  |  |  | 1.3x slower |
| Send 40,000 files again, nothing changed | 314 ms | 479 ms |  | **260 ms** |  |  |  |  |  | 1.2x slower |
| Send 1,000 files over 5 Mbit/s and 150 ms | 2.19 s | 3.26 s | **1.95 s** | 3.88 s |  |  |  |  |  | 1.1x slower |
| Type a line into a job and read its answer | 3.9 ms | **3.5 ms** |  |  |  |  |  |  |  | 1.1x slower |
| 200 MB of output | 11 s | **9.32 s** |  |  | 11 s |  |  |  |  | 1.2x slower |
| Memory on a worker at rest | 6.8 MB | **1.9 MB** |  |  |  | 10.2 MB | 884 MB | 658 MB | 16.6 MB | 3.5x more |
| Processor on a worker at rest | 0.10% | **0.00%** |  |  |  | 0.02% | 7.80% | 5.03% | 0.02% | 0.10 points more |
| Size on a worker's disk | 3.1 MB | **2.4 MB** |  |  |  | 23.9 MB | 152 MB | 1,095 MB | 10.8 MB | 1.3x larger |
| The page, all that is loaded | **72 KB** |  |  |  |  |  |  | 7,098 KB | 1,072 KB | 15.0x less |
| The page, until both machines show | **77 ms** |  |  |  |  |  |  | 4.36 s | 267 ms | 3.5x faster |
| Until a dead machine is noticed | **14 s** |  |  |  |  |  | 15 s | 61 s | 18 s | level |

Behind in: 100 small jobs; send 1,000 files for the first time; send 40,000 files for the first time; send 40,000 files again, nothing changed; send 1,000 files over 5 Mbit/s and 150 ms; type a line into a job and read its answer; 200 MB of output; memory on a worker at rest; processor on a worker at rest; size on a worker's disk. The [log of the climb](climb.md) says what limits each and what comes next.

## Spread

| | | median | best | worst | tries |
|---|---|---|---|---|---|
| A small job, start to finish | bleet | 30 ms | 25 ms | 245 ms | 9 |
| A small job, start to finish | ssh with rsync | 104 ms | 94 ms | 310 ms | 9 |
| A small job, start to finish | GNU parallel | 587 ms | 373 ms | 838 ms | 9 |
| A small job, start to finish | HyperQueue | 130 ms | 107 ms | 533 ms | 9 |
| A small job, start to finish | Nomad | 1.07 s | 693 ms | 1.47 s | 9 |
| 100 small jobs | bleet | 749 ms | 593 ms | 1.32 s | 5 |
| 100 small jobs | ssh with rsync | 607 ms | 380 ms | 1.09 s | 5 |
| 100 small jobs | GNU parallel | 877 ms | 653 ms | 990 ms | 5 |
| 100 small jobs | HyperQueue | 784 ms | 408 ms | 1.23 s | 5 |
| 100 small jobs | Nomad | 4.51 s | 3.22 s | 4.53 s | 5 |
| Send 1,000 files for the first time | bleet | 167 ms | 108 ms | 349 ms | 9 |
| Send 1,000 files for the first time | ssh with rsync | 355 ms | 159 ms | 932 ms | 9 |
| Send 1,000 files for the first time | ssh with tar | 141 ms | 57 ms | 711 ms | 9 |
| Send 1,000 files for the first time | Mutagen | 240 ms | 199 ms | 637 ms | 9 |
| Send 1,000 files again, nothing changed | bleet | 34 ms | 26 ms | 289 ms | 9 |
| Send 1,000 files again, nothing changed | ssh with rsync | 106 ms | 99 ms | 531 ms | 9 |
| Send 1,000 files again, nothing changed | Mutagen | 42 ms | 38 ms | 260 ms | 9 |
| Send 40,000 files for the first time | bleet | 2.01 s | 1.76 s | 2.45 s | 3 |
| Send 40,000 files for the first time | ssh with rsync | 1.96 s | 1.73 s | 2.09 s | 3 |
| Send 40,000 files for the first time | ssh with tar | 1.52 s | 1.32 s | 2.64 s | 3 |
| Send 40,000 files for the first time | Mutagen | 3.92 s | 3.74 s | 5.31 s | 3 |
| Send 40,000 files again, nothing changed | bleet | 314 ms | 286 ms | 325 ms | 5 |
| Send 40,000 files again, nothing changed | ssh with rsync | 479 ms | 466 ms | 489 ms | 5 |
| Send 40,000 files again, nothing changed | Mutagen | 260 ms | 256 ms | 272 ms | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | bleet | 2.19 s | 2.17 s | 2.21 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with rsync | 3.26 s | 3.23 s | 3.67 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with tar | 1.95 s | 1.92 s | 1.95 s | 3 |
| Send 1,000 files over 5 Mbit/s and 150 ms | Mutagen | 3.88 s | 3.87 s | 3.89 s | 3 |
| Type a line into a job and read its answer | bleet | 3.9 ms | 3.6 ms | 4.5 ms | 9 |
| Type a line into a job and read its answer | ssh with rsync | 3.5 ms | 3.4 ms | 3.6 ms | 9 |
| 200 MB of output | bleet | 11 s | 8.47 s | 12 s | 5 |
| 200 MB of output | ssh with rsync | 9.32 s | 8.85 s | 11 s | 5 |
| 200 MB of output | GNU parallel | 11 s | 8.88 s | 15 s | 5 |
| Memory on a worker at rest | bleet | 6.8 MB | 6.8 MB | 6.8 MB | 1 |
| Memory on a worker at rest | ssh with rsync | 1.9 MB | 1.9 MB | 1.9 MB | 1 |
| Memory on a worker at rest | HyperQueue | 10.2 MB | 10.2 MB | 10.2 MB | 1 |
| Memory on a worker at rest | Nomad | 884 MB | 884 MB | 884 MB | 1 |
| Memory on a worker at rest | Netdata | 658 MB | 658 MB | 658 MB | 1 |
| Memory on a worker at rest | Beszel | 16.6 MB | 16.6 MB | 16.6 MB | 1 |
| Processor on a worker at rest | bleet | 0.10% | 0.10% | 0.10% | 1 |
| Processor on a worker at rest | ssh with rsync | 0.00% | 0.00% | 0.00% | 1 |
| Processor on a worker at rest | HyperQueue | 0.02% | 0.02% | 0.02% | 1 |
| Processor on a worker at rest | Nomad | 7.80% | 7.80% | 7.80% | 1 |
| Processor on a worker at rest | Netdata | 5.03% | 5.03% | 5.03% | 1 |
| Processor on a worker at rest | Beszel | 0.02% | 0.02% | 0.02% | 1 |
| Size on a worker's disk | bleet | 3.1 MB | 3.1 MB | 3.1 MB | 1 |
| Size on a worker's disk | ssh with rsync | 2.4 MB | 2.4 MB | 2.4 MB | 1 |
| Size on a worker's disk | HyperQueue | 23.9 MB | 23.9 MB | 23.9 MB | 1 |
| Size on a worker's disk | Nomad | 152 MB | 152 MB | 152 MB | 1 |
| Size on a worker's disk | Netdata | 1,095 MB | 1,095 MB | 1,095 MB | 1 |
| Size on a worker's disk | Beszel | 10.8 MB | 10.8 MB | 10.8 MB | 1 |
| The page, all that is loaded | bleet | 72 KB | 71 KB | 78 KB | 5 |
| The page, all that is loaded | Netdata | 7,098 KB | 7,098 KB | 7,098 KB | 5 |
| The page, all that is loaded | Beszel | 1,072 KB | 1,072 KB | 1,073 KB | 5 |
| The page, until both machines show | bleet | 77 ms | 64 ms | 95 ms | 5 |
| The page, until both machines show | Netdata | 4.36 s | 3.53 s | 10 s | 5 |
| The page, until both machines show | Beszel | 267 ms | 231 ms | 569 ms | 5 |
| Until a dead machine is noticed | bleet | 14 s | 14 s | 14 s | 1 |
| Until a dead machine is noticed | Nomad | 15 s | 15 s | 15 s | 1 |
| Until a dead machine is noticed | Netdata | 61 s | 61 s | 61 s | 1 |
| Until a dead machine is noticed | Beszel | 18 s | 18 s | 18 s | 1 |

## What the tools were asked to do

- **ssh with rsync, ssh with tar**: OpenSSH 9.6p1 with rsync 3.2.8 and a kept connection; GNU tar 1.35 through the same connection, with zstd 1.5.5 on the slow one. They set no limits, don't choose a machine, and lose the output when the network breaks. bleet does all of it in the same time.
- **Mutagen** 0.18.1.
- **GNU parallel** 20231122.
- **HyperQueue** 0.27.0, with rsync and ssh for the folder and the output.
- **Nomad** 2.1.1, asked through its API, with the file as the job's payload.
- **Netdata** 2.13.1.
- **Beszel** 0.21.2.
- Nomad has no folder to send, so it is missing in those rows. HyperQueue has none either and is only in the rows for jobs. Mutagen only syncs.
- At rest means a worker with nothing to do, watched for a minute, ten minutes after a fresh start of every tool, with all of its processes. For ssh that is `sshd`. `sshd` and HyperQueue's worker only wait there. bleet measures its machine every two seconds, Beszel every minute, and Netdata every second. After heavy use bleet's agent holds up to 36 MB.
- Size is what has to be on a worker: for ssh `sshd`, `ssh` and `rsync`, for Netdata its whole folder.
- A dead machine: its network goes away without a word. The time is until the other machine's own page or API calls it down. ssh and the others that only run commands never tell.

## Left out

- **Slurm, HTCondor, Kubernetes, Ray, Dask**: clusters that need a shared disk, images or programs written for them.
- **distcc, icecream, sccache, Bazel's remote execution**: they run compilers, not any command.
- **Ansible, pdsh, rush, Fabric**: they start the same `ssh`, so they can't be faster than it.
- **Unison, Syncthing, lsyncd**: two-way or without an answer to when a folder has arrived.
- **btop, htop, Glances**: one machine at a time, or no page.
