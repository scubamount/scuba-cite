"""Compare relations whose arguments can trade places in a rewrite."""

from __future__ import annotations

from functools import lru_cache
from typing import NamedTuple

from .near import Sentence


class Signals(NamedTuple):
    negative: str
    direction: int
    trend: str
    comparison: int
    cause: int
    order: int


_UP = frozenset(
    """more higher greater larger longer faster heavier taller rise rises rose risen grew grow increase increases increased
increasing climbed gained doubled jumped hausse augmente augmentent augmentation progresse progressent progression monte montent
plus davantage superieur superieure superieurs superieures accru accrue grimpe grimpent bondi double
warmer hotter wider stronger later taller greater beat exceeded rises rising expanded gained improved""".split()
)
_DOWN = frozenset(
    """less fewer lower smaller shorter slower lighter fall falls fell fallen drop drops dropped decline declines declined
decrease decreases decreased decreasing shrank halved reduced baisse baissent diminue diminuent diminution chute chutent recule
reculent recul moins inferieur inferieure inferieurs inferieures reduit reduite flechi
cooler colder narrower weaker earlier sooner smaller declining fell declined cut reduced""".split()
)
_CAUSE = frozenset(
    """cause causes caused causing trigger triggers triggered drove drives provoked provoque provoquent
forced forces prompted prompts sparked sparks generated led halted pushed brought responsible
entraine entrainent causee causes causees declenche declenchent engendre engendrent occasionne genere suscite explique expliquait origine""".split()
)
_LINK = frozenset(
    """associated association linked related correlated correlation coincided coincides alongside accompanied causal
associe associee associes associees lie liee lies liees lien correle correlee coincident coincide accompagne parallele""".split()
)


@lru_cache(maxsize=4096)
def _signals(s: Sentence) -> Signals:
    negative = trend = ""
    explicit = False
    direction, comparison, cause, order = 0, -1, -1, 0
    for i, t in enumerate(s.tokens):
        word = t.raw.lower()
        after = s.tokens[i + 1].raw.lower() if i + 1 < len(s.tokens) else ""
        prev = s.tokens[i - 1].raw.lower() if i else ""
        if word in (
            "interdit",
            "interdite",
            "interdits",
            "interdites",
            "forbidden",
            "prohibited",
            "barred", "banned", "excluded", "forbade", "forbid", "prohibits",
        ) or (
            t.denies
            and word not in ("lack", "lacked", "lacking", "lacks")
            and after not in ("only", "just", "more", "less", "fewer", "que", "extra", "additional", "charge", "explanation", "way")
        ):
            if negative.lower() not in ("not", "pas"):
                negative = t.raw
        if word == "sans" and after == "que":
            break
        if (word in _UP or word in _DOWN) and (not explicit or word in ("plus", "moins", "more", "less", "fewer")):
            side = 1 if word in _UP else -1
            if word in ("plus", "moins") and after in (
                "tot",
                "court",
                "courte",
                "faible",
                "petit",
                "petite",
                "lent",
                "lente",
                "bas",
                "basse",
                "breve",
            ):
                side = -side
            if word in ("plus", "moins", "more", "less", "fewer") and not explicit:
                direction, explicit = 0, True
            direction = side if direction in (0, side) else 2
            trend = t.raw
        if direction and (word in ("than", "que", "beat", "exceeded") or word.startswith("qu'")):
            comparison = i
        if word in ("avant", "apres", "before", "after") and not direction:
            direction, trend, comparison = (-1 if word in ("avant", "before") else 1), t.raw, i
        if word == "brought" and after != "about" or word == "responsible" and after != "for":
            continue
        if word == "account" and after == "of" and prev == "on":
            cause, order = i, -1
        if word == "cause" and prev in ("la", "de"):
            cause, order = i, 0
        elif word == "cause" and after in ("de", "du", "des"):
            cause, order = i, -1
        elif word == "origine" and prev != "a":
            continue
        elif (
            word in _CAUSE
            or word in ("led", "lead", "leads", "conduit", "conduisent", "abouti")
            and after in ("to", "a")
        ):
            cause, order = i, -1 if after in ("by", "par") else 1
        elif (
            word in ("due", "dues", "dus", "du")
            and after in ("to", "a", "au", "aux")
            or word in ("because", "grace", "consequence")
        ):
            cause, order = i, -1
        elif word in (
            "result",
            "results",
            "resulted",
            "resulte",
            "resultent",
        ) and after in ("in", "from", "de", "du"):
            cause, order = i, 1 if after == "in" else -1
        elif word in _LINK and cause < 0:
            cause = i
    return Signals(negative, direction, trend, comparison, cause, order)


