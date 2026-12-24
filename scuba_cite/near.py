"""What stands near what in a sentence: the unit, the noun, the year and the small words that go with a number or a name."""
from __future__ import annotations

import re
from functools import lru_cache
from itertools import accumulate, takewhile
from typing import NamedTuple

from .words import COMPARE, LIMITS, ROUND, UNITS, Token, stem

SPAN = 3        # so many words on each side tell what a number or a name is about
REACH = 20      # a label is not farther away
PAUSE = re.compile(r"[,.;:()!?|\u2013\u2014]")
YEAR = re.compile(r"1\d{3}|20\d\d")
CLAUSE = frozenset("against although and because but from or than to whereas while".split())      # a year does not reach over these
THEM = frozenset("her his its our the their them these those us you".split())
PER = frozenset("a an each every per".split())
TIME = frozenset(map(stem, "second minute hour day night week weekend month season spring summer autumn winter year decade century".split()))
PASSED = frozenset(map(stem, "passed exceeded surpassed topped".split()))
AND_MORE = frozenset("above below fewer less more older over under up younger".split())


class Sentence:
    """One sentence, list item, table row or heading of a source, or a claim."""

    def __init__(self, line: int, part: int, text: str, toks: list[Token], kind: str, above: list[Sentence]):
        self.line, self.text, self.tokens = line, text, toks
        self.part = part                    # sentences under different headings never form one passage
        self.kind = kind                    # of its block, or "claim"
        self.above = above                  # the title, the heading, and what introduces the list or table that it is in
        self.names: list[list[int]] = []
        words = [t for t in toks if t.kind == "word"]
        self.keys = {t.key for t in toks if t.kind != "stop"}
        self.spelled = {t.name for t in words}
        self.initials = "".join(t.raw[0].lower() for t in words)
        self.cells = list(accumulate(t.gap.count("|") for t in toks)) if kind == "row" else []         # the column of each word
        self.numbers = {i: sort_of(toks, i) for i, t in enumerate(toks) if t.kind == "number"}
        self.denies = any(t.denies for t in toks)
        self.compares = {i: side for i in range(len(toks)) if (side := compares(toks, i))}


# Numbers.

def is_month(t: Token) -> bool:
    return t.kind == "number" and t.key.isalpha()


def sort_of(toks: list[Token], i: int) -> str:
    """Only numbers of one sort can stand for each other."""
    if is_month(toks[i]):
        return "month"
    if any(t.key.startswith("percent") for t in unit(toks, i)[:1]):
        return "percent"
    return "year" if YEAR.fullmatch(toks[i].raw) else "number"


def unit(toks: list[Token], i: int, shared: bool = True) -> list[Token]:
    """The unit right after a number: 'kg', 'square metres', 'degrees celsius', 'euros a year'. In 'from 17 to 22 degrees' both have it."""
    after = toks[i + 1:i + 6]
    if shared and after[1:] and after[0].raw in ("to", "and", "or") and after[1].kind == "number":
        return [] if is_month(after[1]) or YEAR.fullmatch(toks[i].raw) else unit(toks, i + 2, shared=False)
    size = 1 if after and after[0].key in ("squar", "cubic", "nautical") else 0
    if len(after) <= size or after[size].key not in UNITS and not (after[0].kind == "word" and len(after[0].raw) < 3):
        return []
    end = size + 1
    if after[end:] and after[end].raw in ("celsius", "fahrenheit", "point", "points"):
        end += 1
    elif after[end + 1:] and after[end].raw in PER and after[end].gap == " " and after[end + 1].key in UNITS:
        end += 2
    return after[:end]


def same_unit(a: Sentence, i: int, b: Sentence, k: int) -> bool:
    """40 metres are not 40 feet."""
    mine, theirs = ([t.key for t in unit(s.tokens, n) if t.raw not in PER] for s, n in ((a, i), (b, k)))
    if b.cells and mine and not theirs:         # in a table the row or the column can have the unit
        labels = belongs(b, k).counts & UNITS - TIME
        return not labels or bool(labels & set(mine))
    return all(x == y for x, y in zip(mine, theirs))


