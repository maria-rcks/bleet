# bleet

One command to run a job on whichever machine has room, and one page that shows them all.

Written in [Blood](https://blood-lang.org). Early work: do not rely on it. [DESIGN.md](DESIGN.md) says how it works, [STATUS.md](STATUS.md) what is done and tested.

```console
$ bleet run --cores 8 --memory 16g --back dist -- make release
bleet: kept .env here, by the name a secret. --with <path> sends it
bleet: attic: 14 cores and 23 GB free, and the files are there from last time
...
bleet: 3 files came back
```

`bleet --help` lists every option.

## Set it up

Build it with `blood build bleet.main -o ./bleet` (Blood 0.0.19, clang 16 or newer, lld).

1. On each machine, `bleet key` makes its key and prints the public half.
2. Write `~/.config/bleet/bleet.json` and put the same file on every machine. `src/config.blood` explains each setting.

   ```json
   {
     "machines": [
       { "name": "attic", "key": "<64 hex digits>", "address": "100.64.0.1:7117" },
       { "name": "rented", "key": "<64 hex digits>", "address": "100.64.0.2:7117", "cores": 4, "memory_gb": 8, "cost": 60 },
       { "name": "laptop", "key": "<64 hex digits>", "address": "100.64.0.3:7117", "take": "never", "sleeps": true }
     ],
     "trusted": ["100.64.0.3"],
     "trusted_hosts": ["attic:7118"]
   }
   ```

3. Run `bleet serve` as an ordinary user. `docs/bleet.service` is a unit for it. Jobs need control groups, which the unit asks for.
4. Open `http://<address>:7118`. Devices in `trusted` go straight in. Everyone else needs the key that you put in `~/.config/bleet/page-key` (16 characters or more).

## Tests

`blood test` runs the tests that need no network. `test/many.sh "<machine> <machine>"`, from a machine of a running fleet, starts many quick jobs at once and checks that every line of every one arrives.
