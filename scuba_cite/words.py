"""Turn a sentence into words, numbers and names that can be compared."""
from __future__ import annotations

import html
import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass
from functools import cached_property
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Context, Decimal

# Words without content.
STOP = frozenset("""
a about above after again all almost along also although an and any approximately are around as at be because been before
being below between both but by can cannot celsius could did do does doing down during each either even every few fewer for
from further had has have having he her here hers him his how however i if in into is it its itself just lack lacked lacking
lacks least less many may me might more most much must my nearly neither no nobody none nor non not nothing now of off on once
only onto or other our out over own per roughly same she should since so some such than that the their them then there these
they this those through to too under until up upon us very was we were what when where whether which while who whom whose
vs why will with within without would x yet you your
au aux avec ce ces cette dans de des du elle elles en est et etaient etait ete etre il ils la le les leur leurs lui mais ne nous
ont ou par pas pour que qui sa se ses son sont sur un une vous
""".split())
# Words that only say who said it. Inside a name, as in United States, they count.
SAID = frozenset("""
article author authors cited data note noted notes paper report reported reports said say says show showed shown shows source
sources state stated states study
""".split())
NOT = frozenset("cannot lack lacked lacking lacks neither never no nobody non none nor not nothing without aucun aucune jamais pas sans".split())

