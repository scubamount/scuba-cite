import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args, code=("-m", "scuba_cite"), seed="random"):
    return subprocess.run([sys.executable, *code, *map(str, args)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONHASHSEED": seed})


class Command(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.report, self.sources = Path(temp.name) / "report.md", Path(temp.name) / "sources"
        self.sources.mkdir()
        (self.sources / "1.txt").write_text("Two ships sank in 1874.\n", encoding="utf-8")

    def test_exit_codes(self):
        for text, code in ("Two ships sank in 1874 [1].", 0), ("Two ships sank in 1875 [1].", 1), ("Two ships sank [2].", 1), ("No citation.", 2):
            self.report.write_text(text, encoding="utf-8")
            self.assertEqual(run(self.report, self.sources).returncode, code, text)
        self.assertEqual(run(self.report, self.report).returncode, 2)
        self.assertEqual(run("missing.md", self.sources).returncode, 2)

    def test_json(self):
        self.report.write_text("# Ships\n\nTwo ships sank in 1875 [1]. Nobody knows why.", encoding="utf-8")
        result = json.loads(run(self.report, self.sources, "--json").stdout)
        self.assertEqual((result["counts"]["other number"], result["sentences_without_citation"]), (1, 1))
        claim = result["claims"][0]
        self.assertEqual((claim["line"], claim["verdict"], claim["differs"], claim["file"]),
                         (3, "other number", [["1875", "1874"]], (self.sources / "1.txt").as_posix()))

    def test_gaps_in_quotes_cannot_reorder_or_reuse_words(self):
        for quote, code in (("Two ships ... 1874", 0), ("Three ships ... 1874", 1),
                            ("ships sank … Two", 1), ("ships sank … ships sank", 1)):
            with self.subTest(quote=quote):
                self.report.write_text(f'“{quote}” [1].', encoding="utf-8")
                result = run(self.report, self.sources, "--json")
                self.assertEqual(result.returncode, code)
                claim = json.loads(result.stdout)["claims"][0]
                self.assertIn(quote.split()[0], claim["claim"])
                self.assertEqual(claim["verdict"] == "supported", code == 0)

    def test_rewrites_need_review_not_a_correction(self):
        self.report.write_text("Two vessels went down in 1874 [1].\n\nTwo boats were lost in 1874 [1].", encoding="utf-8")
        result = run(self.report, self.sources)
        self.assertEqual(result.returncode, 0)
        self.assertIn("2 review words", result.stdout)
        self.assertNotIn("not found", result.stdout)
        data = run(self.report, self.sources, "--json")
        self.assertEqual(data.returncode, 0)
        self.assertEqual(json.loads(data.stdout)["counts"]["review words"], 2)
        for claim in json.loads(data.stdout)["claims"]:
            self.assertEqual(claim["passage"], "Two ships sank in 1874.")
            self.assertEqual(claim["verdict"], "review words")

    def test_review_labels_preserve_every_warning(self):
        self.report.write_text(
            "- Two ships sank in 1875 [1].\n"
            "- A fleet of two vessels disappeared in 1875 [1].\n"
            "- The ships did not sink in 1874 [1].\n"
            "- Two boats were lost in 1874 [1].\n"
            "- The library burned in March [1].\n",
            encoding="utf-8",
        )
        checked = run(self.report, self.sources)
        self.assertEqual(checked.returncode, 1)
        labels = [
            line[:12].strip()
            for line in checked.stdout.splitlines()
            if "(report.md:" in line
        ]
        self.assertEqual(
            labels,
            [
                "other number",
                "check number",
                "check change",
                "review words",
                "no passage",
            ],
        )
        data = json.loads(run(self.report, self.sources, "--json").stdout)
        self.assertEqual(
            [r["verdict"] for r in data["claims"]],
            ["other number", "not found", "not found", "review words", "not found"],
        )

    def test_the_same_answer_every_time(self):
        report, sources = ROOT / "bench/test/close.md", ROOT / "bench/test/sources"
        self.assertEqual(len({run(report, sources, "--json", seed=str(n)).stdout for n in range(3)}), 1)

    def test_control_characters_of_a_source_do_not_reach_the_terminal(self):
        (self.sources / "1.txt").write_text("Two \x1b[31mships sank in 1874.\n", encoding="utf-8")
        self.report.write_text("Two ships sank in 1875 [1].", encoding="utf-8")
        self.assertNotIn("\x1b", run(self.report, self.sources).stdout)

    @unittest.skipIf(os.name == "nt", "Windows allows no such file name")
    def test_control_characters_of_a_file_name_do_not_reach_the_terminal(self):
        (self.sources / "1.txt").rename(self.sources / "1-\x1b[31mred.txt")
        self.report.write_text("Two ships sank in 1875 [1].", encoding="utf-8")
        for args in (), ("--json",):
            done = run(self.report, self.sources, *args)
            self.assertIn("[31mred.txt", done.stdout)
            self.assertNotIn("\x1b", done.stdout)
        (self.sources / "1.txt").touch()
        self.assertNotIn("\x1b", run(self.report, self.sources).stderr)

    def test_what_was_not_checked_is_said(self):
        self.report.write_text("Two ships sank in 1874 [1, 2].\n\nIt rained here all day.\n\n[1] The harbour, 1874\n", encoding="utf-8")
        self.assertEqual(run(self.report, self.sources).stdout, """\
no text       Two ships sank in 1874. [1][2]  (report.md:1)
              no file for source 2
              source 1 says it

1 claims: 1 no text.
1 sentences cite nothing and were not checked.
1 lines at the end were taken for the list of sources and not checked.
""")
        self.assertEqual(json.loads(run(self.report, self.sources, "--json").stdout)["lines_in_source_list"], 1)

    def test_no_network_module_is_loaded(self):
        done = run(code=("-c", "import sys, scuba_cite.cli; print('socket' in sys.modules)"))
        self.assertEqual(done.stdout.strip(), "False", done.stderr)

    def test_the_result_of_the_benchmark_is_the_one_in_the_repository(self):
        done = run("--check", code=("bench/run.py",))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_the_readme_shows_the_real_output_and_the_real_result(self):
        readme, result = ((ROOT / name).read_text(encoding="utf-8") for name in ("README.md", "bench/RESULT.md"))
        self.assertEqual(re.search(r"```text\n(.*?)```", readme, re.S)[1], run("example/report.md", "example/sources").stdout)
        rows = re.findall(r"^\| .+ \| \d+ \| \d+ \|", readme, re.M)
        self.assertEqual((len(rows), [row for row in rows if row not in result]), (15, []))


if __name__ == "__main__":
    unittest.main()
