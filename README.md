<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bleet" height="56">
</picture>

One command to run a job on another of your machines, and one page that shows them all. Written in [Blood](https://blood-lang.org).

Early work: do not rely on it. All jobs on a machine share one user, so send only jobs there that may trust each other.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/races-dark.svg">
  <img src="docs/races-light.svg" alt="Run a small job elsewhere: bleet 30 ms, ssh + rsync 104 ms, HyperQueue 130 ms, GNU parallel 587 ms, Nomad 1.1 s. Run 100 small jobs: ssh + rsync 607 ms, bleet 749 ms, HyperQueue 784 ms, GNU parallel 877 ms, Nomad 4.5 s. Send 40,000 files: ssh + tar 1.5 s, ssh + rsync 2.0 s, bleet 2.0 s, Mutagen 3.9 s. Send 1,000 files over a slow line: ssh + tar 1.9 s, bleet 2.2 s, ssh + rsync 3.3 s, Mutagen 3.9 s. Open the page: bleet 77 ms, Beszel 267 ms, Netdata 4.4 s. Memory of a machine that waits: ssh + rsync 1.9 MB, bleet 6.8 MB, HyperQueue 10 MB, Beszel 17 MB, Netdata 658 MB, Nomad 884 MB." width="760">
</picture>

Best in 4 of 15 tests, level in 1, behind in 10. ssh, tar and rsync set no limits, choose no machine, and lose the output when the network breaks. [All numbers](docs/numbers.md)

## Build

```sh
blood pkg fetch && blood build bleet.main -o ./bleet     # Blood 0.0.20, clang 16 or newer, lld
bleet run --cores 8 --memory 16g --back dist -- make release
```

[Setting up your machines](docs/guide.md#set-it-up)

[In detail](docs/guide.md) · [How it works](DESIGN.md) · [What works](STATUS.md)

## License

[MIT](LICENSE)
