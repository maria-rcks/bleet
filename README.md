<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bleet" height="56">
</picture>

One command to run a job on another of your machines, and one page that shows them all. Written in [Blood](https://blood-lang.org).

Early work: do not rely on it. All jobs on a machine share one user, so send only jobs there that may trust each other.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/races-dark.svg">
  <img src="docs/races-light.svg" alt="Run a small job elsewhere: bleet 14 ms, ssh + rsync 58 ms, HyperQueue 64 ms, GNU parallel 733 ms, Nomad 1.1 s. Run 100 small jobs: ssh + rsync 162 ms, bleet 171 ms, HyperQueue 193 ms, GNU parallel 400 ms, Nomad 4.3 s. Send 40,000 files: bleet 498 ms, ssh + tar 656 ms, ssh + rsync 1.2 s, Mutagen 3.0 s. Send 1,000 files over a slow line: bleet 1.6 s, ssh + tar 1.9 s, ssh + rsync 3.3 s, Mutagen 3.8 s. Open the page: bleet 50 ms, Beszel 177 ms, Netdata 3.0 s. Memory of a machine that waits: ssh + rsync 1.9 MB, bleet 5.4 MB, HyperQueue 11 MB, Beszel 18 MB, Nomad 312 MB, Netdata 512 MB." width="760">
</picture>

Best in 9 of 15 tests, level in 3, behind in 3. ssh, tar and rsync set no limits, choose no machine, and lose the output when the network breaks. [All numbers](docs/numbers.md)

## Build

```sh
blood pkg fetch && blood build bleet.main --opt s -o ./bleet     # Blood 0.0.22, clang 16 or newer, lld
bleet run --cores 8 --memory 16g --back dist -- make release
```

[Setting up your machines](docs/guide.md#set-it-up)

[In detail](docs/guide.md) · [How it works](DESIGN.md) · [What works](STATUS.md)

## License

[MIT](LICENSE)