def same_label(a: list[Token], i: int, b: list[Token], k: int) -> bool:
    """The 40 of 'BW-40' is a part of a name. It is not the 40 of '40 litres'."""
    def letters(toks: list[Token], n: int) -> str:
        before, gap = toks[n - 1], toks[n].gap
        joined = n and before.kind != "number" and (gap == "" or gap == "-" and before.capital) and not re.match(r"(?:1\d|20)\d\d", toks[n].raw)
        return before.key if joined else ""
    x, y = letters(a, i), letters(b, k)
    return x == y or k > 0 and x == b[k - 1].key or i > 0 and y == a[i - 1].key


def in_name(toks: list[Token], i: int) -> bool:
    """The 86 and the 64 of 'x86-64' are parts of a name."""
    return i > 0 and toks[i].gap in ("", "-") and (toks[i - 1].kind != "number" or in_name(toks, i - 1))


def limit(toks: list[Token], i: int) -> str:
    """The words before a number that make it the end of a range: 'more than'."""
    before = " ".join(t.raw.lower() for t in toks[max(0, i - 3):i]) if not PAUSE.search(toks[i].gap) else ""
    return max((words for words in LIMITS if f" {before}".endswith(f" {words}")), key=len, default="")


def exact(toks: list[Token], i: int) -> bool:
    """Does the text give just this number, without 'about' before it or 'or more' after it?"""
    before, after = [t.raw.lower() for t in toks[max(0, i - 4):i]], toks[i + 1 + len(unit(toks, i)):][:3]
    if {"than", *ROUND} & set(before[-2:]) or "between" in before or PASSED & {t.key for t in toks[max(0, i - 3):i]}:
        return False
    if toks[i + 1:] and toks[i + 1].gap.startswith("+"):
        return False
    return not any(a.raw in ("and", "or") and b.raw in AND_MORE for a, b in zip(after, after[1:]))


def phrase(toks: list[Token], item: list[int]) -> str:
    """A name, or a number with its unit, for people to read."""
    if toks[item[0]].kind != "number":
        return " ".join(toks[i].raw for i in item)
    raw = toks[item[0]].raw
    return " ".join([f"{int(raw):,}" if raw.isdigit() and len(raw) > 4 else raw, *(t.raw for t in unit(toks, item[0]))])


# The words and the year that a number goes with.

class Beside(NamedTuple):
    word: set[str]          # 'old' in '18 old doughs': the one right beside it
    counts: set[str]        # 'old' and 'dough'
    year: set[str]          # 2024 in '18 doughs in 2024'
    event: set[str]         # 'began' in 'began on 3 March', for dates
    label: set[str]         # 'Saturday' in the list item 'Saturday: 10:00 to 14:00'. In a claim: all words since the number before.


@lru_cache(maxsize=1 << 16)
def belongs(s: Sentence, i: int) -> Beside:
    toks = s.tokens
    if s.cells:
        return Beside(set(), set().union(*in_table(s, i)), set(), set(), set())
    begin = end = 0
    if s.kind == "item":
        end = next((k for k, t in enumerate(toks[:i + 1]) if ":" in t.gap), 0)
    elif s.kind == "claim":
        first, last = max(0, i - REACH), min(len(toks), i + REACH)
        begin = next((k for k in range(i - 1, first, -1) if s.numbers.get(k) == s.numbers[i] and not in_name(toks, k)), first)
        end = next((k for k in range(i + 1, last) if PAUSE.search(toks[k].gap) or toks[k].raw.lower() in CLAUSE), last)
    label = {t.key for k, t in enumerate(toks[begin:end], begin) if t.kind != "stop" and k != i and s.numbers.get(k) != "year"}
    dated = s.numbers[i] == "year" or toks[i + 1:] and is_month(toks[i + 1])
    verb = goes_with(toks, i, -1, 2) if dated else None
    event = {verb.key} if verb and verb.kind == "word" else set()
    if s.numbers[i] == "year":
        return Beside(set(), set(), set(), event, label)
    after = toks[i + 1 + len(unit(toks, i)):]
    if after and after[0].raw in ("of", "most"):               # '187 of them work', 'the 200 most used plugins'
        after = after[2 if after[1:] and after[1].raw in THEM else 1:]
    counts = [t.key for t in takewhile(lambda t: not PAUSE.search(t.gap) and (t.kind == "word" or is_month(t)), after[:SPAN])]
    return Beside(set(counts[:1]), set(counts), year_of(s, i), event, label)


