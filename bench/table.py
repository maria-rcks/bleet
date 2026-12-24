#!/usr/bin/env python3
"""Turns a result file of bench/compare.py into the README's picture and count, and docs/numbers.md.

  bench/table.py bench/results/<file>.json           shows the README's part
  bench/table.py bench/results/<file>.json --write   also writes the pictures and both pages

Several files can be named; for each row the last one counts.
"""
import json, pathlib, re, statistics, sys

from races import races, words

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = [("bleet", "bleet"), ("ssh", "ssh with rsync"), ("tar", "ssh with tar"), ("mutagen", "Mutagen"), ("parallel", "GNU parallel"), ("hq", "HyperQueue"), ("nomad", "Nomad"), ("netdata", "Netdata"), ("beszel", "Beszel")]
VERSIONS = {"ssh": "OpenSSH 9.6p1 with rsync 3.2.8 and a kept connection", "tar": "GNU tar 1.35 through the same connection, with zstd 1.5.5 on the slow one", "mutagen": "0.18.1", "parallel": "20231122", "hq": "0.27.0, with rsync and ssh for the folder and the output",
            "nomad": "2.1.1, asked through its API, with the file as the job's payload", "netdata": "2.13.1", "beszel": "0.21.2"}
s = lambda v: f"{v * 1000:.0f} ms" if v < .9995 else f"{v:.2f} s" if v < 9.995 else f"{v:.0f} s"
mb = lambda v: f"{v:.1f} MB" if v < 99.5 else f"{v:,.0f} MB"
# test, part of its values, title, how to show it
ROWS = [
    ("small", 0, "A small job, start to finish", s),
    ("many", 0, "100 small jobs", s),
    ("first1k", 0, "Send 1,000 files for the first time", s),
    ("same1k", 0, "Send 1,000 files again, nothing changed", s),
    ("first40k", 0, "Send 40,000 files for the first time", s),
    ("same40k", 0, "Send 40,000 files again, nothing changed", s),
    ("far", 0, "Send 1,000 files over 5 Mbit/s and 150 ms", s),
    ("line", 0, "Type a line into a job and read its answer", lambda v: f"{v * 1000:.1f} ms"),
    ("flood", 0, "200 MB of output", s),
    ("idle", 1, "Memory on a worker at rest", mb),
    ("idle", 0, "Processor on a worker at rest", lambda v: f"{v:.2f}%"),
    ("size", 0, "Size on a worker's disk", mb),
    ("page", 1, "The page, all that is loaded", lambda v: f"{v:,.0f} KB"),
    ("page", 0, "The page, until both machines show", s),
    ("dead", 0, "Until a dead machine is noticed", s),
]
LEVEL = 1.1
# What the picture shows: a test, its title there, its unit, and what a value is multiplied by for that.
PICTURE = [
    (("small", 0), "Run a small job elsewhere", "ms", 1000), (("many", 0), "Run 100 small jobs", "ms", 1000),
    (("first40k", 0), "Send 40,000 files", "ms", 1000), (("far", 0), "Send 1,000 files over a slow line", "ms", 1000),
    (("page", 0), "Open the page", "ms", 1000), (("idle", 1), "Memory of a machine that waits", "MB", 1),
]
SHORT = {"ssh": "ssh + rsync", "tar": "ssh + tar", "parallel": "GNU parallel"}


