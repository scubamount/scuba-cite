"""Compare whole commands. Fail on a difference before timing the first pair."""

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMMANDS = ([sys.executable, "-m", "scuba_cite"], [ROOT / "scuba_cite/_blood"])
ENV = {
    **os.environ,
    "COLUMNS": "80",
    "PYTHONPATH": str(ROOT),
    "PYTHONDONTWRITEBYTECODE": "1",
    "NO_COLOR": "1",
}


REFERENCE = {**ENV, "SCUBA_CITE_PYTHON": "1"}
CANDIDATE = {k: v for k, v in ENV.items() if k != "SCUBA_CITE_PYTHON"}


def files(root):
    return {
        str(p.relative_to(root)): (
            os.readlink(p)
            if p.is_symlink()
            else p.read_bytes()
            if p.is_file()
            else None
        )
        for p in root.rglob("*")
    }


def pair(root, args, first=0):
    before = files(root)
    times = [0, 0]
    answers: dict[int, tuple[int, bytes, bytes]] = {}
    for index in (first, 1 - first):
        start = perf_counter_ns()
        p = subprocess.run(
            [*COMMANDS[index], *args],
            cwd=root,
            env=REFERENCE if index == 0 else CANDIDATE,
            capture_output=True,
            timeout=20,
        )
        times[index] = perf_counter_ns() - start
        answers[index] = (p.returncode, p.stdout, p.stderr)
        if files(root) != before:
            raise RuntimeError(f"{p.args}: changed the files")
        if (
            p.returncode not in (0, 1, 2)
            or b"Traceback (most recent call last)" in p.stderr
        ):
            raise RuntimeError(f"{p.args}: exit {p.returncode}, {p.stderr[:500]!r}")
    for key, old, new in zip(("status", "stdout", "stderr"), answers[0], answers[1]):
        if old != new:
            if isinstance(old, bytes) and isinstance(new, bytes):
                at = next(
                    (i for i, (a, b) in enumerate(zip(old, new)) if a != b),
                    min(len(old), len(new)),
                )
                old, new = (
                    old[max(at - 40, 0) : at + 80],
                    new[max(at - 40, 0) : at + 80],
                )
            raise RuntimeError(f"{args}: {key} differs. Python {old!r}, Blood {new!r}")
    return times, answers[0]


