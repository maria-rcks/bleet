<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bleet" height="56">
</picture>

One command to run a job on whichever machine has room, and one page that shows them all.

Written in [Blood](https://blood-lang.org). Early work: do not rely on it. [DESIGN.md](DESIGN.md) says how it works, [STATUS.md](STATUS.md) what is done and tested.

```console
$ bleet run --cores 8 --memory 16g --name "release build" --back dist -- make release
bleet: kept .env here, by the name a secret. --with <path> sends it
bleet: attic: 14 cores and 23 GB free, and the files are there from last time
...
bleet: 3 files came back
```

`bleet --help` lists every option.

## Not ready for real jobs

Two faults can lose data when the network breaks at the wrong moment: lines piped into a job with `--stdin`, and files on their way home with `--back`. Until this note is gone, use bleet for its page, and for jobs you can afford to run again.

## In numbers

| | |
|---|---|
| A small job on another machine 3 ms away, start to finish | 0.05 s |
| Checking 41,001 files when nothing changed, whole call, on one machine | 0.55 s |
| A job on a new cloud machine, when no other has room | 16 s |
| The agent and its helpers while idle | 0.1 to 0.3% of one core |
| Memory of the agent | 11 MB after its start, up to 31 MB after heavy use |

Measured on rented virtual machines. [Everything tested](STATUS.md#tested), and [what was tried to make it faster](docs/climb.md).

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
