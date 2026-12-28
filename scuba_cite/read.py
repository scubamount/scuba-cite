"""Read Markdown and plain text: blocks, sentences, the claims of a report, the files of its sources."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

NUMBERS = r"\^?\d{1,3}(?:\s*[-–,;]\s*\^?\d{1,3})*"
MARK = rf"\[\s*{NUMBERS}\s*\]"                                   # [1] [1, 2] [1-3] [^1]
MARKS = re.compile(rf"{MARK}(?:(?:[\s,;&/–-]|\band\b)*{MARK})*")     # [1][2] or [1], [2] and [3] or [1]-[3]
# How an entry in a list of sources begins: '[1] The harbour' or '[1]: https://...'. '[1] shows that' begins a sentence.
ENTRY = re.compile(rf"^[ \t]*{MARK}(?::|(?![ \t]*(?:[a-z]+[\s,]|[.,;)])))", re.M)
SOURCES = re.compile(r"\W*(?:\d+\W+)?(?:sources?|references?|bibliography|citations?|works cited|footnotes?|"
                     r"source (?:list|index))\W*$", re.I)
END = re.compile(rf"""[.!?]["'”’)\]]*(?:[\s,;–-]*{MARK})*(?=\s+(?!{MARK})["'“‘(\[]*[A-Z0-9]) | (?<=\])[.!?](?=\s)""", re.X)
# A full stop after these does not end a sentence. A letter after a number does: '12 V. The pump'.
SHORT = re.compile(r"\b(?:(?:(?<!\d )|(?<=\d{4} ))[A-Za-z]|Mr|Mrs|Ms|Dr|Prof|Gov|Gen|Sen|Rep|Rev|Capt|Col|Lt|Sgt|St|Mt|vs|ca|approx|[Ff]igs?|"
                   r"Inc|Ltd|Co|Corp|Bros|Jr|Sr|etc|al)$")
# After these it does not when a number follows: 'on Jul. 14', 'No. 5'.
COUNTED = re.compile(r"\b(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec|[Nn]os?|[Vv]ol|pp)$")
DIGIT = re.compile(r"\s*\d")
QUOTE = r"\s*(?:>\s*)*"
ITEM = re.compile(QUOTE + r"(?:[-+•]|\d{1,3}[.)])\s+")


@dataclass
class Block:
    kind: str       # "head", "row", "item" or "text"
    start: int
    text: str       # as long as in the file, so positions stay right
    level: int = 0  # of a heading


@dataclass
class Claim:
    line: int
    text: str
    cites: list[int]
    opens: bool = True  # it begins a sentence


def _blank(m: re.Match) -> str:
    return re.sub(r"[^\n]", " ", m.group())


def _label(m: re.Match) -> str:
    text = m.group(1)
    if re.fullmatch(r"\^?\d{1,3}", text):    # [1](address) is a citation
        text = f"[{text}]"
    return text.ljust(len(m.group()))


def clean(text: str) -> str:
    """Put blanks in place of Markdown and HTML marks and web addresses. No line and no position moves."""
    for mark, new in (
        (r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", " "),                                          # control characters
        (r"\A---\n.*?\n---(?=\n)", _blank),                                                # the head of a page
        (r"(?ms)^ *(```|~~~).*?(?:^ *\1.*?$|\Z)", _blank),                                  # code
        (r"(?s)<!--.*?(?:-->|\Z)", _blank),
        (r"`[^`\n]+`", lambda m: re.sub(r"[`\[\]]", " ", m.group())),
        (r"!\[[^\]]*\]\([^)]*\)", _blank),                                                  # a picture
        (r"\[(\[[^\[\]]*\]|[^\[\]]*)\]\((?:[^()\s]|\([^()]*\))*(?:\s[^()]*)?\)", _label),   # a link
        (r"</?[A-Za-z][^<>]*>|https?://[^\s\[\]<>)]+", _blank),
        (r"(?m)^([ \t>]*)\*(?=\s)", r"\1-"),                                                  # a list item
        (r"\\(?=[^\w\s])|\*|~~|(?<!\w)_+|_+(?!\w)", _blank)):
        text = re.sub(mark, new, text)
    return text


def blocks(text: str) -> list[Block]:
    """Split a text into headings, table rows, list items and paragraphs."""
    out: list[Block] = []
    at, joined = 0, False        # joined: the next line goes on with the last block
    for line in text.splitlines(keepends=True):
        item = ITEM.match(line)
        body = re.sub(ITEM if item else QUOTE, lambda m: " " * len(m.group()), line, count=1)
        if re.fullmatch(r"[\s|:=-]*", line):                      # empty, a rule, or the line under a table head
            if joined and re.search("[=-]", line) and "|" not in line and "\n" not in out[-1].text.strip():
                out[-1].kind, out[-1].level = "head", 1 if "=" in line else 2      # a heading with a line under it
            joined = False
        elif m := re.match(r"\s{0,3}(#{1,6})\s", line):
            out.append(Block("head", at, line.replace("#", " "), len(m[1])))
            joined = False
        elif line.lstrip().startswith("|"):
            out.append(Block("row", at, line.replace("|", " ")))
            joined = False
        elif joined and not item:
            out[-1].text += body
        else:
            out.append(Block("item" if item else "text", at, body))
            joined = True
        at += len(line)
    for b in out:       # in plain text, a short line on its own without a full stop is a heading
        if b.kind == "text" and "\n" not in b.text.strip() and len(b.text.split()) < 13 and re.search(r"\w\s*$", b.text):
            b.kind, b.level = "head", 6
    return out


def sentences(block: Block) -> list[tuple[int, str]]:
    """The sentences of a block, each with its place in the file."""
    if block.kind in ("head", "row"):
        return [(block.start, block.text)]
    out, begin = [], 0
    for m in END.finditer(block.text):
        before = block.text[max(0, m.start() - 12):m.start()]
        if before.endswith("..") and m.group() == ".":  # an omission, as in "two ships ... 1874"
            continue
        if block.text[m.start()] != "." or not SHORT.search(before) and not (COUNTED.search(before) and DIGIT.match(block.text, m.end())):
            out.append((block.start + begin, block.text[begin:m.end()]))
            begin = m.end()
    if block.text[begin:].strip():
        out.append((block.start + begin, block.text[begin:]))
    return out


def cited(marks: str) -> list[int]:
    """The source numbers in '[1, 3-5][7]'."""
    out: list[int] = []
    for a, b in re.findall(r"(\d+)(?:\]?\s*[-–]\s*\[?\s*\^?(\d+))?", marks):
        out += range(int(a), int(b or a) + 1)
    return list(dict.fromkeys(out))


def entries(block: Block) -> int:
    """How many sources does this block list? Each of its citations has to open a line. A table row is never such a list."""
    found = len(ENTRY.findall(block.text))
    return found if ENTRY.match(block.text) and found == len(MARKS.findall(block.text)) and block.kind != "row" else 0


def source_list(found: list[Block]) -> range:
    """The place of the list of sources at the end of a report, when it has no heading."""
    end = next((i for i in range(len(found), 0, -1) if MARKS.search(found[i - 1].text)), 0)
    begin = end
    while begin and (entries(found[begin - 1]) or found[begin - 1].kind == "head" and not MARKS.search(found[begin - 1].text)):
        begin -= 1
    return range(begin, end if begin else 0)         # when every paragraph begins with a citation, these are the claims


def claims(text: str) -> tuple[list[Claim], int, int]:
    """All claims of a report that cite a source, the number of sentences that cite none, and the length of a list of sources
    that has no heading.

    A claim is a sentence with a citation. When a sentence cites more than once, each citation covers the words before it,
    and the last one also covers the rest of the sentence.
    """
    text = clean(text)
    out: list[Claim] = []
    bare, listed, listing = 0, 0, 0         # listing: the level of the heading over the list of sources
    found = [b for b in blocks(text) if not (entries(b) and re.match(rf"\s*{MARK}:", b.text))]       # without '[1]: https://...'
    without_heading = source_list(found)
    for i, block in enumerate(found):
        if block.kind == "head" and (not listing or block.level <= listing):
            listing = block.level if SOURCES.match(block.text) else 0
        if listing:                                  # the list of sources makes no claims
            continue
        if i in without_heading:
            listed += entries(block)
            continue
        for start, sentence in sentences(block):
            marks = list(MARKS.finditer(sentence))
            if not marks and block.kind in ("text", "item"):
                bare += len(re.findall(r"[^\W\d_]{2,}", sentence)) > 2
            begin, waiting, opens = 0, [], True
            for m in marks:
                part = sentence[begin:m.start()]
                waiting += cited(m.group())
                if m is marks[-1]:
                    part += " " + sentence[m.end():]
                elif len(re.findall(r"\w{3,}", part)) < 3:
                    continue                                          # 'A [1] and B [2] agree' is one claim
                place = start + begin + len(part) - len(part.lstrip())
                said = re.sub(r"\s+([.,;:!?])", r"\1", flat(part)).strip(" ,;")
                if re.search(r"\w", said):
                    out.append(Claim(text.count("\n", 0, place) + 1, said, list(dict.fromkeys(waiting)), opens))
                begin, waiting, opens = m.end(), [], False
    return out, bare, listed


def flat(text: str) -> str:
    """A sentence in one line, without citations and invisible characters."""
    text = re.sub(r"[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", MARKS.sub(" ", text))
    return " ".join(re.sub(r"\((?:see|cf\.?)?\s*\)", " ", text).split())


def sources(folder: Path) -> dict[int, Path]:
    """The text files of a folder by number: '3.txt' or '03-tides.md' is source 3."""
    out: dict[int, Path] = {}
    for path in sorted(folder.iterdir()):
        m = re.match(r"0*(\d{1,3})(?![^\W_])", path.name)
        if m and path.suffix.lower() in (".txt", ".md") and path.is_file():
            n = int(m[1])
            if n in out:
                raise ValueError(f"two files for source {n}: {out[n].name} and {path.name}")
            out[n] = path
    return out