SMALL = """zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen
eighteen nineteen""".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALE = {"dozen": 12, "hundred": 100, "thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}
LETTER = {"k": 10**3, "K": 10**3, "m": 10**6, "M": 10**6, "B": 10**9, "bn": 10**9}      # 10k, £5m, 3.5M, 7B
MONTHS = "January February March April May June July August September October November December".split()
_FR_MONTHS = dict(zip("janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre".split(), MONTHS))
_FR_COUNTS = {word: str(i) for i, word in enumerate("deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split(), 2)}
MONEY = {"$": "dollars", "€": "euros", "£": "pounds", "¥": "yen"}
PREFIX = {"": "", "n": "nano", "\u03bc": "micro", "m": "milli", "c": "centi", "d": "deci", "h": "hecto", "k": "kilo", "M": "mega",
          "G": "giga", "T": "tera"}
# The short form of a unit, its name, and the prefixes that it takes.
SHORT = {prefix + unit: PREFIX[prefix] + name for unit, name, *prefixes in map(str.split, """
m metres n \u03bc m c d k
g grams n \u03bc m k
l litres \u03bc m c d h
L litres \u03bc m c d h
s seconds n \u03bc m
V volts \u03bc m k M
A amperes \u03bc m k
W watts m k M G T
Wh watthours k M G T
J joules k M G T
cal calories k
Hz hertz k M G T
Pa pascals h k M
bar bars m
B bytes k M G T
bit bits k M G
""".strip().splitlines()) for prefix in ["", *prefixes]}
SHORT.update({"KB": "kilobytes", "ug": "micrograms", "mcg": "micrograms", "t": "tonnes", "lb": "pounds", "lbs": "pounds", "oz": "ounces",
              "ft": "feet", "yd": "yards", "mi": "miles", "ha": "hectares", "sec": "seconds", "min": "minutes", "h": "hours",
              "mph": "miles per hour", "dB": "decibels", "\u00b0C": "degrees celsius", "C": "degrees celsius",
              "\u00b0F": "degrees fahrenheit", "F": "degrees fahrenheit", "\u00b0": "degrees", **MONEY})
# How a report rounds a number: "about 11,000", "more than 300", "less than 5,000".
ROUND = {**dict.fromkeys("about almost approximately around nearly roughly some ~".split(), ROUND_HALF_UP),
         **dict.fromkeys("above least more over".split(), ROUND_FLOOR),
         **dict.fromkeys("below fewer less under".split(), ROUND_CEILING)}

# What makes a number of the text the end of a range. With '=' the number itself is part of the range.
LIMITS = {"more than": ">", "over": ">", "above": ">", "at least": ">=", "no fewer than": ">=", "no less than": ">=",
          "fewer than": "<", "less than": "<", "under": "<", "below": "<", "at most": "<=", "up to": "<=", "no more than": "<=",
          **{f"{word} than": ">" for word in "bigger deeper faster greater heavier higher larger later longer older taller wider".split()},
          **{f"{word} than": "<" for word in "earlier lighter lower shorter slower smaller younger".split()}}

# Forms of one word that no rule about endings brings together. The first one stands for all.
FORMS = {form: group.split()[0] for group in """
bad worse worst|begin began begun start started starts starting|break broke broken|bring brought|build built|buy bought
hour heure heures|day jour jours|month mois|year ans annee annees|week semaine semaines|foot pied pieds|inch pouce pouces|pound livre livres
land ground|shore coast|city town|village hamlet|railway railroad|street road|car automobile|begin commence commenced
north northern|south southern|east eastern|west western|top upper upstairs|bottom downstairs|near nearby|midday noon
catch caught|child children|choose chose chosen|come came|die died dies dying dead death deaths|draw drew drawn
drive drove driven|feed fed|find found|foot feet|get got|give gave given|go went gone|good better best|hang hung|hold held
keep kept|large big bigger biggest|lead led|leave left|light lit|lose lost|make made|man men|meet met|pay paid|person people
ring rang rung|run ran|see saw seen|sell sold|send sent|sink sank sunk|speak spoke spoken|spend spent|stand stood
swim swam swum|take took taken|teach taught|think thought|throw threw thrown|wear wore worn|win won|woman women
write wrote written|rise rose risen grow grew grown grows growing increase increased increases increasing climbed climb
fall fell fallen drop dropped drops decline declined declines decrease decreased decreases shrink shrank shrunk
""".replace("\n", "|").split("|") if group for form in group.split()}
# British and American spelling first, then plural, then other endings.
ENDINGS = [(re.compile(old), new) for old, new in (
    ("our", "or"), (r"tre(?=s?$)", "ter"), (r"(?<=[iy])s(?=(?:e[sd]?|ing|ation)$)", "z"), (r"(?<=[^s])s$", ""),
    (r"ied?$", "y"), *[(r"^(\w*[aeiouy]\w+?)(?:(?<!e)ed|ing|ment|ion|ly|er|est)$", r"\1")] * 3,
    (r"^(\w*[aeiouy]\w+)e$", r"\1"), (r"(\w)\1$", r"\1"))]


def stem(word: str) -> str:
    """Bring the forms of a word together: 'ships' and 'ship', 'measured' and 'measure', 'harbour' and 'harbor'."""
    word = FORMS.get(word, word)
    for old, new in ENDINGS if len(word) < 40 else ():
        word = old.sub(new, word)
    return word


OPPOSITE: dict[str, set[str]] = {}
for _pair in """rise/fall first/last north/south east/west old/young old/new high/low large/small long/short open/close begin/end
early/late buy/sell win/lose best/worst always/never approve/reject accept/reject allow/forbid allow/ban permit/forbid include/exclude
support/oppose pass/fail pass/reject succeed/fail positive/negative possible/impossible legal/illegal safe/dangerous safe/unsafe stable/unstable
strong/weak fast/slow hot/cold warm/cold heavy/light deep/shallow thick/thin wide/narrow cheap/expensive import/export gain/loss profit/loss
add/remove enable/disable majority/minority maximum/minimum""".split():
    _a, _b = map(stem, _pair.split("/"))
    OPPOSITE.setdefault(_a, set()).add(_b)
    OPPOSITE.setdefault(_b, set()).add(_a)
UNITS = {stem(name.split()[0]) for name in SHORT.values()} | {stem(w) for w in """
percent percentage inch acre gallon knot day week month year franc crown rupee yuan ruble peso am pm""".split()}
# Small words that say how much or when. Next to the same word, 'more' for 'fewer' or 'all' for 'most' turns a claim around.
COMPARE = {word: (group, side) for group, line in enumerate("""more over above/fewer less under below
after since/before until
up/down
on/off
all every each/most/half/few/least
only
for/against""".splitlines()) for side, words in enumerate(line.split("/")) for word in words.split()}

_any = "|".join
_scales = _any(SCALE)
_SPREAD = re.compile(rf"(?<![\d.,])(?!(?:1\d|20)\d\d\b)(\d[\d.,]*)(?=\s*(?:to|and|or|-|–)\s*[$€£¥]?\d[\d.,]*\s*({_scales})\b)", re.I)
_NUMBER = re.compile(rf"""(?<![\w.,])(?:
    (?P<money>[$€£¥])?(?P<digits>\d[\d,]*(?:\.\d+)?)(?:(?P<letter>(?-i:[kKmMB]|bn))(?!\w))?
  | (?P<ten>{_any(TENS)})(?:[ -](?P<one>{_any(SMALL[1:10])}))? | (?P<small>{_any(SMALL)}) | an?(?=\ (?:{_scales})\b)
  )(?P<scales>(?:[ -](?:{_scales}))*)(?!\w)""", re.X | re.I)
# 12 F are degrees. 12 F-35 are not, and 'In 1904 A. Rey' has no amperes.
_unit = _any(rf"(?<!-){u}(?!-|\.\s?[A-Z])" if re.fullmatch("[A-Z]", u) else re.escape(u) for u in sorted(SHORT, key=len, reverse=True))
# 10s are seconds, the 1990s are not.
_SHORT = re.compile(rf"(?<=\d)(?!(?<=[12]\d\d0)s)[\s-]?(?:(square|cubic|sq\.?|cu\.?)\s)?({_unit})([23])?"
                    rf"(?:/({_unit}|[a-z]{{3,}})([23])?)?(?![\w'/])")
_month = _any([*MONTHS, "Sept", *(name[:3] for name in MONTHS)])
_DATE = re.compile(rf"\b({_month})\.? (\d\d?)(?:st|nd|rd|th)?\b(?![.:,]?\d)(?:,? (?=\d{{4}}\b))?")      # December 31, 2026
_TOKEN = re.compile(r"""
    (?:(?<![\w)\]])-)? (?:\d{1,3}(?:,\d{3})+(?!\d)(?:\.\d+)? | \d+(?:[.:]\d+)*) (?:(?:st|nd|rd|th|'?s)\b)?
  | [^\W\d_]+ (?:'[^\W\d_]+)*
  | ~""", re.X)
_PLAIN = re.compile(r"-?\d+(?:\.\d+)?")


@dataclass
class Token:
    raw: str
    key: str              # what is compared
    kind: str             # "word", "number" or "stop"
    first: bool = False   # it opens the sentence, so its capital letter says nothing
    gap: str = ""         # what stands between it and the word before it
    round: str = ""       # a value of ROUND
    turned: bool | None = False     # it follows a 'not'. None: it follows one, but not directly
    ends: bool = False              # a 'not' after it ends the sentence: 'Walking helped, standing did not.'

    @property
    def capital(self) -> bool:
        return self.raw != self.raw.lower()

    @property
    def denies(self) -> bool:
        return self.raw.lower() in NOT or self.raw.lower().endswith("n't")

    @cached_property
    def name(self) -> str:
        """A name is compared letter by letter, without a plural or possessive 's'."""
        low = self.raw.lower()
        return low if self.raw.isupper() else re.sub(r"'?s?'?$", "", low)


def _digits(m: re.Match) -> str:
    """Write a number in digits: 'sixty-one' is 61, '€1.2 million' is 1200000 euros, 'a dozen' is 12."""
    digits, letter, small = m["digits"], m["letter"], m["small"]
    if letter == "m" and not m["money"] or small and small.lower() == "one" and not m["scales"]:
        return m.group()          # 5m are metres, £5m are pounds. 'One' is rarely a number.
    before, money = (" ", " " + MONEY[m["money"]]) if m["money"] else ("", "")          # US$5 is US 5 dollars
    if digits and not letter and not m["scales"]:
        return before + digits + money
    if digits:
        value = Decimal(digits.replace(",", ""))
    elif m["ten"]:
        value = Decimal((TENS.index(m["ten"].lower()) + 2) * 10 + (SMALL.index(m["one"].lower()) if m["one"] else 0))
    else:
        value = Decimal(SMALL.index(small.lower()) if small else 1)
    value *= LETTER.get(letter, 1)
    for scale in re.findall(r"\w+", m["scales"].lower()):
        value *= SCALE[scale]
    # '1.2 million' is a rounded number, even when nobody says 'about'.
    rounded = value >= 10**6 and len(value.normalize().as_tuple().digits) > 1 and not (digits or "").endswith(".0")
    return f"{before}{'~' if rounded else ''}{value.normalize():f}{money}"


def _comma(m: re.Match) -> str:
    """3,5 is 3.5 and 1.234,56 is 1234.56, but 3,500 is 3500."""
    whole, part = m.groups()
    return m.group() if len(part) == 3 and whole.isdigit() and whole != "0" else f"{whole.replace('.', '')}.{part}"


def _measure(m: re.Match) -> str:
    """Write a unit in full: 'km2' is 'square kilometres' and 'mg/l' is 'milligrams per litre'."""
    def full(unit: str, power: str | None) -> str:
        return {"2": "square ", "s": "square ", "3": "cubic ", "c": "cubic "}.get((power or " ")[0], "") + SHORT.get(unit, unit)
    size, unit, power, per, of = m.groups()
    return f" {full(unit, size or power)}" + (f" per {full(per, of).rstrip('s')}" if per else "")


def _write_out(text: str) -> str:
    """Bring numbers, dates, units and signs to one form."""
    text = re.sub(r"(?<=\d)[\u00a0\u2009\u202f](?=\d{3}(?!\d))", ",", html.unescape(text))      # 1 200 000
    text = re.sub(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d+),(\d+)(?![\w.,]*\d)", _comma, text)
    text = re.sub(r"\bCO[2₂]", "carbon dioxide", re.sub(r"(?<=m)²", "2", re.sub(r"(?<=m)³", "3", text)))
    text = re.sub(r"\b(?:[A-Z]\.){2,}", lambda m: m.group().replace(".", ""), text)              # U.S.
    text = re.sub(r"(?i)\baccording to\b", "says", text)
    text = text.translate(str.maketrans({"’": "'", "‘": "'", "−": "-", "≈": "~", "²": None, "³": None}))
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    text = re.sub(r"\b(\d{4})-(0[1-9]|1[0-2])-([0-3]\d)\b", lambda m: f"{int(m[3])} {MONTHS[int(m[2]) - 1]} {m[1]}", text)
    text = _DATE.sub(r"\2 \1 ", text)
    text = re.sub(r"%|\bper cent\b", " percent", re.sub(r"\b[vV](?=\d)", "", text))
    text = _SHORT.sub(_measure, _NUMBER.sub(_digits, _SPREAD.sub(r"\1 \2", text)))
    text = re.sub(r"(?<=\d)\s?([ap])\.?m\b", r" \1m", text)
    text = re.sub(r"(?<=watt)[ -]hours?\b", "hours", re.sub(r"\b(?:Celsius|Fahrenheit)\b", lambda m: m.group().lower(), text))
    return re.sub(r"(?<=\b[kcdm]m)[23]\b|(?<=\bm)[23]\b", "", text)


def tokens(text: str, first: bool = True) -> list[Token]:
    text, end, about = _write_out(text), 0, ""
    out: list[Token] = []
    for m in _TOKEN.finditer(text):
        raw, gap = m.group(), text[end:m.start()]
        if len(raw) > 2 and raw[1] == "'" and raw[0].lower() in "ldnqsj":
            raw = raw[2:]
        low = raw.lower()
        opens = first and not out or bool(re.search(r"[:\"“(|]\s*$", gap))
        if raw == "~":
            about = ROUND["~"]
            continue
        end = m.end()
        if re.match(r"-?\d", raw):
            key = re.sub(r"(?<=\d)(?:st|nd|rd|th|')|,", "", low)
            key = re.sub(r"^(-?)0+(?=\d)", r"\1", re.sub(r"^(-?\d+)\.0+$", r"\1", key))
            mode = next((ROUND[t.raw.lower()] for t in reversed(out[-2:]) if t.raw.lower() in ROUND), about)
            out.append(Token(raw, key, "number", gap=gap, round=mode))
        elif low in _FR_COUNTS and not raw.isupper():
            out.append(Token(raw, _FR_COUNTS[low], "number", gap=gap))
        elif low == "one":
            out.append(Token(raw, "1", "number", gap=gap))
        elif len(raw) > 1 and raw.isupper():
            out.append(Token(raw, low, "word", opens, gap))
        elif low.split("'")[0] in STOP or low.endswith("n't") or low in SAID and (opens or raw == low) or \
                len(raw) < 3 and not (out and out[-1].kind == "number" and gap.isspace()):       # 'Nm' in '2 Nm' is a unit
            out.append(Token(raw, low, "stop", opens, gap))
        else:
            out.append(Token(raw, stem(re.sub(r"'s?$", "", low)), "word", opens, gap))
        about = ""
    _mark(out)
    return out


def _mark(toks: list[Token]) -> None:
    """Find the months, which have to be right like numbers, and the words after a 'not'."""
    for i, t in enumerate(toks):
        month = next((name for name in MONTHS if t.raw in (name, name[:3], name[:4])), "")
        beside = any(toks[j].kind == "number" for j in (i - 1, i + 1) if 0 <= j < len(toks))
        if not month and beside:
            month = _FR_MONTHS.get(t.raw.lower(), "")
        if month and (beside or t.raw == month and not t.first):
            toks[i] = Token(t.raw, month.lower(), "number", gap=t.gap)
        if t.denies:
            after = toks[i + 1:]
            after = after[bool(after) and after[0].raw == "longer":]          # 'no longer'
            if after and (after[0].raw in ("only", "just", "more", "less", "fewer", "least") or after[0].gap.startswith(".")):
                continue          # 'not only', 'no more than', 'No. 5'
            end = next((n for n, x in enumerate(after) if re.search("[:;]", x.gap)), 6)
            words = [x for x in after[:min(end, 6)] if x.kind != "stop"]
            for x in [x for x in toks[:i] if x.kind != "stop"][-1:] if not after else []:
                x.ends = True
            for x in words[:3]:
                x.turned = True if x is words[0] else None


def holds(numbers: Collection[str], n: Token) -> bool:
    """Is this number of the report among these numbers of a source?"""
    if n.key in numbers:
        return True
    if n.key.endswith("0s"):                    # the 1990s
        return any(len(k) == 4 and k.isdigit() and k[:3] == n.key[:-2] for k in numbers)
    if not n.round or not _PLAIN.fullmatch(n.key):
        return False
    want = Decimal(n.key)
    cut = Context(prec=len(want.normalize().as_tuple().digits), rounding=n.round)
    return any(cut.create_decimal(k) == want for k in numbers if _PLAIN.fullmatch(k))
