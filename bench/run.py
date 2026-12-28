"""Measure scuba-cite: how many wrong claims does it find, and how many right ones does it call wrong?

    python3 bench/run.py            measure on bench/test and print the result
    python3 bench/run.py --write    and write it to bench/RESULT.md
    python3 bench/run.py --check    fail when it is not the same as in bench/RESULT.md
    python3 bench/run.py --set tune --keep DIR    use the other set, and keep the reports with the wrong claims

Each set has right claims (close.md, free.md), made-up claims (made-up.md), wrong claims in the words of their source (twisted.md),
and names of the same kind (names.txt).
Wrong copies come from the right claims in close.md, with a fixed seed. Every copy goes through the real command.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import itertools
import json
import random
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from scuba_cite.cli import main as scuba_cite  # noqa: E402

SEED = 1
WORDS = "two three four five six seven eight nine ten eleven twelve".split()
NUMBER = re.compile(rf"(?<![\w.,])\d+(?:[.,]\d+)*|\b(?:{'|'.join(WORDS)})\b", re.I)
VERB = re.compile(r"\b(?:was|were|is|are|has|have|had|will|can|did|does)\b(?! not)")
TURN = [pair.split("/") for pair in """rose/fell increased/decreased grew/shrank first/last north/south oldest/youngest
older/younger highest/lowest longest/shortest largest/smallest started/ended opened/closed bought/sold up/down""".split()]
COMPARE = dict(pair.split("/") for pair in """more/fewer fewer/more less/more over/under under/over above/below below/above before/after
after/before since/until until/since most/least least/most""".split())
UNIT = dict(pair.split(":") for pair in """kilometres:miles miles:kilometres metres:feet feet:metres centimetres:inches kilograms:pounds
tonnes:pounds litres:gallons euros:dollars dollars:euros pounds:euros francs:dollars seconds:minutes minutes:hours hours:minutes days:weeks
weeks:days months:weeks years:months hectares:acres knots:km/h km:mi km/h:mph m:ft cm:in kg:lb g:mg mg:µg °C:°F ms:s GB:MB MB:GB kW:MW MW:kW
$:€ €:$ £:€""".split())
UNIT.update({"percent": "percentage points", "%": " percentage points"})
LEAVE = "about above all almost and around at below between every least most nearly of or over roughly some than the to under".split()
_units = "|".join(map(re.escape, sorted(UNIT, key=len, reverse=True)))
A_UNIT = re.compile(rf"(?<=\d)(?P<gap> ?(?:(?:million|billion|square|cubic) )?)(?P<unit>{_units})(?![\w/])|(?P<sign>[$€£])(?=\d)")
KINDS = "digit number swap unit name mixed source not added compare turn".split()


def run(report: Path, sources: Path) -> list[dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        scuba_cite([str(report), str(sources), "--json"])
    return json.loads(out.getvalue())["claims"]


def is_year(number: str) -> bool:
    return bool(re.fullmatch(r"1\d{3}|20\d\d", number))


def another_digit(old: str, rng: random.Random) -> str:
    """The same number with one other digit, or another number word."""
    if old.isalpha():
        new = rng.choice([w for w in WORDS if w != old.lower()])
        return new.capitalize() if old[0].isupper() else new
    at = rng.choice([i for i, c in enumerate(old) if c.isdigit()])
    digits = [d for d in "0123456789" if d != old[at] and (at or d != "0")]
    return old[:at] + rng.choice(digits) + old[at + 1:]


def wrong_copies(claims: list[dict], folder: Path) -> dict[str, list[tuple[str, int]]]:
    """Each wrong copy is a claim and the source that it cites."""
    rng = random.Random(SEED)
    texts = {int(re.match(r"\d+", p.name)[0]): p.read_text(encoding="utf-8") for p in (folder / "sources").iterdir()}
    groups = [line.split(": ") for line in (folder / "names.txt").read_text(encoding="utf-8").splitlines() if line[0] != "#"]
    out: dict[str, list[tuple[str, int]]] = {kind: [] for kind in KINDS}
    for claim in claims:
        text, n = claim["claim"], claim["cites"][0]
        numbers = list(NUMBER.finditer(text))
        for m in numbers:
            out["digit"].append((text[:m.start()] + another_digit(m[0], rng) + text[m.end():], n))
            others = sorted({x for x in NUMBER.findall(texts[n]) if x[0].isdigit() and x[0] != "0" and x not in text
                             and is_year(x) == is_year(m[0]) and ("," in x) == ("," in m[0])})
            if m[0][0].isdigit() and others:
                out["number"].append((text[:m.start()] + rng.choice(others) + text[m.end():], n))
            if things(text, m):
                out["added"].append((f"{text[:m.start()]}{'fewer' if len(out['added']) % 2 else 'more'} than {text[m.start():]}", n))
        for a, b in itertools.combinations(numbers, 2):
            joined = re.fullmatch(r",? (?:and|or) |, |[-–]", text[a.end():b.start()])           # '7 and 8' is the same as '8 and 7'
            if (is_year(a[0]), a[0].isalpha()) == (is_year(b[0]), b[0].isalpha()) and a[0].lower() != b[0].lower() and not joined:
                out["swap"].append((text[:a.start()] + b[0] + text[a.end():b.start()] + a[0] + text[b.end():], n))
        for m in A_UNIT.finditer(text):
            out["unit"].append((text[:m.start()] + (m["gap"] or "") + UNIT[m["unit"] or m["sign"]] + text[m.end():], n))
        for name, other in ((a, b) for source, names in groups if int(source) == n
                            for a in names.split(", ") for b in names.split(", ") if a != b):
            for a, b in (name, other), (name.split()[-1], other.split()[-1]):       # Ada Merrin, or only Merrin
                if re.search(rf"\b{a}\b", text) and not re.search(rf"\b{b}\b", text):
                    out["name"].append((re.sub(rf"\b{a}\b", b, text), n))
                    break
            mixed = f"{name.split()[0]} {other.split()[-1]}"
            if " " in name and mixed not in (name, other) and re.search(rf"\b{name}\b", text):
                out["mixed"].append((re.sub(rf"\b{name}\b", mixed, text), n))
        out["source"] += [(text, other) for other in sorted(texts) if other != n]
        if m := VERB.search(text):
            out["not"].append((text[:m.end()] + " not" + text[m.end():], n))
        for a, b in COMPARE.items():
            if re.search(rf"\b{a}\b", text) and not re.search(rf"\b{b}\b", text):
                out["compare"].append((re.sub(rf"\b{a}\b", b, text, count=1), n))
        for pair in TURN:
            for a, b in (pair, pair[::-1]):
                if re.search(rf"\b{a}\b", text) and not re.search(rf"\b{b}\b", text):
                    out["turn"].append((re.sub(rf"\b{a}\b", b, text, count=1), n))
    return out


def things(text: str, m: re.Match) -> bool:
    """Does this number count things, 'has 7 tunnels', and does nothing before it say 'about' or 'more than'?"""
    before = (text[:m.start()].split() or [""])[-1]
    return before.isalpha() and before.islower() and before not in LEAVE and bool(re.match(r" (?:[a-z]+s|people|percent)\b", text[m.end():]))


def measure(folder: Path, keep: Path) -> str:
    sources = folder / "sources"
    close, free, made_up, twisted = (run(folder / f"{name}.md", sources) for name in ("close", "free", "made-up", "twisted"))
    results = {}
    for kind, copies in wrong_copies(close, folder).items():
        report = keep / f"{kind}.md"
        report.write_text(f"# Wrong claims: {kind}\n\n" + "".join(f"- {text} [{n}]\n" for text, n in copies), encoding="utf-8")
        results[kind] = run(report, sources)
        assert [c["claim"] for c in results[kind]] == [text for text, _ in copies], kind
    results["made-up"], results["twisted"] = made_up, twisted

    def error(claim: dict) -> bool:
        return claim["verdict"] not in ("supported", "review words")

    lines = ["| Right claims | Claims | Called wrong |", "|---|---:|---:|"]
    for name, claims in ("Close to the words of the source", close), ("In other words", free):
        lines.append(f"| {name} | {len(claims)} | {sum(map(error, claims))} |")
    lines += ["", "| Wrong claims | Copies | Found | Verdicts |", "|---|---:|---:|---|"]
    for kind, name in (("digit", "A digit or number word changed"), ("number", "A number from elsewhere in the source"),
                       ("swap", "Two numbers of the claim exchanged"), ("unit", "Another unit, \"miles\" for \"kilometres\""),
                       ("name", "Another name from the source"), ("mixed", "The first name of one, the last name of another"),
                       ("source", "Another source cited"), ("made-up", "A claim that no source holds"), ("twisted", "A wrong claim in the words of its source"), ("not", "A \"not\" added"),
                       ("added", "\"More than\" or \"fewer than\" put before a number"),
                       ("compare", "A comparison turned around, \"after\" for \"before\""),
                       ("turn", "A word turned around, \"rose\" for \"fell\"")):
        verdicts = Counter(c["verdict"] for c in results[kind] if error(c))
        found = sum(verdicts.values())
        lines.append(f"| {name} | {len(results[kind])} | {found} | {', '.join(f'{n} {v}' for v, n in verdicts.most_common())} |")
    lines += ["", "Only errors count. Wording notes are neither errors nor support.", "",
              "## Right claims called wrong", ""]
    lines += [f"- {c['claim']} [{c['cites'][0]}] *{c['verdict']}*" for c in close + free if error(c)]
    lines += ["", "## Right claims with a wording note", ""]
    lines += [f"- {c['claim']} [{c['cites'][0]}]" for c in close + free if c["verdict"] == "review words"]
    lines += ["", "## Wrong claims that did not raise an error", ""]
    lines += [f"- {kind}: {c['claim']} [{c['cites'][0]}] *{c['verdict']}*" for kind, claims in results.items() for c in claims if not error(c)]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", choices=("test", "tune"), default="test")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--keep", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        keep = args.keep or Path(temp)
        keep.mkdir(parents=True, exist_ok=True)
        text = measure(HERE / args.set, keep)
    if args.set == "test" and (args.write or args.check):
        text = "# Result on bench/test\n\nWritten by `python3 bench/run.py --write`.\n\n" + text
        file = HERE / "RESULT.md"
        if args.check:
            same = file.read_text(encoding="utf-8") == text
            print("the same as in bench/RESULT.md" if same else "not the same as in bench/RESULT.md")
            return 0 if same else 1
        file.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