def _order(said: Sentence, cut: int, main: Sentence, other_cut: int) -> int:
    """Same order (+1), reversed (-1), or too little evidence (0)."""
    left = {t.key for t in said.tokens[:cut] if t.kind != "stop"}
    right = {t.key for t in said.tokens[cut:] if t.kind != "stop"}
    a = [i for i, t in enumerate(main.tokens) if t.key in left - right]
    b = [i for i, t in enumerate(main.tokens) if t.key in right - left]
    if other_cut >= 0:
        if any(i >= other_cut for i in a) and any(i < other_cut for i in b):
            return -1
        if any(i < other_cut for i in a) and any(i >= other_cut for i in b):
            return 1
    if other_cut < 0 and a and b:
        if max(a) < min(b):
            return 1
        if max(b) < min(a):
            return -1
    if other_cut >= 0:
        if any(i >= other_cut for i in a) and not b or b and max(b) < other_cut and not a:
            return -1
    return 0


def _negative_change(said: Sentence, main: Sentence, mine: Signals, other: Signals) -> bool:
    if mine.negative and other.negative:
        # 'Without a licence, they could not enter' adds a second negative.
        return (other.negative.lower() in ("sans", "without") and mine.negative.lower() in ("not", "pas") and
                any(t.raw.lower() in ("sans", "without", "nothing") for t in said.tokens))
    if not mine.negative and not other.negative:
        return False
    if mine.negative:
        return not any(t.raw.lower() in ("closed", "silent", "banned") or "," in t.gap and t.raw.lower() in ("who", "which") for t in main.tokens)
    if other.negative.lower() in ("sans", "without", "interdit", "interdite", "forbidden", "prohibited") and (said.numbers or mine.direction):
        return False
    if any(t.raw.lower() in ("whether", "although", "though", "pourquoi") or t.ends and other.negative.lower() != "pas" or ";" in t.gap for t in main.tokens):
        return False
    for i, t in enumerate(main.tokens):
        if t.key in ("but", "while", "whereas", "mais"):
            return any(x.denies for x in main.tokens[i:]) and any(x.key in said.keys for x in main.tokens[i:] if x.kind != "stop")
    return True


def reversed_comparison(said: Sentence, main: Sentence) -> bool:
    a, b = _signals(said).comparison, _signals(main).comparison
    return a >= 0 and b >= 0 and _order(said, a, main, b) == -1


def relation_change(said: Sentence, main: Sentence) -> tuple[str, str] | None:
    if len(said.tokens) == len(main.tokens) and len(said.keys) >= 3:
        a, b = said.tokens[0], main.tokens[0]
        if a.kind == b.kind == "word" and a.capital and b.capital and a.key != b.key and all(
                x.key == y.key for x, y in zip(said.tokens[1:], main.tokens[1:])):
            return a.raw, b.raw
    mine, other = _signals(said), _signals(main)
    temporal = ("before", "after", "avant", "apres")
    if abs(mine.direction) == abs(other.direction) == 1 and (mine.trend.lower() in temporal) == (other.trend.lower() in temporal):
        orientation = -1 if reversed_comparison(said, main) else 1
        if mine.direction != other.direction * orientation:
            return (
                (mine.trend, other.trend)
                if orientation == 1
                else ("comparison", "opposite order")
            )
    if mine.comparison >= 0 and said.tokens[mine.comparison].raw.lower() in ("than", "que"):
        # A comparison introduces a second argument. Do not infer one from a
        # matching adjective alone. Numeric bounds are checked by Item instead.
        tail = said.tokens[mine.comparison + 1:]
        if tail and tail[0].raw.lower() not in ("a", "an", "half", "twice", "ever", "expected") and tail[0].kind != "number":
            if any(t.kind == "word" for t in tail) and not any(t.key in main.keys for t in tail if t.kind == "word"):
                return mine.trend, "comparison target not found"
    if _negative_change(said, main, mine, other):
        return mine.negative or "affirmative", other.negative or "affirmative"
    if not mine.order or mine.negative:
        return None
    if not other.order and (other.cause >= 0 or any(t.raw.lower().startswith(("inconnu", "unknown", "ignore")) for t in main.tokens)):
        return said.tokens[mine.cause].raw, "cause not established"
    # With an implicit verb ('wind damaged the roof'), subject comes first.
    orientation = _order(said, mine.cause, main, other.cause)
    if orientation and orientation * (other.order or 1) != mine.order:
        return "cause and effect", "opposite order"
    if (
        not other.order
        and not orientation
        and said.tokens[mine.cause].raw.lower() != "because"
    ):
        return said.tokens[mine.cause].raw, "cause not established"
    return None
