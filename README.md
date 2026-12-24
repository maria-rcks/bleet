<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bleet" height="56">
</picture>

One command to run a job on another of your machines, and one page that shows them all. Written in [Blood](https://blood-lang.org).

Early work: do not rely on it. All jobs on a machine share one user, so send only jobs there that may trust each other.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/races-dark.svg">
  <img src="docs/races-light.svg" alt="Run a small job elsewhere: bleet 25 ms, ssh + rsync 83 ms, HyperQueue 95 ms, Nomad 1.1 s, GNU parallel 1.1 s. Run 100 small jobs: HyperQueue 351 ms, ssh + rsync 452 ms, bleet 492 ms, GNU parallel 1.1 s, Nomad 5.6 s. Send 40,000 files: bleet 1.1 s, ssh + rsync 3.3 s, ssh + tar 3.4 s, Mutagen 5.8 s. Send 1,000 files over a slow line: bleet 1.6 s, ssh + tar 1.9 s, ssh + rsync 3.3 s, Mutagen 3.8 s. Open the page: bleet 78 ms, Beszel 304 ms, Netdata 4.0 s. Memory of a machine that waits: ssh + rsync 2.0 MB, bleet 5.4 MB, HyperQueue 11 MB, Beszel 19 MB, Nomad 427 MB, Netdata 523 MB." width="760">
</picture>

Best in 6 of 15 tests, level in 2, behind in 7. ssh, tar and rsync set no limits, choose no machine, and lose the output when the network breaks. [All numbers](docs/numbers.md)

## Build

```sh
blood pkg fetch && blood build bleet.main --opt s -o ./bleet     # Blood 0.0.22, clang 16 or newer, lld
bleet run --cores 8 --memory 16g --back dist -- make release
```

[Setting up your machines](docs/guide.md#set-it-up)

[In detail](docs/guide.md) · [How it works](DESIGN.md) · [What works](STATUS.md)

## License

[MIT](LICENSE)