@lru_cache(maxsize=1 << 16)
def in_table(s: Sentence, i: int) -> tuple[set[str], set[str]]:
    """What the row of a number in a table says, and what the first row says about its column."""
    labels = {k for k, sort in s.numbers.items() if k != i and (sort == "year" or s.cells[k] == s.cells[0])}
    row = {t.key for k, t in enumerate(s.tokens) if t.kind == "word" or k in labels}
    column = {t.key for head in s.above for t, cell in zip(head.tokens, head.cells) if cell == s.cells[i] and t.kind != "stop"}
    return row, column


def year_of(s: Sentence, i: int) -> set[str]:
    """The year of a number: 'in 2024' after it, or before it in the same part of the sentence."""
    for step in 1, -1:
        for k in range(i + step, max(-1, min(len(s.tokens), i + 9 * step)), step):
            if PAUSE.search(s.tokens[max(k, k - step)].gap) or s.tokens[k].raw.lower() in CLAUSE:
                break
            if s.numbers.get(k) in ("number", "percent"):
                break
            if s.numbers.get(k) == "year":
                return {s.tokens[k].key}
    return set()


def part(s: Sentence, item: list[int]) -> set[str]:
    """The words in its part of the sentence, up to the next number on each side, and the small words right beside it."""
    toks, out = s.tokens, set()
    for step, k in (-1, item[0] - 1), (1, item[-1] + 1):
        if 0 <= k < len(toks) and k not in s.numbers:
            out.add(f"{step} {toks[k].key}")
        while 0 <= k < len(toks) and abs(k - item[0]) < REACH:
            if PAUSE.search(toks[max(k, k - step)].gap) or toks[k].raw.lower() in CLAUSE:
                break
            if toks[k].kind != "stop":
                out.add(toks[k].key)
            if s.numbers.get(k, "month") != "month":
                break
            k += step
    return out


def has_word(s: Sentence, i: int) -> bool:
    """Does the sentence say what a number is about? In 'the south dock 9' and in '3 in 2021' it does not."""
    if s.numbers[i] == "year":
        before = goes_with(s.tokens, i, -1, 2)
        return not before or before.kind == "word"
    return bool(belongs(s, i).counts or unit(s.tokens, i))


# Words.

def around(toks: list[Token], item: list[int]) -> set[str]:
    """The nearest words on both sides."""
    left, right = toks[max(0, item[0] - 4 * SPAN):item[0]], toks[item[-1] + 1:item[-1] + 1 + 4 * SPAN]
    return {*[t.key for t in left if t.kind != "stop"][-SPAN:], *[t.key for t in right if t.kind != "stop"][:SPAN]}


def beside(toks: list[Token], item: list[int]) -> set[tuple[str, str]]:
    """The word on each side, at most two steps away. What opens a sentence has its beginning on the left."""
    out = set()
    if all(t.kind == "stop" for t in toks[:item[0]]) and "'" not in toks[item[-1]].raw:
        out.add(("left", ""))
    for side, near in ("left", toks[max(0, item[0] - 2):item[0]][::-1]), ("right", toks[item[-1] + 1:item[-1] + 3]):
        out |= {(side, t.key) for t in [t for t in near if t.kind != "stop"][:1]}
    return out


def goes_with(toks: list[Token], i: int, step: int, reach: int = 4) -> Token | None:
    """The next word with content on one side, up to a comma or full stop."""
    for k in range(i + step, max(-1, min(len(toks), i + (reach + 1) * step)), step):
        if PAUSE.search(toks[max(k, k - step)].gap):
            break
        if toks[k].kind != "stop":
            return toks[k]
    return None


def compares(toks: list[Token], i: int) -> tuple[int, int] | None:
    """The group and the side of a small word that compares. 'No more' is 'less', and 'almost all' is not 'all'."""
    low, before = toks[i].raw.lower(), toks[i - 1].raw.lower() if i else ""
    if low in ("least", "most") and before == "at":
        return COMPARE["more" if low == "least" else "less"]
    if low not in COMPARE or low in ("each", "every") and any(t.key in TIME for t in toks[i + 1:i + 2]):         # 'every year' is no part of a whole
        return None
    group, side = COMPARE[low]
    if low in ("more", "fewer", "less") and before in ("no", "not"):
        side = 1 - side
    elif low in ("all", "every", "each", "only") and before in ("almost", "nearly", "not"):
        side = -1
    return group, side


def initials(toks: list[Token], name: list[int]) -> str:
    return "".join(toks[i].raw[0].lower() for i in name) if len(name) > 1 else toks[name[0]].name