def main():
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    rows, last, when = {}, None, []
    for f in files:
        d = json.load(open(f))
        got = {k: v for k, v in d["rows"].items() if v["got"]}
        rows.update(got)
        # A later file with a few rows says which.
        when.append(f"at commit {d['bleet'].rstrip('+')}" + (" with a change that came right after it" if d["bleet"].endswith("+") else "") if last is None else f"{', '.join(t[0].lower() + t[1:] for n, p, t, _ in ROWS if n in got)} at {d['bleet'].rstrip('+')}" + (" and the change after it" if d["bleet"].endswith("+") else ""))
        last = last or d
    won, level, lost, short, long_, behind, medians = 0, 0, 0, [], [], [], {}
    for name, part, title, show in ROWS:
        if name not in rows:
            continue
        pick = lambda all_: [v[part] if isinstance(v, list) else v for v in all_]
        got = {t: pick(v) for t, v in rows[name]["got"].items() if v}
        mid = {t: statistics.median(v) for t, v in got.items()}
        ours = mid["bleet"]
        medians[name, part] = mid
        rival = min((t for t in mid if t != "bleet"), key=mid.get)
        times = max(ours, 1e-9) / max(mid[rival], 1e-9)
        better = {"size": "smaller", "idle": "less", "page": "less" if part else "faster"}.get(name, "faster")
        worse = {"size": "larger", "idle": "more", "page": "more" if part else "slower"}.get(name, "slower")
        if name == "idle" and part == 0 and max(ours, mid[rival]) < 1:
            # A ratio against next to nothing says nothing.
            points = ours - mid[rival]
            verdict = f"{abs(points):.2f} points {'more' if points > 0 else 'less'}"
            won, lost = won + (points < 0), lost + (points > 0)
            if points > 0:
                behind.append(title[0].lower() + title[1:])
        elif times < 1 / LEVEL:
            verdict, won = f"{1 / times:.1f}x {better}", won + 1
        elif times <= LEVEL:
            verdict, level = "level", level + 1
        else:
            verdict, lost = f"{times:.1f}x {worse}", lost + 1
            behind.append(title[0].lower() + title[1:])
        cell = lambda t: ("**" + show(mid[t]) + "**" if t == min(mid, key=mid.get) else show(mid[t])) if t in mid else ""
        short.append(f"| {title} | " + " | ".join(cell(t) for t, _ in TOOLS) + f" | {verdict} |")
        for t, label in TOOLS:
            if t in got:
                long_.append(f"| {title} | {label} | {show(mid[t])} | {show(min(got[t]))} | {show(max(got[t]))} | {len(got[t])} |")
    tests = [(title, unit, {SHORT.get(t, dict(TOOLS)[t]): v * by for t, v in medians[key].items()}) for key, title, unit, by in PICTURE if key in medians]
    table = "| | " + " | ".join(n for _, n in TOOLS) + " | against the best other |\n|---|" + "---|" * (len(TOOLS) + 1) + "\n" + "\n".join(short)
    part = f"""## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/races-dark.svg">
  <img src="docs/races-light.svg" alt="{words(tests)}" width="760">
</picture>

Best in {won} of {won + level + lost} tests, level in {level}, behind in {lost}. ssh, tar and rsync set no limits, choose no machine, and lose the output when the network breaks. [All numbers](docs/numbers.md)

"""
    print(part, "behind in:", "; ".join(behind))
    wrong = {f"{r}: {t}": len(w) for r, v in rows.items() for t, w in v["wrong"].items()}
    if "--write" in sys.argv:
        p = ROOT / "README.md"
        text = p.read_text()
        p.write_text(re.sub(r"## How much faster\n.*?(?=## Build\n)", lambda m: part, text, count=1, flags=re.S))
        for mode, svg in races("bleet", tests).items():
            (ROOT / f"docs/races-{mode}.svg").write_text(svg)
        (ROOT / "docs/numbers.md").write_text(f"""# Numbers

Measured {last['at'][:10]} {'; '.join(when)}, between two rented virtual machines with {last['machine']} (AMD EPYC), 32 GB of memory and Ubuntu 24.04, 1 ms apart on a WireGuard network of their own. Every tool uses the same network.

`bench/setup.sh` makes two throwaway machines ready, and `python3 bench/compare.py` repeats all of it. `bench/table.py` writes this page and the README's picture.

Until December 23 the machines had 8 cores, so older numbers don't compare. bleet runs with its default, which leaves two of a machine's cores to its owner: 14 jobs of one core at once here. HyperQueue's worker takes all 16. ssh and GNU parallel are told to run eight at once.

Rented machines share their processors with others. The measuring began once one process could wake another within 0.06 ms three times in a row, and then all of it ran twice. This is the second time, as was decided before. By then other customers used more of the same hosts, and bleet lost more time by that than ssh and tar. Why is not known yet. The [log of the climb](climb.md) has both.

The tools take turns, so a slow minute hits all of them. Before each first sending, what the same tool sent the last time is deleted. Until December 24 the script missed bleet's folder, so only bleet wrote to unused disk space, which is two to three times slower for any tool. The repair helped bleet. Each answer is checked, and a wrong one counts as a failure and not as a time. {'No tool gave a wrong answer.' if not wrong else 'Failures: ' + ', '.join(f'{k} ({n})' for k, n in wrong.items()) + '.'} "Level" means less than 10% apart, which is about what the same tool differs by from one run to the next.

{table}

Behind in: {"; ".join(behind) or "none"}. The [log of the climb](climb.md) says what limits each and what comes next.

## Spread

| | | median | best | worst | tries |
|---|---|---|---|---|---|
""" + "\n".join(long_) + """

## What the tools were asked to do

- **ssh with rsync, ssh with tar**: """ + VERSIONS["ssh"] + "; " + VERSIONS["tar"] + """. They set no limits, don't choose a machine, and lose the output when the network breaks.
""" + "\n".join(f"- **{label}** {VERSIONS[t]}." for t, label in TOOLS if t in ("mutagen", "parallel", "hq", "nomad", "netdata", "beszel")) + """
- Nomad has no folder to send, so it is missing in those rows. HyperQueue has none either and is only in the rows for jobs. Mutagen only syncs.
- At rest means a worker with nothing to do, watched for a minute, ten minutes after a fresh start of every tool, with all of its processes. For ssh that is `sshd`. `sshd` and HyperQueue's worker only wait there. bleet says every five seconds that it is there and measures its machine every twenty while nobody looks and no job runs, else every two. Beszel measures every minute, and Netdata every second.
- Size is what has to be on a worker: for ssh `sshd`, `ssh` and `rsync`, for Netdata its whole folder.
- A dead machine: its network goes away without a word. The time is until the other machine's own page or API calls it down. ssh and the others that only run commands never tell.

## Left out

- **Slurm, HTCondor, Kubernetes, Ray, Dask**: clusters that need a shared disk, images or programs written for them.
- **distcc, icecream, sccache, Bazel's remote execution**: they run compilers, not any command.
- **Ansible, pdsh, rush, Fabric**: they start the same `ssh`, so they can't be faster than it.
- **Unison, Syncthing, lsyncd**: two-way or without an answer to when a folder has arrived.
- **btop, htop, Glances**: one machine at a time, or no page.
""")


main()
