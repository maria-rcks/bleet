<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bleet" height="56">
</picture>

One command to run a job on whichever machine has room, and one page that shows them all.

> [!WARNING]
> Being repaired: don't use it for real work yet. After a power cut, `--back` can empty your own files, and other users of a job machine can fake a job's result.

## How much faster

<!-- numbers -->
Best of all in 4 of 15 rows, level in 3, behind in 8.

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

Behind in: 100 small jobs, send 1,000 files for the first time, send 40,000 files again, nothing changed, send 1,000 files over 5 Mbit/s and 150 ms, type a line into a job and read its answer, memory on a worker at rest, processor on a worker at rest and size on a worker's disk. The [log of the climb](docs/climb.md) says what limits each and what comes next.
<!-- /numbers -->

Bold is the best of a row. ssh, tar and rsync do less in that time: they set no limits, don't choose a machine, and lose the output when the network breaks. [How it was measured, the spread, and who was left out](docs/numbers.md).

## Use it

Written in [Blood](https://blood-lang.org). Early work: do not rely on it. [DESIGN.md](DESIGN.md) says how it works, [STATUS.md](STATUS.md) what is done and tested.

```console
$ bleet run --cores 8 --memory 16g --name "release build" --back dist -- make release
bleet: kept .env here, by the name a secret. --with <path> sends it
bleet: attic: 14 cores and 23 GB free, and the files are there from last time
...
bleet: 3 files came back
```

`bleet --help` lists every option.

## Set it up

Build it with `blood pkg fetch` and then `blood build bleet.main -o ./bleet` (Blood 0.0.19, clang 16 or newer, lld).

A machine that takes jobs needs Linux with systemd, `sudo` and OpenSSL 3. One that sends them needs OpenSSL 3, and `git` for folders that are git checkouts. The page shows more where there are `sqlite3` and `curl`. For a Mac, run `docs/build-mac.sh DIR` on Linux: that program has OpenSSL inside and needs nothing installed.

1. Put it at `/usr/local/bin/bleet` on every machine.
2. On each machine that takes jobs, run `docs/setup-user.sh <your user>` as root. It makes the user `bleet-jobs`, which jobs run as, and lets you start bleet's helpers as that user. Then close your home folder to others: `chmod o-rwx ~`.
3. On each machine, `bleet key` makes its key and prints its certificate.
4. Write `~/.config/bleet/bleet.json` and put the same file on every machine. `src/config.blood` explains each setting.

   ```json
   {
     "machines": [
       { "name": "attic", "key": "<certificate>", "address": "100.64.0.1:7117", "from": ["laptop", "rented"], "services": ["nginx"] },
       { "name": "rented", "key": "<certificate>", "address": "100.64.0.2:7117", "from": ["laptop"], "cores": 4, "memory_gb": 8, "cost": 60, "boat": { "size": "large", "most": 3 } },
       { "name": "laptop", "key": "<certificate>", "address": "100.64.0.3:7117", "sleeps": true }
     ],
     "trusted": ["100.64.0.3"],
     "trusted_hosts": ["attic:7118"]
   }
   ```

5. Run `bleet serve` as yourself. `docs/bleet.service` is a unit for it. Jobs need control groups, which the unit asks for.
6. Open `http://<address>:7118`. Devices in `trusted` go straight in. Everyone else needs the key that you put in `~/.config/bleet/page-key` (16 characters or more).

A changed `bleet.json` is taken over within seconds.

- **Replace a key:** run `bleet key --new` on that machine. In the list, make the old value `old_key` and the new one `key`. Once every machine has the list, remove `old_key`.
- **Withdraw a machine:** remove it from the list on the others, and from their `from`.

## Tests

`blood test` runs the tests that need no network. `test/many.sh "<machine> <machine>"`, from a machine of a running fleet, starts many quick jobs at once and checks that every line of every one arrives.

## License

[MIT](LICENSE)
