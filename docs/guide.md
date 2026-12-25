# bleet in detail

One command to run a job on another of your machines, and one page that shows them all.

## How fast it is

Best in 9 of 15 tests, level in 3, behind in 3. ssh, tar and rsync set no limits, choose no machine, and lose the output when the network breaks. [All tests, and where bleet is behind](numbers.md).

## Use it

Written in [Blood](https://blood-lang.org). Early work: do not rely on it. All jobs on a machine share one user, so send only jobs there that may trust each other. [DESIGN.md](../DESIGN.md) says how it works, [STATUS.md](../STATUS.md) what is done and tested.

```console
$ bleet run --cores 8 --memory 16g --name "release build" --back dist -- make release
bleet: kept .env here, by the name a secret. --with <path> sends it
bleet: attic: 14 cores and 23 GB free, and the files are there from last time
...
bleet: 3 files came back
```

`bleet --help` lists every option. Paths passed to `--with` start in the directory where you run the command. Naming a subdirectory includes its ignored and private files. To include only one file, name it directly.

To send a checkout without starting Git, use `bleet run --no-git`. Blood walks from the checkout root and applies local ignore files, `.bleetignore` and the usual private-name checks. It skips `.git`. This mode has its own working copy. A tracked file matched by an ignore rule may be left out, and a file excluded only by a global Git rule may be included. Review those rules before using this option.

## Set it up

Build it with `blood pkg fetch` and then `blood build bleet.main --opt s -o ./bleet` (Blood 0.0.22, clang 16 or newer, lld). For a smaller binary, use `--opt z --lto full` in place of `--opt s`.

The same source gives the same file, byte for byte, with the same tools and in a fresh clone. On Ubuntu 24.04 with Blood 0.0.22, clang 18.1.3, LLD 18.1.3 and GCC 13.3.0 (for the files a program starts with), the source of commit f4567d5 gives 2,278,208 bytes with the sha256 `a7401cbea1ea30175b5112852c7a036a8beba79157d41589c3fb0c553a39b596`. Two things change the file. Without lld, Blood links with GNU ld, and the file is 2.5 MB. And in a folder where another version was built before, the compiler reuses that work and puts the functions in another order: delete `.blood` there before you compare.

A machine that takes jobs needs Linux with systemd, `sudo` and OpenSSL 3. One that sends them needs OpenSSL 3, and `git` for the default checkout listing. The page shows more where there are `sqlite3` and `curl`. For a Mac, run `docs/build-mac.sh DIR` on Linux: that program has OpenSSL inside and needs nothing installed.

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

`blood test` runs the tests that need no network. `test/many.sh "<machine> <machine>"`, from a machine of a running fleet, starts many quick jobs at once and checks that every line of every one arrives. [STATUS.md](../STATUS.md) says what the other tests cover, and what none of them does.
