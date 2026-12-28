"""Compare each claim with the text of the source that it cites."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from .near import YEAR, Sentence, phrase
from .read import Claim, blocks, clean, flat, sentences
from .relations import relation_change
from .rules import Item, Said, denied, exchanged, misquoted, opposites, other_side, says_no, small_words, turned
from .words import SCALE, Token, holds, tokens

SIZE = 3        # a passage has at most three sentences in a row
ENOUGH = 0.6    # this much of a claim has to stand in the passage; rare words count more
SLACK = 0.5     # a passage may hold this much less of the plain words than the best one of its source


@dataclass
class Match:
    """How well a passage carries a claim."""
    passage: list[Sentence]
    source: int = 0
    share: float = 0.0                                           # how much of the claim stands there
    rest: float = 0.0                                            # the same without its wrong numbers
    wrong: list[str] = field(default_factory=list)               # "number" or "word" for each thing that is wrong
    missing: list[str] = field(default_factory=list)             # what the passage lacks
    lost: list[list[int]] = field(default_factory=list)          # the places in the claim of the numbers and names that it lacks
    differs: list[tuple[str, str]] = field(default_factory=list)     # what the claim says, what the passage says

    @property
    def ok(self) -> bool:
        return self.share >= ENOUGH and not self.wrong


class Checker:
    def __init__(self, texts: dict[int, str]):
        self.sources = {n: read(text) for n, text in texts.items()}
        every = [s for source in self.sources.values() for s in source]
        words = [t for s in every for t in s.tokens if t.kind == "word"]
        self.small = {t.key for t in words if not t.capital and len(t.raw) > 2}
        self.big = {t.key for t in words if t.capital and not t.first}
        self.count, self.seen = len(every), Counter(k for s in every for k in s.keys)
        for s in every:
            s.names = self.names(s.tokens)

    def names(self, toks: list[Token]) -> list[list[int]]:
        """The names in a sentence, as places: runs of words with a capital letter."""
        out: list[list[int]] = []
        for i, t in enumerate(toks):
            if t.kind != "word" or not t.capital:
                continue
            if t.first and t.raw[1:] == t.raw[1:].lower():       # it opens the sentence: is it a name at all?
                after = toks[i + 1] if i + 1 < len(toks) else t
                pair = after.kind == "word" and after.capital and after.gap == " "
                if t.key in self.small or not pair and t.key not in self.big:
                    continue
            if out and out[-1][-1] == i - 1 and not re.search(r"[^\s.'-]", t.gap):
                out[-1].append(i)
            else:
                out.append([i])
        return out

    def weigh(self, keys: set[str]) -> float:
        """Rare words count more, and a word that no source has counts most. fsum does not depend on the order of a set."""
        return math.fsum(math.log((self.count + 1) / (self.seen[k] + 0.5)) for k in keys)

    def check(self, claim: Claim, *, review: bool = False) -> dict:
        toks = tokens(claim.text, claim.opens)
        said = Said(claim.text, toks, self.names(toks))
        out = {"line": claim.line, "claim": claim.text, "cites": claim.cites}
        cites = [n for n in claim.cites if n in self.sources]
        if len(cites) < len(claim.cites):
            out["no_text"] = [n for n in claim.cites if n not in cites]
        if not cites:
            return {**out, "verdict": "no text"}
        found = [m for n in cites if (m := self.look(said, n))]
        best, carry = max(found, key=lambda m: (m.ok, m.share), default=Match([])), [m for m in found if m.ok]
        if not carry and (parts := self.together(said, found)):         # each of several sources may carry a part
            best, carry = parts
            out["together"] = [m.source for m in carry]
        others = [] if carry else [m for n in self.sources if n not in cites and (m := self.look(said, n)) and m.ok]
        if others:
            verdict, best = "other source", max(others, key=lambda m: m.share)
        elif not carry and set(best.wrong) == {"number"} and best.differs and best.rest >= ENOUGH:
            verdict = "other number"
        elif "no_text" in out:
            verdict = "no text"
        elif carry:
            verdict = "supported"
        elif best.passage and not best.wrong:
            verdict = "review words"
        else:
            verdict = "not found"
        idle = [n for n in cites if n not in [m.source for m in carry]]
        if idle and (carry or verdict == "no text"):
            out["not_found_in"] = idle
        out["verdict"] = verdict
        if review and verdict == "not found":
            if not best.passage:
                out["review"] = "no passage"
            elif "number" in best.wrong:
                out["review"] = "check number"
            else:
                out["review"] = "check change"
        if best.passage and (carry or verdict != "no text"):
            out.update(source=best.source, source_line=best.passage[0].line, passage=" ".join(s.text for s in best.passage),
                       share=round(best.share, 2), missing=best.missing, differs=[list(d) for d in best.differs],
                       elsewhere=self.elsewhere(said, best))
        return out

    def look(self, said: Said, source: int) -> Match | None:
        """The passage of this source that carries the claim best."""
        whole, runs = self.sources[source], []
        rounded = [t for t in said.tokens if t.round]
        for i, s in enumerate(whole):
            for run in (whole[i:i + size] for size in range(1, SIZE + 1)):
                if s.keys & said.keys and run[-1].keys & said.keys and run[-1].part == s.part:
                    keys = {k for x in with_above(run) for k in x.keys}
                    runs.append((run, keys & said.keys | {t.key for t in rounded if holds(keys, t)}))
        if not runs:
            return None
        enough = ENOUGH * self.weigh(said.keys)
        most = max(self.weigh(there & said.plain) for _, there in runs) - SLACK * self.weigh(said.plain)
        # Here every name counts as found. 'match' looks at the names one by one.
        good = [run for run, there in runs if self.weigh(there | said.named) >= enough and self.weigh(there & said.plain) >= most]
        if good:
            best = max(self.match(said, good, whole), key=lambda m: (m.ok, m.share, -len(m.passage)))
        else:           # nothing carries the claim: this passage only shows what the source says instead
            near = max(runs, key=lambda r: (self.weigh(r[1]) + self.weigh(r[1] & said.plain), -len(r[0])))
            [best] = self.match(said, [near[0]], whole)
        best.source = source
        return best

    def together(self, said: Said, found: list[Match]) -> tuple[Match, list[Match]] | None:
        """The fewest of these passages that carry the claim together."""
        def join(parts: list[Match]) -> Match:
            [both] = self.match(said, [[s for m in parts for s in m.passage]], [s for m in parts for s in self.sources[m.source]])
            both.source = parts[0].source if parts else 0
            return both
        if len(found) < 2 or not join(found).ok:
            return None
        for m in found:
            if join(rest := [x for x in found if x is not m]).ok:
                found = rest
        return join(found), found

    def match(self, said: Said, runs: list[list[Sentence]], whole: list[Sentence]) -> list[Match]:
        """Compare a claim with passages of a source: its numbers and names, then its other words."""
        toks, seen, out = said.tokens, list(dict.fromkeys(s for run in runs for s in with_above(run))), []
        items = [Item(said, at, seen, whole) for at in [*([i] for i in said.numbers if toks[i].raw.lower() != "one"), *said.names]]
        repeated = [k for k, count in Counter(toks[i].key for i in said.numbers if toks[i].raw.lower() != "one").items() if count > 1]
        nots, misquotes = denied(said, whole), [(quote, "") for quote in misquoted(said.quotes, whole)]
        texts = [s for s in whole if s.kind != "head"]
        closest = [max(texts, key=said.shares)] if texts else []            # what this sentence says counts, whatever the passage is
        for run in runs:
            m, near = Match(run), with_above(run)
            lost, lost_numbers = {k for k in said.plain if not any(k in s.keys for s in near)}, set()
            for item, swapped in zip(items, exchanged(said, items, near)):
                if (wrong := item.wrong(run, near, swapped)) is None:
                    continue
                (lost_numbers if item.number else lost).update(item.keys)
                m.wrong.append("number" if item.number else "word")
                m.missing.append(wrong[0][0] if wrong else phrase(toks, item.at))
                if not item.number or not item.own(near):
                    m.lost.append(item.at)
                m.differs += wrong
            if repeated and not m.wrong:
                figures = Counter(s.tokens[i].key for s in near for i in s.numbers)
                for key in repeated:
                    if figures[key] == 1 and figures.keys() - said.keys:
                        m.wrong.append("number")
                        m.missing.append(f"another {key}")
            lost -= lost_numbers            # a unit goes with its number
            m.missing += [t.raw for t in toks if t.kind == "word" and t.key in lost & said.plain]
            m.missing += [w for w in small_words(said, near) if not any(x.startswith(f"{w} ") for x in m.missing)]        # 'more' in 'more than 300'
            main = max((s for s in near if s.kind != "head" or s in run), key=said.shares, default=None)
            denies, wide = main and says_no(said, main), list(dict.fromkeys([*run, *closest]))
            turns = [*((f"not {t.raw}" if t.turned else t.raw, other) for t, other in nots if not (t.turned and denies)),
                     *opposites(said, wide), *turned(said, wide, main), *misquotes, *other_side(said, main)]
            if run and not turns and not m.wrong and not (said.denies and len(run) > 1 and any(s.denies for s in run)):
                anchor = max(run, key=lambda s: (said.shares(s), -len(s.keys)))
                if change := relation_change(said, anchor):
                    turns.append(change)
            m.differs += turns
            m.wrong += ["word"] * len(turns)
            there = self.weigh(said.keys - lost - lost_numbers)
            m.share, m.rest = there / (self.weigh(said.keys) or 1), there / (self.weigh(said.keys - lost_numbers) or 1)
            out.append(m)
        return out

    def elsewhere(self, said: Said, m: Match) -> list[list]:
        """Missing numbers and names that stand in another passage of the source, with the line."""
        out = []
        for item in m.lost:
            t, spelled = said.tokens[item[0]], {said.tokens[i].name for i in item}
            for s in self.sources[m.source]:
                if s not in m.passage and (holds(s.keys, t) if t.kind == "number" else spelled <= s.spelled):
                    out.append([phrase(said.tokens, item), s.line])
                    break
        return out


def read(text: str) -> list[Sentence]:
    """The sentences of a source, each with the headings that it stands under."""
    text = clean(text)
    out: list[Sentence] = []
    title = heading = lead = head = None         # lead: the sentence before a list or a table, head: the first row
    part, before = 0, ""
    for block in blocks(text):
        if block.kind != before:
            lead, head = out[-1] if out and block.kind in ("item", "row") and before == "text" else None, None
        before = block.kind
        for start, sentence in sentences(block):
            line = text.count("\n", 0, start + len(sentence) - len(sentence.lstrip())) + 1
            if block.kind == "head":
                part, heading = part + 1, None
            above = list(dict.fromkeys(s for s in (title, heading, lead, head) if s))
            toks = tokens(flat(text[start:start + len(sentence)]))            # here a table row still has its lines
            if block.kind == "row":
                in_full(toks, above)
            new = Sentence(line, part, flat(sentence), toks, block.kind, above)
            if block.kind == "row":
                head = head or new
            if block.kind == "head":
                heading = new
            title = title or new          # a text without a title has its first sentence for one
            out.append(new)
    return out


def in_full(row: list[Token], above: list[Sentence]) -> None:
    """Under 'million euros', 78.9 also means 78,900,000."""
    scale = next((t.raw for t in [*row, *(t for s in above for t in s.tokens)] if t.raw.lower() in SCALE), "")
    for i in reversed(range(len(row) if scale else 0)):
        if re.fullmatch(r"\d+(\.\d+)?", row[i].key) and not YEAR.fullmatch(row[i].raw):
            row.insert(i + 1, tokens(f"{row[i].key} {scale}")[0])


def with_above(run: list[Sentence]) -> list[Sentence]:
    return list(dict.fromkeys([*run, *(a for s in run for a in s.above)]))
