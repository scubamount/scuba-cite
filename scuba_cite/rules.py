"""The rules: is each number, name and small word of a claim at its right place in a passage?"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from functools import cached_property
from itertools import permutations, product

from .near import (PAUSE, TIME, Sentence, around, belongs, beside, exact, goes_with, has_word, in_name, in_table, initials, limit, part, phrase,
                   same_label, same_unit, unit)
from .relations import reversed_comparison
from .words import COMPARE, LIMITS, OPPOSITE, UNITS, Token, holds, tokens

APART = 12       # only numbers and names that are so close in the claim can have changed places
AMOUNT, UP_DOWN, ON, PORTION, FOR = (COMPARE[word][0] for word in ("more", "up", "on", "most", "for"))
PLACE = frozenset("around at between from in near off on to towards".split())
QUOTE = re.compile(r"""(?<!\w)["“„«»][^"“”„«»]+["“”«»]
                     | (?<![\w'’])['‘](?!\d)(?:[^'‘’]|(?<=\w)['’](?=\w))+['’](?!\w)            # an apostrophe is no quotation mark
                   """, re.X)

Place = tuple[Sentence, list[int]]       # a number or a name in a sentence


class Said(Sentence):
    """A claim, ready to be compared."""

    def __init__(self, text: str, toks: list[Token], names: list[list[int]]):
        super().__init__(0, 0, text, toks, "claim", [])
        named = {i for name in names for i in name}
        self.names = names
        self.plain = {t.key for i, t in enumerate(toks) if t.kind == "word" and i not in named}
        self.named = {toks[i].key for i in named}
        self.known = {t.name for t in toks} | {initials(toks, name) for name in names}       # 'US' is also United States
        self.quotes = [m.group() for m in QUOTE.finditer(text) if len(m.group().split()) > 2]

    def shares(self, s: Sentence) -> int:
        """How many words of the claim does this sentence have?"""
        return len(s.keys & self.keys)


class Item:
    """A number or a name of a claim: where it stands in a source, and what could stand in its place."""

    def __init__(self, said: Said, at: list[int], seen: list[Sentence], whole: list[Sentence]):
        self.said, self.at, self.whole = said, at, whole            # seen: the sentences of its passages, whole: all of them
        self.number, self.tokens = at[0] in said.numbers, [said.tokens[i] for i in at]
        self.keys = {t.key for t in self.tokens + (unit(said.tokens, at[0]) if self.number else []) if t.kind != "stop"}
        self.places = {s: self.find(s) for s in seen}
        self.owner = None if self.number else mixed(self.tokens, whole)

    def find(self, s: Sentence) -> tuple[list[Place], list[Place]]:
        """Its places in a sentence, and those of its rivals."""
        own, rivals, said = [], [], self.said
        for k, sort in s.numbers.items() if self.number else ():
            if not same_label(said.tokens, self.at[0], s.tokens, k):
                continue
            if holds({s.tokens[k].key}, self.tokens[0]) and same_unit(said, self.at[0], s, k):
                own.append((s, [k]))
            elif sort == said.numbers[self.at[0]]:
                rivals.append((s, [k]))
        for name in s.names if not self.number else ():
            spelled = [s.tokens[k].name for k in name]
            other = relative(spelled, [t.name for t in self.tokens])
            if not other and {*spelled} & {t.name for t in self.tokens}:
                own.append((s, name))
            elif other or not said.known & {*spelled, initials(s.tokens, name)} and same_role(said.tokens, self.at, s.tokens, name):
                rivals.append((s, name))
        return own, rivals

    def own(self, near: list[Sentence]) -> list[Place]:
        return [place for s in near for place in self.places[s][0]]

    def dated(self, own: list[Place]) -> bool:
        """The same year goes with this number in the claim and in the passage."""
        return self.number and any(belongs(self.said, self.at[0]).year & belongs(s, k).year for s, [k] in own)

    @cached_property
    def all_rivals(self) -> list[Place]:
        return [place for s in self.whole for place in self.find(s)[1]]

    def wrong(self, run: list[Sentence], near: list[Sentence], swapped: Place | None) -> list[tuple[str, str]] | None:
        """None when it is at its right place in this passage. Or else what the claim says and what the passage says, if that is known."""
        said, i, own = self.said, self.at[0], self.own(near)
        rivals = [place for s in near for place in self.places[s][1]]
        if self.number:
            known = said.keys - {self.tokens[0].key}
            rivals = [(s, [k]) for s, [k] in rivals if s.tokens[k].key not in known]            # those that the claim does not have
            if has_word(said, i) and any(s in run for s, _ in own) and not any(has_word(s, k) for s, [k] in own):
                rivals = [(s, [k]) for s, [k] in rivals if not has_word(s, k)]            # only these can be compared with it
                words = around(said.tokens, self.at)
                if not any(words & around(s.tokens, k) for s, k in own):        # and one that has all the words around it, anywhere in the source
                    rivals += [(s, k) for s, k in self.all_rivals if words <= around(s.tokens, k) and s.tokens[k[0]].key not in known]
            if any(s.cells and not in_cell((s, k)) for s, k in own):
                other = None            # it stands in the first row or column of a table and says what the cells are
            else:
                other = instead(said, self.at, own, rivals) or swapped or own and (
                    with_another(said, i, own, self.all_rivals) or better_cell(said, i, own, self.all_rivals))
            if not own:                 # the same number with another unit says most
                other = next(((s, [k]) for s, [k] in rivals if s.tokens[k].key == self.tokens[0].key), other)
            stands, beyond_it = bool(own), beyond(said, i, own)
        else:
            other = instead(said, self.at, own, rivals) or swapped or self.owner
            stands, beyond_it = has_name(self.tokens, near, self.whole), None
        pair = (phrase(said.tokens, self.at), phrase(other[0].tokens, other[1])) if other else beyond_it
        return None if stands and not (own and pair) else [pair] if pair else []


def relative(a: list[str], b: list[str]) -> bool:
    """Otto Lemmer and Karl Lemmer have one last name and are two people."""
    return len(a) == len(b) == 2 and a[1] == b[1] and a[0] != b[0] and not a[0].startswith(b[0][0])


def same_role(a: list[Token], x: list[int], b: list[Token], y: list[int]) -> bool:
    """Can one name stand for the other? A place can not stand for a person. After 'of' it can be anything."""
    def role(toks: list[Token], item: list[int]) -> str:
        before = [t.key for t in toks[max(0, item[0] - 2):item[0]] if t.key != "the"][-1:]
        return "of" if before == ["of"] else "place" if before and before[0] in PLACE else "other"
    roles = {role(a, x), role(b, y)}
    return len(roles) == 1 or "of" in roles


def has_name(name: list[Token], near: list[Sentence], whole: list[Sentence]) -> bool:
    def stands(t: Token, where: list[Sentence]) -> bool:       # 'CEO' also stands in 'chief executive officer'
        return any(t.name in s.spelled or len(t.raw) > 1 and t.raw.isupper() and t.name in s.initials for s in where)
    lack, spelled = [t for t in name if not stands(t, near)], {t.name for t in name}
    if not lack or len(name) > 1 and any("".join(t.raw[0].lower() for t in name) in s.spelled for s in near):
        return True
    # 'Vale' alone may stand for Tom Vale, when the source has the full name somewhere.
    return all(stands(t, whole) for t in lack) and any({s.tokens[i].name for i in n} <= spelled for s in near for n in s.names)


# What stands in the passage instead? Each of these rules answers with the other number or name.

def fit(said: Said, item: list[int], place: Place, wide: bool = False) -> int:
    """How many of the words around it are the same in the claim and at this place."""
    (s, at), words = place, around(said.tokens, item)
    if s.cells:
        return len(words & belongs(s, at[0]).counts)
    return len(words & (s.keys if wide else around(s.tokens, at))) + len(beside(said.tokens, item) & beside(s.tokens, at))


def instead(said: Said, item: list[int], own: list[Place], rivals: list[Place]) -> Place | None:
    """The one that fits best. When the passage has the claim's own number or name too, the other one has to fit clearly better."""
    best, most = None, 0
    for rival in rivals:
        wide = bool(own) and all(s is not rival[0] for s, _ in own)        # in another sentence, all its words count
        ahead = fit(said, item, rival, wide) - 1 - max((fit(said, item, place, wide) for place in own), default=0)
        if ahead > most:
            best, most = rival, ahead
    return best


def with_another(said: Said, i: int, own: list[Place], rivals: list[Place]) -> Place | None:
    """The number that has the claim's word or year beside it, when the claim's own number has another word or year there."""
    mine, theirs = belongs(said, i), [belongs(s, k) for s, [k] in own]
    for name in "counts", "year", "event", "label":
        words = getattr(mine, name)
        if name == "counts" and (better := next(((s, [k]) for s, [k] in rivals if same_unit(said, i, s, k) and any(s is x for x, _ in own) and
                                                 all(set() < words & other.counts < words & belongs(s, k).counts for other in theirs)), None)):
            return better
        if not words or not all(getattr(other, name) and not getattr(other, name) & words for other in theirs):
            continue
        for s, [k] in rivals:
            if not getattr(belongs(s, k), "word" if name == "counts" else name) & words or name == "label" and s.above != own[0][0].above:
                continue
            # The source can have two words for one thing, '482 adults' and '300 participants'. So the words around it have to agree.
            if name != "counts" or all(fit(said, [i], (s, [k])) > fit(said, [i], place) for place in own):
                return s, [k]
    return None


def better_cell(said: Said, i: int, own: list[Place], rivals: list[Place]) -> Place | None:
    """The number in another cell of the table, when the claim names its row and its column better."""
    if not all(in_cell(place) for place in own):
        return None
    best, (rows, columns) = None, max((named(said, i, place) for place in own), key=sum)
    most = rows + columns
    for s, [k] in rivals:
        if not in_cell((s, [k])) or all(s.above != x.above for x, _ in own) or s.tokens[k].key in said.keys or not same_unit(said, i, s, k):
            continue
        row, column = named(said, i, (s, [k]))
        # When the claim does not name its own column, another one only counts right beside the number: '21,900 tours in 2024'.
        points = row + (column if columns or (belongs(said, i).counts | belongs(said, i).year) & in_table(s, k)[1] else 0)
        if points > most:
            best, most = (s, [k]), points
    return best


def in_cell(place: Place) -> bool:
    """Is this number in the inside of a table, not in its first row or first column?"""
    (s, [k]) = place
    return bool(s.cells) and s.cells[k] > s.cells[0] and any(head.cells for head in s.above)


def named(said: Said, i: int, place: Place) -> tuple[int, int]:
    """How many words of its row and of its column does the claim have for this number?"""
    words, (row, column) = belongs(said, i).label | belongs(said, i).year, in_table(place[0], place[1][0])
    return len(words & row), len(words & column - row)


def exchanged(said: Said, items: list[Item], near: list[Sentence]) -> list[Place | None]:
    """Pairs of the claim of which each fits better at the place of the other: '52 panels on 84,000 hectares'."""
    out: list[Place | None] = [None] * len(items)
    for n, one in enumerate(items):
        for m, two in enumerate(items[max(0, n - APART):n], max(0, n - APART)):
            ones, twos = one.own(near), two.own(near)
            table = [one.number and in_cell(place) for place in ones + twos]
            if not ones or not twos or one.dated(ones) or two.dated(twos) or one.tokens[0].key == two.tokens[0].key or \
                    said.numbers.get(one.at[0]) != said.numbers.get(two.at[0]) or any(table) and not all(table):
                continue
            leave = {t.key for t in one.tokens + two.tokens}

            def best(item: Item, where: list[Place]) -> tuple[int, Place]:
                mine = part(said, item.at) - leave
                points = [sum(named(said, item.at[0], place)) if table[0] else len(mine & part(*place) - leave) for place in where]
                return max(zip(points, where), key=lambda x: x[0])
            here, there = best(one, twos), best(two, ones)
            if here[0] > best(one, ones)[0] and there[0] > best(two, twos)[0] or one.number and not table[0] and crossed(said, one, two, near):
                out[n], out[m] = here[1], there[1]
    return out


def crossed(said: Said, one: Item, two: Item, near: list[Sentence]) -> bool:
    """Does each of the two numbers have a word that in the passage goes only with the other? 'Voted 4 to 7' for '7 to 4' is the same fault."""
    def words(s: Sentence, k: int) -> set[str]:
        return {w for w in part(s, [k]) if " " not in w} - {one.tokens[0].key, two.tokens[0].key}

    def score(s: Sentence, k: int, n: int) -> bool:
        return n - k == 2 and s.tokens[k + 1].raw == "to"
    (i,), (j,) = one.at, two.at
    a, b = words(said, i), words(said, j)
    pairs = [(s, k, n) for s, [k] in one.own(near) for x, [n] in two.own(near) if s is x]
    if not pairs or [t.key for t in unit(said.tokens, i)] != [t.key for t in unit(said.tokens, j)]:
        return False
    if score(said, j, i):           # 'two' is the first of them in the claim
        return all(score(s, k, n) for s, k, n in pairs)
    return all((a - b) & (words(s, n) - words(s, k)) and (b - a) & (words(s, k) - words(s, n)) for s, k, n in pairs)


def mixed(name: list[Token], whole: list[Sentence]) -> Place | None:
    """'Alice Salt', when the source has Alice Fenwick and Bruno Salt: the real owner of the last name."""
    if len(name) < 2:
        return None
    first, last = name[-2].name, name[-1].name
    full = [(s, n, [s.tokens[i].name for i in n]) for s in whole for n in s.names if len(n) > 1]
    if any(first in n and last in n for _, _, n in full) or not any(first in n[:-1] for _, _, n in full) or \
            any(t.name == first and not t.capital for s in whole for t in s.tokens):      # a title, such as 'president'
        return None
    return next(((s, item) for s, item, n in full if last in n[1:]), None)


def beyond(said: Said, i: int, own: list[Place]) -> tuple[str, str] | None:
    """'More than 300', when the passage says 300 or 'fewer than 300'."""
    mine, after = limit(said.tokens, i), said.tokens[i + 1:i + 2]
    if not mine or not own or any(s.tokens[k].key != said.tokens[i].key for s, [k] in own):
        return None
    strict = len(LIMITS[mine]) == 1 and not (mine == "over" and after and after[0].key in TIME)      # 'over two winters' are two winters
    for s, [k] in own:
        theirs = limit(s.tokens, k)
        if LIMITS[theirs][0] == LIMITS[mine][0] if theirs else not (strict and exact(s.tokens, k)):
            return None
    return f"{mine} {phrase(said.tokens, [i])}", f"{theirs} {phrase(s.tokens, [k])}".strip()


# Words that turn a claim around: what the claim says, and what the source says.

def denied(said: Said, whole: list[Sentence]) -> list[tuple[Token, str]]:
    """The words of the claim that have a 'not' on one side only. The sentence of the source with most words of the claim decides."""
    out, shared = [], [(said.shares(s), s) for s in whole if s.kind != "head"]
    for i, t in enumerate(said.tokens):
        if t.kind == "stop":
            continue
        most = max((n for n, s in shared if t.key in s.keys), default=0)
        there = [(s, k) for n, s in shared if n == most and t.key in s.keys for k, x in enumerate(s.tokens) if x.key == t.key]
        points = [fit(said, [i], (s, [k])) for s, k in there]
        same = [(s, k) for (s, k), n in zip(there, points) if n == max(points)]
        if same and t.turned and not any(any(x.denies for x in statement(s, k)) for s, k in same):
            out.append((t, same[0][0].tokens[same[0][1]].raw))
        elif same and t.turned is False and all((x := s.tokens[k]).turned or x.ends and not said.denies for s, k in same):
            out.append((t, f"not {same[0][0].tokens[same[0][1]].raw}"))
    return out


def statement(s: Sentence, k: int) -> list[Token]:
    """The part of a sentence up to a semicolon or colon on each side of this word."""
    ends = [0, *(n for n, t in enumerate(s.tokens) if n and re.search("[;:]", t.gap)), len(s.tokens)]
    return s.tokens[max(n for n in ends[:-1] if n <= k):min(n for n in ends[1:] if n > k)]


def says_no(said: Said, s: Sentence) -> bool:
    """Is there a 'not' in the statement that has most words of the claim? 'No device failed' also says it for the pumps."""
    parts = [statement(s, k) for k in range(len(s.tokens))]
    return bool(parts) and any(t.denies for t in max(parts, key=lambda part: len({t.key for t in part} & said.keys)))


def sides(s: Sentence) -> list[list[int]]:
    """The parts of a sentence between commas and before 'but' or 'while'."""
    out: list[list[int]] = [[]]
    for k, t in enumerate(s.tokens):
        if k and (PAUSE.search(t.gap) or t.raw.lower() in ("but", "while", "whereas")):
            out.append([])
        out[-1].append(k)
    return out


def other_side(said: Said, s: Sentence | None) -> list[tuple[str, str]]:
    """'In the placebo group 38% fell', when the source says 'in the vitamin group 38% fell, in the placebo group 37%'."""
    if not s or s.kind == "row" or not 1 < len(parts := sides(s)) < 9:
        return []
    toks = s.tokens

    def keys(all_of: list[Token], at: list[int]) -> set[str]:
        return {t.key for k in at if (t := all_of[k]).kind != "stop" and not in_name(all_of, k) or t.key in ("for", "against")}
    mine, name = keys(said.tokens, [*range(len(said.tokens))]), {k: n for n in s.names for k in n}
    beside: dict[int, set[tuple[str, str]]] = defaultdict(set)
    for k, (t, after) in enumerate(zip(toks, toks[1:])):
        if t.kind == after.kind == "word" and after.gap in (" ", "-"):
            beside[k].add(("after", after.key))
            beside[k + 1].add(("before", t.key))

    def rivals(x: int, y: int) -> bool:         # 'vitamin' and 'placebo' before 'group', or two names
        if x in name and y in name:
            other = name[y]
            return same_role(toks, name[x], toks, other) and not said.known & {*(toks[k].name for k in other), initials(toks, other)}
        return x not in name and y not in name and bool(beside[x] & beside[y]) and not {toks[x].key, toks[y].key} & UNITS
    once = {key for key, n in Counter(key for at in parts for key in keys(toks, at)).items() if n == 1}
    for here, there in permutations(parts, 2):
        a, b = keys(toks, here), keys(toks, there)
        if mine & b - a:
            for x, y in product([k for k in here if toks[k].key in mine & once and toks[k].kind == "word"],
                                [k for k in there if toks[k].key not in mine | a and toks[k].kind == "word"]):
                if rivals(x, y) and not mine & a - b - {toks[k].key for k in name.get(x, [x])}:
                    return [(phrase(toks, name.get(x, [x])), phrase(toks, name.get(y, [y])))]
    return []


def opposites(said: Said, run: list[Sentence]) -> list[tuple[str, str]]:
    """'Rose' for 'fell'."""
    out, mine, there = [], {t.key for t in said.tokens}, {key for s in run for key in s.keys}
    for i, t in enumerate(said.tokens):
        for s in run if t.key in OPPOSITE and not t.turned and t.key not in there else []:
            for k, x in enumerate(s.tokens):
                if x.key in OPPOSITE[t.key] and x.key not in mine and not x.turned and (
                        fit(said, [i], (s, [k])) > 1 or len(s.keys) > 1 and s.keys - {x.key} <= mine):       # 'Sunday: closed'
                    out.append((t.raw, x.raw))
    return out


def turned(said: Said, run: list[Sentence], main: Sentence | None) -> list[tuple[str, str]]:
    """'Before' for 'after', or 'all' for 'most', next to the same word."""
    out = []
    for i, mine in said.compares.items():
        others = [(s, k) for s in run if s.denies == said.denies for k, side in s.compares.items() if side[0] == mine[0]]
        if mine[0] == PORTION and all(s.compares[k] != mine for s, k in others) and any(s is main for s, _ in others):
            out.append((said.tokens[i].raw, next(s.tokens[k].raw for s, k in others if s is main)))         # 'half of them' for 'most adults'
            continue
        for step in 1, -1:              # the word after it decides, and without one the word before it
            word = goes_with(said.tokens, i, step)
            same = [(s, k) for s, k in others if word and (x := goes_with(s.tokens, k, step)) and x.key == word.key]
            if same:
                if all(s.compares[k] != mine for s, k in same) and not (mine[0] == AMOUNT and (
                        word.kind == "number" or reversed_comparison(said, same[0][0]))):
                    out.append((said.tokens[i].raw, same[0][0].tokens[same[0][1]].raw))
                break
    return out


def misquoted(quotes: list[str], whole: list[Sentence]) -> list[str]:
    """The quotes that do not stand in the source word for word."""
    def bare(toks: list[Token]) -> str:
        return " " + " ".join(t.raw.lower() for t in toks) + " "
    source = bare([t for s in whole for t in s.tokens]) if quotes else ""
    wrong = []
    for quote in quotes:
        start = 0
        for piece in re.split(r"…|\.\.\.|\[[^\]]*\]", quote[1:-1]):
            if not piece.strip():
                continue
            words = bare(tokens(piece))
            at = source.find(words, start)
            if at < 0:
                wrong.append(quote)
                break
            start = at + len(words) - 1  # the space after this piece can start the next
    return wrong


def small_words(said: Said, near: list[Sentence]) -> list[str]:
    """The small words of the claim, such as 'more', 'after' and 'only', that have no word of the same kind in the passage."""
    there, out = {side for s in near for side in s.compares.values()}, []
    proved = {i for k in said.numbers if limit(said.tokens, k) and not any(said.tokens[k].key in s.keys for s in near)
              for i in range(k - 3, k)}             # 312 people are 'more than 300'
    for i, side in said.compares.items():
        t = said.tokens[i]
        if side not in there and side[0] not in (UP_DOWN, ON, FOR) and i not in proved and t.kind == "stop":        # 'up' is a part of many verbs
            out.append(f"at {t.raw}" if t.raw in ("least", "most") and side[0] == AMOUNT else t.raw)
    return out
