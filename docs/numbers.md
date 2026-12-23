# Numbers

Measured before the [known faults](../STATUS.md#known-faults) were found. The way jobs are started has to change, so all of this will be measured again on the repaired build.

Measured 2026-12-23 at commit 9764b84; send 1,000 files over 5 Mbit/s and 150 ms at 8e1443e and the change after it, between two rented virtual machines with 8 cores (AMD EPYC), 16 GB of memory and Ubuntu 24.04, 3 ms apart on a WireGuard network of their own. Every tool uses the same network.

`bench/setup.sh` makes two throwaway machines ready, and `python3 bench/compare.py` repeats all of it. `bench/table.py` writes this page and the README's table.

The tools take turns, so a slow minute hits all of them. Each answer is checked, and a wrong one counts as a failure and not as a time. No tool gave a wrong answer. "Level" means less than 10% apart, which is about what the same tool differs by from one run to the next.

| | bleet | ssh with rsync | ssh with tar | Mutagen | GNU parallel | HyperQueue | Nomad | Netdata | Beszel | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|
| A small job, start to finish | **31 ms** | 105 ms |  |  | 438 ms | 117 ms | 1.07 s |  |  | 3.4x faster |
| 100 small jobs | 571 ms | 540 ms |  |  | 1.10 s | **347 ms** | 3.37 s |  |  | 1.6x slower |
| Send 1,000 files for the first time | 158 ms | 178 ms | **88 ms** | 254 ms |  |  |  |  |  | 1.8x slower |
| Send 1,000 files again, nothing changed | **45 ms** | 125 ms |  | 78 ms |  |  |  |  |  | 1.7x faster |
| Send 40,000 files for the first time | **2.13 s** | 2.13 s | 2.23 s | 4.80 s |  |  |  |  |  | level |
| Send 40,000 files again, nothing changed | 590 ms | 630 ms |  | **345 ms** |  |  |  |  |  | 1.7x slower |
| Send 1,000 files over 5 Mbit/s and 150 ms | 2.36 s | 3.37 s | **1.94 s** | 3.87 s |  |  |  |  |  | 1.2x slower |
| Type a line into a job and read its answer | 5.4 ms | **3.6 ms** |  |  |  |  |  |  |  | 1.5x slower |
| 200 MB of output | 12 s | **12 s** |  |  | 13 s |  |  |  |  | level |
| Memory on a worker at rest | 5.4 MB | **1.8 MB** |  |  |  | 2.8 MB | 745 MB | 379 MB | 13.2 MB | 2.9x more |
| Processor on a worker at rest | 0.13% | 0.00% |  |  |  | **0.00%** | 7.16% | 7.57% | 0.02% | 0.13 points more |
| Size on a worker's disk | 3.0 MB | **2.4 MB** |  |  |  | 23.9 MB | 152 MB | 1,095 MB | 10.8 MB | 1.3x larger |
| The page, all that is loaded | **64 KB** |  |  |  |  |  |  | 7,103 KB | 1,072 KB | 16.6x less |
| The page, until both machines show | **274 ms** |  |  |  |  |  |  | 12 s | 794 ms | 2.9x faster |
| Until a dead machine is noticed | **15 s** |  |  |  |  |  | 15 s | 61 s | 30 s | level |

## Spread

| | | median | best | worst | tries |
|---|---|---|---|---|---|
| A small job, start to finish | bleet | 31 ms | 24 ms | 59 ms | 9 |
| A small job, start to finish | ssh with rsync | 105 ms | 94 ms | 113 ms | 9 |
| A small job, start to finish | GNU parallel | 438 ms | 387 ms | 661 ms | 9 |
| A small job, start to finish | HyperQueue | 117 ms | 113 ms | 132 ms | 9 |
| A small job, start to finish | Nomad | 1.07 s | 848 ms | 1.10 s | 9 |
| 100 small jobs | bleet | 571 ms | 462 ms | 706 ms | 5 |
| 100 small jobs | ssh with rsync | 540 ms | 510 ms | 580 ms | 5 |
| 100 small jobs | GNU parallel | 1.10 s | 952 ms | 1.32 s | 5 |
| 100 small jobs | HyperQueue | 347 ms | 323 ms | 369 ms | 5 |
| 100 small jobs | Nomad | 3.37 s | 3.12 s | 4.41 s | 5 |
| Send 1,000 files for the first time | bleet | 158 ms | 130 ms | 229 ms | 9 |
| Send 1,000 files for the first time | ssh with rsync | 178 ms | 167 ms | 236 ms | 9 |
| Send 1,000 files for the first time | ssh with tar | 88 ms | 70 ms | 92 ms | 9 |
| Send 1,000 files for the first time | Mutagen | 254 ms | 223 ms | 320 ms | 9 |
| Send 1,000 files again, nothing changed | bleet | 45 ms | 40 ms | 57 ms | 9 |
| Send 1,000 files again, nothing changed | ssh with rsync | 125 ms | 116 ms | 135 ms | 9 |
| Send 1,000 files again, nothing changed | Mutagen | 78 ms | 45 ms | 90 ms | 9 |
| Send 40,000 files for the first time | bleet | 2.13 s | 1.86 s | 2.15 s | 3 |
| Send 40,000 files for the first time | ssh with rsync | 2.13 s | 2.02 s | 2.40 s | 3 |
| Send 40,000 files for the first time | ssh with tar | 2.23 s | 2.12 s | 2.27 s | 3 |
| Send 40,000 files for the first time | Mutagen | 4.80 s | 4.53 s | 4.86 s | 3 |
| Send 40,000 files again, nothing changed | bleet | 590 ms | 544 ms | 638 ms | 5 |
| Send 40,000 files again, nothing changed | ssh with rsync | 630 ms | 615 ms | 740 ms | 5 |
| Send 40,000 files again, nothing changed | Mutagen | 345 ms | 336 ms | 531 ms | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | bleet | 2.36 s | 2.36 s | 2.41 s | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with rsync | 3.37 s | 3.22 s | 3.68 s | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | ssh with tar | 1.94 s | 1.93 s | 1.96 s | 5 |
| Send 1,000 files over 5 Mbit/s and 150 ms | Mutagen | 3.87 s | 3.86 s | 3.89 s | 5 |
| Type a line into a job and read its answer | bleet | 5.4 ms | 4.7 ms | 6.6 ms | 9 |
| Type a line into a job and read its answer | ssh with rsync | 3.6 ms | 3.3 ms | 4.0 ms | 9 |
| 200 MB of output | bleet | 12 s | 11 s | 22 s | 5 |
| 200 MB of output | ssh with rsync | 12 s | 11 s | 13 s | 5 |
| 200 MB of output | GNU parallel | 13 s | 13 s | 15 s | 5 |
| Memory on a worker at rest | bleet | 5.4 MB | 5.4 MB | 5.4 MB | 1 |
| Memory on a worker at rest | ssh with rsync | 1.8 MB | 1.8 MB | 1.8 MB | 1 |
| Memory on a worker at rest | HyperQueue | 2.8 MB | 2.8 MB | 2.8 MB | 1 |
| Memory on a worker at rest | Nomad | 745 MB | 745 MB | 745 MB | 1 |
| Memory on a worker at rest | Netdata | 379 MB | 379 MB | 379 MB | 1 |
| Memory on a worker at rest | Beszel | 13.2 MB | 13.2 MB | 13.2 MB | 1 |
| Processor on a worker at rest | bleet | 0.13% | 0.13% | 0.13% | 1 |
| Processor on a worker at rest | ssh with rsync | 0.00% | 0.00% | 0.00% | 1 |
| Processor on a worker at rest | HyperQueue | 0.00% | 0.00% | 0.00% | 1 |
| Processor on a worker at rest | Nomad | 7.16% | 7.16% | 7.16% | 1 |
| Processor on a worker at rest | Netdata | 7.57% | 7.57% | 7.57% | 1 |
| Processor on a worker at rest | Beszel | 0.02% | 0.02% | 0.02% | 1 |
| Size on a worker's disk | bleet | 3.0 MB | 3.0 MB | 3.0 MB | 1 |
| Size on a worker's disk | ssh with rsync | 2.4 MB | 2.4 MB | 2.4 MB | 1 |
| Size on a worker's disk | HyperQueue | 23.9 MB | 23.9 MB | 23.9 MB | 1 |
| Size on a worker's disk | Nomad | 152 MB | 152 MB | 152 MB | 1 |
| Size on a worker's disk | Netdata | 1,095 MB | 1,095 MB | 1,095 MB | 1 |
| Size on a worker's disk | Beszel | 10.8 MB | 10.8 MB | 10.8 MB | 1 |
| The page, all that is loaded | bleet | 64 KB | 61 KB | 65 KB | 5 |
| The page, all that is loaded | Netdata | 7,103 KB | 7,102 KB | 7,103 KB | 5 |
| The page, all that is loaded | Beszel | 1,072 KB | 1,072 KB | 1,072 KB | 5 |
| The page, until both machines show | bleet | 274 ms | 219 ms | 288 ms | 5 |
| The page, until both machines show | Netdata | 12 s | 9.31 s | 14 s | 5 |
| The page, until both machines show | Beszel | 794 ms | 543 ms | 956 ms | 5 |
| Until a dead machine is noticed | bleet | 15 s | 15 s | 15 s | 1 |
| Until a dead machine is noticed | Nomad | 15 s | 15 s | 15 s | 1 |
| Until a dead machine is noticed | Netdata | 61 s | 61 s | 61 s | 1 |
| Until a dead machine is noticed | Beszel | 30 s | 30 s | 30 s | 1 |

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