def compare(root):
    sys.path.insert(0, str(ROOT))
    from bench.run import wrong_copies
    from tests.test_check import FARM, PORT, SHIP

    checked = 0

    def check(*args):
        nonlocal checked
        _, answer = pair(root, args)
        checked += 1
        return answer

    for args in (
        [],
        ["--version"],
        ["--h"],
        ["--json=x"],
        ["-hx"],
        ["--", "-1", "none"],
        ["missing"],
        ["--bad", "a", "b"],
        ["x\n\x1b", "y"],
        [".", "."],
        ["--ver=1"],
        ["--=x"],
        ["--", "a", "b", "--json"],
    ):
        check(*args)
    for directory in ("example", "bench/test", "bench/tune"):
        src = Path(directory, "sources")
        shutil.copytree(ROOT / directory, root / directory)
        for report in sorted((root / directory).glob("*.md")):
            args = (report.relative_to(root), src)
            check(*args)
            _, data, _ = check(*args, "--json")
            if report.name == "close.md" and directory == "bench/test":
                for kind, copies in wrong_copies(
                    json.loads(data)["claims"], report.parent
                ).items():
                    name = f"{kind}.md"
                    (root / name).write_text(
                        "".join(f"- {text} [{n}]\n" for text, n in copies),
                        encoding="utf-8",
                    )
                    check(name, src, "--json")
                    if kind in ("digit", "number", "swap", "unit"):
                        check(name, src)
    check("example/report.md", "example/report.md")
    check("example/report.md", "missing")
    check("./example//report.md", "example/./sources/", "--js")
    folder = root / "sources"
    folder.mkdir()
    report = root / "notes.md"
    report.write_text("No references here.\n", encoding="utf-8")
    check(report.name, folder.name)
    report.write_bytes(
        b"\xef\xbb\xbfTwo ships sank in 1875 [1].\r\n\r\nYour ship sank [1,2,4].\r"
    )
    check(report.name, folder.name)
    one = folder / "001-\x1b[31m.txt"
    one.write_bytes(
        b"Two ships sank in 1874.\r\nInvalid: \xff\xc0\x80\x00\x1b\x7f\xc2\x81.\n"
    )
    (folder / "1.md").mkdir()
    (folder / "2.MD").symlink_to(one.name)
    (folder / "3.txt").symlink_to("missing")
    (folder / "4.txt").write_text("Your ship sank.\n", encoding="utf-8")
    check(report.name, folder.name)
    check(report.name, folder.name, "--json")
    duplicate = folder / "01-b.md"
    duplicate.touch()
    check(report.name, folder.name)
    duplicate.unlink()
    (folder / "2.MD").unlink()
    report.write_text("A claim [3-2].\n", encoding="utf-8")
    check(report.name, folder.name)
    check(report.name, folder.name, "--json")
    for f, body in ((one, SHIP), (folder / "2.txt", PORT), (folder / "4.txt", FARM)):
        f.write_text(body, encoding="utf-8")
    long = " ".join("term" + chr(97 + i // 26) + chr(97 + i % 26) for i in range(150))
    (folder / "5.txt").write_text(long + ".\n", encoding="utf-8")
    report.write_text(
        f"""# Voyage

- Cargo was 10.4 million tonnes in 2025 [2].
- Containers rose from 241,500 to 218,000 [2].
- The farm has 52 panels on 84,000 hectares [4].
- The hull did break [1].
- The farm lost 3 panels in 2023 and 5 in 2024 [4].
- The guide sings before the tour [4].
- "We need a wider channel" [2].
- No ship sank in 1874 [1,2,4].
- The south gate has 14 lamps, the north gate 9 [٤].
- The wreck lies at a depth of 41 feet [1, 8].
- About 4,000 ships came, up from 3,870 [1-2].
- The BW-40 pump moves 12 litres [4].
- {long} [5].

This is not a claim.

[1] The fleet, 2020
""",
        encoding="utf-8",
    )
    check(report.name, folder.name)
    check(report.name, folder.name, "--json")
    pages = sorted((root / "bench/test/sources").iterdir())
    larger = root / "long"
    larger.mkdir()
    for p in pages:
        (larger / p.name).write_bytes(
            b"\n".join([p.read_bytes(), *(q.read_bytes() for q in pages if q != p)])
        )
    check("bench/test/close.md", "long", "--json")
    print(
        f"{checked} commands agree on exit code, stdout and stderr. No changes to files."
    )


def measure(root, destination):
    def output(*args):
        return subprocess.check_output(args, text=True, timeout=5).strip()

    load = output("uptime")
    runs = []
    record = dict(
        program="scuba-cite",
        machine=f"{platform.system()} {platform.release()} {platform.machine()}",
        versions=dict(
            python=platform.python_version(),
            blood=output(os.getenv("BLOOD", "blood"), "-V"),
        ),
        load=load,
        runs=runs,
    )
    if sys.platform == "darwin":
        record["machine"] = (
            output("sysctl", "-n", "machdep.cpu.brand_string")
            + " macOS "
            + platform.mac_ver()[0]
        )
    print(load)
    for work, args in [
        ("example", ["example/report.md", "example/sources"]),
        ("close", ["bench/test/close.md", "bench/test/sources", "--json"]),
        ("long sources", ["bench/test/close.md", "long", "--json"]),
        ("wrong source", ["source.md", "bench/test/sources", "--json"]),
    ]:
        _, expected = pair(root, args)
        rows = []
        for n in range(1, 8):
            times, result = pair(root, args, n % 2)
            if result != expected:
                raise RuntimeError(f"{work}: output differs from warm-up")
            rows.append(times)
            runs.append(
                dict(
                    work=work,
                    pair=n,
                    first=("python", "blood")[n % 2],
                    old_ns=times[0],
                    new_ns=times[1],
                )
            )
        old, new = map(median, zip(*rows))
        print(f"{work}: {old / 1e6:.2f} to {new / 1e6:.2f} ms, {old / new:.2f}x")
    destination.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time", type=Path, metavar="RESULTS.json")
    parser.add_argument(
        "--installed",
        type=Path,
        help="compare the installed command instead of the standalone executable",
    )
    args = parser.parse_args()
    if args.installed:
        COMMANDS[1][0] = args.installed.absolute()
        CANDIDATE.pop("PYTHONPATH")
    with TemporaryDirectory() as tmp:
        compare(Path(tmp))
        if args.time:
            measure(Path(tmp), args.time)
