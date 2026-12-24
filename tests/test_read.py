import tempfile
import time
import unittest
from pathlib import Path

from scuba_cite.read import claims, sources


def said(text):
    return [(c.text, c.cites) for c in claims(text)[0]]


class Read(unittest.TestCase):
    def test_citation_styles(self):
        for mark in "[2]", "[^2]", "[2](https://example.org/a_(b))", "[[2]](https://example.org)", r"\[2\]":
            self.assertEqual(said(f"The ship sank in fog {mark}."), [("The ship sank in fog.", [2])], mark)
        self.assertEqual(said("The ship sank [1, 3-5][7] and [9]."), [("The ship sank.", [1, 3, 4, 5, 7, 9])])
        self.assertEqual(said("The ship sank in fog (see [2])."), [("The ship sank in fog.", [2])])
        for marks in "[1]–[3]", "[1] - [3]", "[1], [2] & [3]", "[1]/[2]/[3]":
            self.assertEqual(said(f"The ship sank in fog {marks}."), [("The ship sank in fog.", [1, 2, 3])], marks)

    def test_a_citation_after_the_full_stop_belongs_to_the_sentence_before(self):
        for text in "One ship sank. Two came home. [1]", "One ship sank. Two came home.[1]\n\nMore.", "One ship sank. Two came home. [1] More.":
            self.assertEqual(said(text), [("Two came home.", [1])], text)

    def test_each_citation_covers_the_words_before_it(self):
        self.assertEqual(said("The first ship sank in fog [1], and the second one came home [2] late."),
                         [("The first ship sank in fog", [1]), ("and the second one came home late.", [2])])
        self.assertEqual(said("Vale [1] and Merrin [2] found the wreck."), [("Vale and Merrin found the wreck.", [1, 2])])
        self.assertEqual(said("According to the harbour [1], two ships sank."), [("According to the harbour, two ships sank.", [1])])

    def test_lines_and_blocks(self):
        text = "---\ntitle: x [1]\n---\n# Ships\n\nTwo ships\nsank **here** [1]. Dr. Vale saw\nit [2].\n\n- One item [3]\n- `a[1]` is code\n\n" \
               "| Ships | Year |\n|---|---|\n| Two [4] | 1874 |\n\n```\ncode [5]\n```\n<!-- hidden [6] -->\n"
        found = claims(text)[0]
        self.assertEqual([(c.line, c.text, c.cites) for c in found],
                         [(6, "Two ships sank here.", [1]), (7, "Dr. Vale saw it.", [2]), (10, "One item", [3]), (15, "Two 1874", [4])])

    def test_every_kind_of_list_item_is_its_own_claim(self):
        text = "* one ship *sank* [1]\n* **two** came home [2]\n  + three sailed [3]\n1. four stayed [4]\n> - five left [5]\n"
        self.assertEqual(said(text), [("one ship sank", [1]), ("two came home", [2]), ("three sailed", [3]), ("four stayed", [4]), ("five left", [5])])

    def test_the_list_of_sources_makes_no_claims(self):
        text = "Two ships sank [1].\n\n## Sources\n\n1. The harbour [1]\n\n### Books\n\n2. Ships [2]\n\n## Notes on the method\n\nWe read both [2].\n"
        self.assertEqual(said(text), [("Two ships sank.", [1]), ("We read both.", [2])])
        self.assertEqual(said("Two ships sank [1].\n\n[1]: https://example.org\n[2] The harbour, 1874\n"), [("Two ships sank.", [1])])
        text = "Two ships sank [1].\n\n## Literature\n\n[1] The harbour, 1874\n\n[2] www.example.org/ships\n\n*Written in May*\n"
        self.assertEqual((said(text), claims(text)[2]), ([("Two ships sank.", [1])], 2))

    def test_what_begins_with_a_citation_is_a_claim(self):
        text = "Two ships sank [1].\n\n[2] shows that the harbour burned. One ship came home [1].\n"
        self.assertEqual(said(text), [("Two ships sank.", [1]), ("shows that the harbour burned.", [2]), ("One ship came home.", [1])])
        text = "[2] The harbour burned.\n\n- [1] reports two ships\n\n| Source | Ships |\n|---|---|\n| [1] | 12 |\n"
        self.assertEqual(said(text), [("The harbour burned.", [2]), ("reports two ships", [1]), ("12", [1])])
        self.assertEqual(said("[1] Two ships sank.\n\n[2] One came home.\n"), [("Two ships sank.", [1]), ("One came home.", [2])])

    def test_a_short_form_does_not_end_a_sentence(self):
        for text in ("It burned on Jul. 14, 2023 in fog.", "It burned on Sept. 2 in fog.", "It left from pier No. 5 in fog.",
                     "In May Gov. Smith saw it burn.", "In 1874 J. Smith saw it burn."):
            self.assertEqual(said(f"One ship sank here. {text[:-1]} [1]."), [(text, [1])])
        for text in "It opened in Jan. The town was glad [1].", "The motor needs 12 V. The town was glad [1].":
            self.assertEqual(said(text), [("The town was glad.", [1])])

    def test_a_long_paragraph_is_read_in_linear_time(self):
        begin = time.perf_counter()
        self.assertEqual(len(said("The ship sank in fog. " * 20000 + "[1]")), 1)
        self.assertLess(time.perf_counter() - begin, 5)

    def test_sentences_without_a_citation_are_counted(self):
        self.assertEqual(claims("# Two ships sank\n\nTwo ships sank here. One came home [1]. Then it rained again.")[1], 2)

    def test_files_are_found_by_number(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in "1.txt", "02-tides.md", "3 ships.txt", "4.pdf", "notes.txt", "2024-report.txt", "5th.txt":
                (Path(folder) / name).touch()
            self.assertEqual({n: p.name for n, p in sources(Path(folder)).items()}, {1: "1.txt", 2: "02-tides.md", 3: "3 ships.txt"})
            (Path(folder) / "2.txt").touch()
            with self.assertRaisesRegex(ValueError, "two files for source 2"):
                sources(Path(folder))


if __name__ == "__main__":
    unittest.main()
