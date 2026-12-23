# The climb

Each row of the comparison in the README gets better by small changes, each measured alone: old and new in turn on the same two machines, `bench/compare.py`. This is what was tried. All numbers are from two rented virtual machines with 8 cores each, 3 ms apart.

Start, December 23, 2026, at 5dfd362: small job 90 ms, 100 small jobs 0.77 s, 40,000 files for the first time 4.3 s and unchanged 1.64 s, a line 5.0 ms, 200 MB of output 5.6 s.

| Row | What was changed | Before | After | |
|---|---|---|---|---|
| A line typed into a job | the kernel says when a job has printed something, instead of a look every 30 ms | 34.5 ms | 5.2 ms | kept |
| 40,000 files, first time | the caller reads and hashes files on all cores, with a buffer as large as the file | 4.9 s | 4.1 s | kept |
| A small job | the caller's connection sends small messages at once (`TCP_NODELAY`), and the helper of a finished job serves the next one, which saves a `sudo` | 92 ms | 49 ms | kept |
