<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bleet" height="56">
</picture>

One command to run a job on another of your machines, and one page that shows them all.

## How fast it is

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/races-dark.svg">
  <img src="docs/races-light.svg" alt="Run a small job elsewhere: bleet 30 ms, ssh + rsync 104 ms, HyperQueue 130 ms, GNU parallel 587 ms, Nomad 1.1 s. Run 100 small jobs: ssh + rsync 607 ms, bleet 749 ms, HyperQueue 784 ms, GNU parallel 877 ms, Nomad 4.5 s. Send 40,000 files: ssh + tar 1.5 s, ssh + rsync 2.0 s, bleet 2.0 s, Mutagen 3.9 s. Send 1,000 files over a slow line: ssh + tar 1.9 s, bleet 2.2 s, ssh + rsync 3.3 s, Mutagen 3.9 s. Open the page: bleet 77 ms, Beszel 267 ms, Netdata 4.4 s. Memory of a machine that waits: ssh + rsync 1.9 MB, bleet 6.8 MB, HyperQueue 10 MB, Beszel 17 MB, Netdata 658 MB, Nomad 884 MB.">
</picture>

Best in 4 of 15 tests, level in 1, behind in 10. ssh, tar and rsync set no limits, choose no machine, and lose the output when the network breaks. [All tests, and where bleet is behind](docs/numbers.md).

## Use it

Written in [Blood](https://blood-lang.org). Early work: do not rely on it. All jobs on a machine share one user, so send only jobs there that may trust each other. [DESIGN.md](DESIGN.md) says how it works, [STATUS.md](STATUS.md) what is done and tested.

```console
$ bleet run --cores 8 --memory 16g --name "release build" --back dist -- make release
bleet: kept .env here, by the name a secret. --with <path> sends it
bleet: attic: 14 cores and 23 GB free, and the files are there from last time
...
bleet: 3 files came back
```

`bleet --help` lists every option.

## Set it up

Build it with `blood pkg fetch` and then `blood build bleet.main -o ./bleet` (Blood 0.0.20, clang 16 or newer, lld).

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

   A virtual machine that runs [bos](https://github.com/maria-rcks/bos) is reached from outside only at the ports in `/etc/bloodos/open-ports`. Put the two of bleet there, or use the tailnet.

5. Run `bleet serve` as yourself. `docs/bleet.service` is a unit for it. Jobs need control groups, which the unit asks for.
6. Open `http://<address>:7118`. Devices in `trusted` go straight in. Everyone else needs the key that you put in `~/.config/bleet/page-key` (16 characters or more).

A changed `bleet.json` is taken over within seconds.

- **Replace a key:** run `bleet key --new` on that machine. In the list, make the old value `old_key` and the new one `key`. Once every machine has the list, remove `old_key`.
- **Withdraw a machine:** remove it from the list on the others, and from their `from`.

## Tests

`blood test` runs the tests that need no network. `test/many.sh "<machine> <machine>"`, from a machine of a running fleet, starts many quick jobs at once and checks that every line of every one arrives. [STATUS.md](STATUS.md) says what the other tests cover, and what none of them does.

## License

[MIT](LICENSE)
