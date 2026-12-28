<a href="https://scubalabs.pages.dev/"><img src="docs/header.png" width="1280" alt="Scuba Cite: Does the source agree? Two orange glass quotation marks."></a>
# Scuba Cite

The [reef report](example/report.md) says the divers counted **181** fish species. [The survey](example/sources/1-reef-survey.txt#L7) says **118**. [Run Scuba Cite](#try-it) to see the two numbers beside the cited passage.

Scuba Cite flags possible errors in numbers, names and citations. Give it a Markdown report with citations like `[1]` and a folder of source texts. It compares each cited claim with the passages it finds. A `supported` label means Cite found a matching passage. Read it to check the meaning and scope.

| Answer | Meaning |
|---|---|
| `supported` | A passage of a cited source has the words, numbers and names of the claim |
| `other number` | The passage gives another number |
| `other source` | Another source in the folder says it, the cited one does not |
| `check number` | A number or its unit did not match. Check it before changing it. |
| `check change` | The passage differs on a name, quote or other detail shown below the claim. |
| `review words` | A quiet note: the words differ, but Cite found no specific conflict. This is not confirmation. |
| `no passage` | Cite could not find a passage to compare. Read the source yourself. |
| `no text` | The folder has no file for a cited source |

The summary and `--json` count `check number`, `check change` and `no passage` as `not found`. Each gives exit code 1. `other number` shows a specific replacement. `check number` does not establish what the right number should be. `review words` has its own count and does not fail the check.

It uses rules and no AI model, works without a network, and gives the same answer every time. It needs Python 3.9 or newer and nothing else.

## Try it

```sh
git clone https://github.com/scubamount/scuba-cite
cd scuba-cite
python3 -m scuba_cite example/report.md example/sources
```

The [example report](example/report.md) has a close match, a fair rewrite and three errors. Exit code 1 is expected:

```text
supported     Live coral fell from 41 percent in 2021 to 34 percent in 2025. [1]  (report.md:3)
              not in the passage: fell
other number  The divers counted 181 species of fish. [1]  (report.md:3)
              claim: 181, source: 118
              example/sources/1-reef-survey.txt:7: The divers counted 118 species of fish.
other source  The 12 new buoys cost 86,000 euros. [1]  (report.md:4)
              source 2 says it
              example/sources/2-harbour-news.txt:3: Boats can tie up to 12 new buoys instead. The buoys cost 86,000 euros.
review words  The team spotted 118 different kinds of fish. [1]  (report.md:4)  example/sources/1-reef-survey.txt:7
check change  The survey did not cover Tern Bank in June 2025. [1]  (report.md:5)
              claim: not cover, source: covered
              example/sources/1-reef-survey.txt:3: Six divers surveyed Tern Bank between 2 and 9 June 2025. Mara Quist led the team. Live coral covered 34 percent of the bank.

5 claims: 1 supported, 1 other number, 1 other source, 1 not found, 1 review words.
```

## Use it on your report

Install the command with [uv](https://docs.astral.sh/uv/) or pipx:

```sh
uv tool install git+https://github.com/scubamount/scuba-cite
"$(uv tool dir --bin)/scuba-cite" report.md sources
```

If the tool directory is on `PATH`, use `scuba-cite report.md sources`. On a POSIX system with [Blood](blood/README.md) on `PATH`, a source install builds the faster checker. The command uses it automatically. If it is missing or cannot start, the command uses Python. Set `SCUBA_CITE_PYTHON=1` to choose Python.

**The report** is ordinary Markdown. `[1]`, `[1, 2]`, `[1-3]`, `[^1]` and `[1](link)` are citations. A claim is a sentence, list item or table row that has one. With two citations in a sentence, each covers the words before it. With `[1, 2]` it is enough that one source holds the claim, or both together, and the output names a source that does not. The list of sources is skipped, under a heading like "Sources" or "References" or at the end. Sentences without a citation are counted and not checked.

**The sources** are `.txt` or `.md` files whose names start with the number: `1.txt`, `02-harbour-news.md`. Keep the title of the page as the first line, because a passage may leave out what the page is about.

**For a program**, `--json` prints each checked claim with its line, answer, passage and what differs. The exit code is 0 for `supported` and `review words` alone, 1 if any claim has an error, and 2 when nothing could be checked. An agent finds the short form of this page in [llms.txt](llms.txt).

**Before you change a claim**, read the cited text. A wording note points to the passage. Keep the rewrite if the meaning and scope match. If the facts come from different passages, cite each one separately: "Of the 212 people on board [3], 61 died [3]".

## How it works

Cite looks for a passage that shares words with the claim. It checks numbers, units, dates, names and quotes separately from the wording. It also looks for changes in negation, the direction of a comparison and cause and effect. For example, "rain caused delays" says more than "rain was associated with delays".

A claim is supported when a passage of at most three sentences in a row

- holds every number and every name of the claim, and no other one stands in their place,
- holds at least 60 percent of the claim, where rare words count more,
- does not say the opposite: "fell" for "rose", "before" for "after", "against" for "for", or a "not" on one side only.

A number goes with the unit, the word and the year beside it, and in a table with its row and column. When the source says "84,000 panels on 52 hectares", then "52 panels", "52 acres" and "more than 52 hectares" are other numbers. A name belongs to one person: Alice Fenwick and Bruno Salt make no Alice Salt. When the source says "in the vitamin group 38% fell, in the placebo group 37%", then the 38% belong to the vitamin group.

`1.2 million` is `1,200,000`, `3,5` is `3.5`, `€5` is `5 euros`, `2025-09-16` is `16 September 2025`, `US` is `United States`, and `ships` is `ship`. A number may only be rounded when the claim says so, as in "about 11,000" or "1.3 million". A quote of three words or more has to stand in the source word for word.

## How well it works

[`bench/test`](bench/test) has 12 short texts, 96 right claims, 24 that no source holds and 36 that are wrong in the words of their source, all written for this test. A script makes wrong copies of the right claims with a fixed seed and runs the command on them. The rules were set on other texts, such as those in [`bench/tune`](bench/tune).

| Wrong claims | Copies | Found |
|---|---:|---:|
| A digit or number word changed | 136 | 136 |
| A number from elsewhere in the source | 123 | 118 |
| Two numbers of the claim exchanged | 46 | 35 |
| Another unit, "miles" for "kilometres" | 40 | 40 |
| Another name from the source | 44 | 43 |
| The first name of one, the last name of another | 37 | 37 |
| Another source cited | 792 | 792 |
| A claim that no source holds | 24 | 17 |
| A wrong claim in the words of its source | 36 | 19 |
| A "not" added | 26 | 25 |
| "More than" or "fewer than" put before a number | 31 | 31 |
| A comparison turned around, "after" for "before" | 15 | 9 |
| A word turned around, "rose" for "fell" | 21 | 14 |

| Right claims | Claims | Called wrong |
|---|---:|---:|
| Close to the words of the source | 72 | 7 |
| In other words | 24 | 4 |

The test changed 128 digits and 8 number words, such as “nine” to “four”. All 136 raised an error. Of the 24 fair rewrites, 4 raised an error, 19 got a wording note and 1 matched. Previously, 23 raised an error. Only errors count as findings in these tables. The tradeoff: 6 of the 24 invented claims now get a wording note and 1 gets `supported`.

**`supported` is no proof.** About half of the claims that are wrong in the words of their source pass. "Islanders travel for free" is `supported` by a source that says it of children. Read the passage before you rely on a claim.

[`bench/RESULT.md`](bench/RESULT.md) lists every miss. Measure it again with `python3 bench/run.py`. Real pages are longer and less tidy than these texts, so expect more errors there.

## Limits

- It compares words, numbers and names. It does not understand meaning. A single shared word can lead to a wording note even when the passage is unrelated. A fair rewrite with no words in common can raise `no passage`. Check `missing` in the JSON for the words that a passage lacks, except small ones such as "may" or "with".
- A number or a name in the wrong place can pass when the source says the rest in another way, or when a table has it in another column.
- It does not see what a claim leaves out, such as "almost" or "up to".
- It does not calculate, and it does not know that "last year" is 2024.
- The rules cover English and some French expressions, including dates, units, small counts and common comparisons. They can miss implied negatives, names at the start of a sentence or a reversal across clauses. A German 12.600 is not 12,600 for them.
- Save web pages and PDF files as text first.
- `supported` means Cite found a matching passage. Read it to check the meaning and scope. The source can still be wrong.

## What changed in 0.1.1

- Cite checks both sides of `...` in a quote. Each part must appear in order in the source.
- Wording alone gets a one-line `review words` note and a separate JSON verdict. It no longer causes exit 1. If you need a matching passage for every claim, check for `supported` in JSON instead of relying on exit 0.
- Changed facts still give exit 1. The text report separates `check number`, `check change` and `no passage`. Cite now checks for reused numbers, reversed comparisons and claims that turn an association into a cause.
- The installer builds a faster command when Blood is available. Otherwise you get the Python command.

## Licence

[Apache-2.0](LICENSE). It has no dependencies. All texts in this repository were written for it, and the people and places in them are made up.

Part of [Scuba Labs](https://scubalabs.pages.dev/).

The code is open under the Apache License 2.0. The Scuba Labs name, signs, pictures, films and design are not part of that license.
