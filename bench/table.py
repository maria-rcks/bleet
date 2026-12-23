#!/usr/bin/env python3
"""The comparison as a Markdown table, from result files of bench/compare.py. Later files win row by row.

  bench/table.py bench/results/*.json
"""
import json, statistics, sys

# ssh stands for its best way: rsync, or tar through the connection for a first time.
TOOLS = [("bleet", "bleet"), ("ssh", "ssh with rsync or tar"), ("mutagen", "Mutagen"), ("parallel", "GNU parallel"), ("hq", "HyperQueue"), ("nomad", "Nomad"), ("netdata", "Netdata"), ("beszel", "Beszel")]
ROWS = [
    ("small", 0, "A small job, start to finish", lambda v: f"{v * 1000:.0f} ms"),
    ("many", 0, "100 small jobs", lambda v: f"{v:.2f} s"),
    ("first1k", 0, "1,000 files for the first time", lambda v: f"{v:.2f} s"),
    ("same1k", 0, "1,000 files, nothing changed", lambda v: f"{v:.2f} s"),
    ("first40k", 0, "40,000 files for the first time", lambda v: f"{v:.1f} s"),
    ("same40k", 0, "40,000 files, nothing changed", lambda v: f"{v:.2f} s"),
    ("far", 0, "1,000 files at 5 Mbit/s and 150 ms", lambda v: f"{v:.1f} s"),
    ("line", 0, "A line typed into a job and answered", lambda v: f"{v * 1000:.1f} ms"),
    ("flood", 0, "200 MB of output", lambda v: f"{v:.1f} s"),
    ("dead", 0, "A dead machine is noticed", lambda v: f"{v:.0f} s"),
    ("idle", 0, "Agent while idle, of one core", lambda v: f"{v:.2f}%"),
    ("idle", 1, "Agent while idle, memory", lambda v: f"{v:.0f} MB"),
    ("size", 0, "Size on a worker", lambda v: f"{v:.1f} MB" if v < 100 else f"{v:,.0f} MB"),
    ("page", 1, "Page, all that is loaded", lambda v: f"{v:,.0f} KB"),
    ("page", 0, "Page, until both machines show", lambda v: f"{v:.2f} s"),
]


def main():
    rows = {}
    for path in sys.argv[1:]:
        for name, row in json.load(open(path))["rows"].items():
            if row["got"]:
                rows[name] = row
    print("| | " + " | ".join(t for _, t in TOOLS) + " |\n|---|" + "---|" * len(TOOLS))
    for name, part, title, show in ROWS:
        if name not in rows:
            continue
        mid = {}
        for tool, all_ in rows[name]["got"].items():
            mid[tool] = statistics.median(v[part] if isinstance(v, list) else v for v in all_)
        if "tar" in mid:
            mid["ssh"] = min(mid["ssh"], mid.pop("tar"))
        best = min(mid.values())
        cells = [("**" + show(mid[t]) + "**" if show(mid[t]) == show(best) else show(mid[t])) if t in mid else "" for t, _ in TOOLS]
        print(f"| {title} | " + " | ".join(cells) + " |")


main()
