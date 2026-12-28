"""The command: scuba-cite REPORT SOURCES [--json]"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import __version__
from .check import Checker
from .read import claims, sources

VERDICTS = ("supported", "other number", "other source", "not found", "no text")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scuba-cite", description="Find wrong numbers, names and sources in a report with citations.",
                                     epilog="Exit code: 0 all claims are supported, 1 at least one is not, 2 nothing could be checked.")
    parser.add_argument("report", type=Path, help="Markdown file with citations like [1]")
    parser.add_argument("sources", type=Path, help="folder with the text of source 1 in 1.txt or 01-name.md, and so on")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    try:
        said, bare, listed = claims(read_text(args.report))
        files = sources(args.sources)
        if not said:
            raise ValueError(f"no citation like [1] in {args.report}")
        if not files:
            raise ValueError(f"no file like 1.txt or 01-name.md in {args.sources}")
        checker = Checker({n: read_text(path) for n, path in files.items()})
    except (OSError, ValueError) as error:
        print(f"scuba-cite: {plain(str(error))}", file=sys.stderr)
        return 2
    results = [checker.check(claim, review=not args.json) for claim in said]
    for r in results:
        if "source" in r:
            r["file"] = files[r["source"]].as_posix()
    counts = Counter(r["verdict"] for r in results)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.json:
        text = json.dumps({"report": args.report.as_posix(), "counts": {v: counts[v] for v in VERDICTS}, "sentences_without_citation": bare,
                           "lines_in_source_list": listed, "claims": results}, indent=2, ensure_ascii=False)
        print(re.sub(r"[\x7f-\x9f]", lambda m: f"\\u{ord(m.group()):04x}", text))        # json escapes only the other control characters
    else:
        for r in results:
            print(as_text(r, args.report))
        print(f"\n{len(results)} claims: " + ", ".join(f"{counts[v]} {v}" for v in VERDICTS if counts[v]) + ".")
        if counts["not found"]:
            print("For 'not found', check numbers and changes first. A fair rewrite can use different words. Read the cited text.")
        if bare:
            print(f"{bare} sentences cite nothing and were not checked.")
        if listed:
            print(f"{listed} lines at the end were taken for the list of sources and not checked.")
    return 0 if counts["supported"] == len(results) else 1


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def plain(text: str) -> str:
    """Without control characters. A file name can hold them too."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", "?", text)


def as_text(r: dict, report: Path) -> str:
    def numbers(key: str) -> str:
        return ", ".join(map(str, r[key]))
    cites = "".join(f"[{n}]" for n in r["cites"])
    label = r.get("review", r["verdict"])
    lines = [f"{label:12}  {r['claim']} {cites}  ({plain(report.name)}:{r['line']})"]
    if "no_text" in r:
        lines.append(f"no file for source {numbers('no_text')}")
    if "together" in r:
        lines.append(f"only together: source {numbers('together')}")
    elif r["verdict"] == "other source" or r["verdict"] == "no text" and "source" in r:
        lines.append(f"source {r['source']} says it")
    if "not_found_in" in r:
        lines.append(f"not found in source {numbers('not_found_in')}")
    for claim, source in r.get("differs", []):
        lines.append(f"claim: {claim}, source: {source or 'not word for word'}")
    alone = [w for w in r.get("missing", []) if w not in {claim for claim, _ in r["differs"]}]
    if alone:
        lines.append("not in the passage: " + ", ".join(alone))
    if r.get("elsewhere"):
        lines.append("in another passage: " + ", ".join(f"{what} in line {line}" for what, line in r["elsewhere"]))
    if "passage" in r and r["verdict"] not in ("supported", "no text"):
        lines.append(f"{plain(r['file'])}:{r['source_line']}: {r['passage']}")
    return "\n              ".join(lines)
