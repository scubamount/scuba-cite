"""Write unicode.blood: what Python knows about characters and HTML entities. Only needed for a new version of Unicode.

python3 blood/unicode.py > blood/unicode.blood
"""

import html
import html.entities
import sys
import unicodedata

ALL = [chr(n) for n in range(0x80, 0x110000)]


def ranges(test) -> list[int]:
    """First and last of each run of characters with this property, in one flat list."""
    out: list[int] = []
    for c in ALL:
        if test(c):
            if out and out[-1] == ord(c) - 1:
                out[-1] += 1
            else:
                out += [ord(c), ord(c)]
    return out


def table(name: str, what: str, numbers: list[int], kind: str = "u32") -> None:
    print(f"// {what}\npriv const {name}: [{kind}; {len(numbers)}] = [")
    line = "   "
    for n in numbers:
        if len(line) > 130:
            print(line)
            line = "   "
        line += f" {n},"
    print(f"{line}\n]\n")


def plain(c: str) -> str:
    return "".join(
        x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x)
    )


def main() -> None:
    print(
        f"namespace cite\n\n// Made by unicode.py from Python {sys.version.split()[0]} with Unicode {unicodedata.unidata_version}. Do not edit.\n"
    )
    digits = [ord(c) for c in ALL if c.isdecimal() and unicodedata.digit(c) == 0]
    assert ranges(str.isdecimal) == ranges(
        lambda c: any(0 <= ord(c) - n < 10 for n in digits)
    )
    table("DIGITS", "The zeros. The other nine digits follow each of them.", digits)
    table(
        "WORDS",
        "Letters and numbers, as in \\w. First and last of each run, as in all tables of runs.",
        ranges(str.isalnum),
    )
    lower = [
        (ord(c), ord(c.lower())) for c in ALL if len(c.lower()) == 1 and c.lower() != c
    ]
    assert [c for c in ALL if len(c.lower()) > 1] == ["\u0130"]
    table(
        "LOWER",
        "A character and its small letter. U+0130 has two and stands in the code.",
        [n for pair in lower for n in pair],
    )
    table("UPPER", "Runs of capital letters.", ranges(str.isupper))
    table(
        "SMALL",
        "Runs of letters that make a word not all capital.",
        ranges(lambda c: c.islower() or c.istitle() and not c.isupper()),
    )
    ignored = [
        c
        for c in ALL
        if ("A\u03a3" + c + "A").lower()[1] == "\u03c3"
        and ("A\u03a3" + c).lower()[1] == "\u03c2"
    ]
    table(
        "IGNORED",
        "Runs of characters that a sigma at the end of a word does not see.",
        ranges(set(ignored).__contains__),
    )
    table(
        "CASED",
        "Runs of the letters that it does see.",
        ranges(lambda c: ("A\u03a3" + c).lower()[1] == "\u03c3"),
    )
    table(
        "HIDDEN",
        "Runs of characters that repr() writes as a number.",
        ranges(lambda c: not c.isprintable()),
    )
    table(
        "ACCENTS",
        "Runs of accents and other marks that go with a letter.",
        ranges(unicodedata.combining),
    )
    parts = {
        ord(c): plain(c)
        for c in ALL
        if plain(c) not in ("", c) and not "\uac00" <= c <= "\ud7a3"
    }
    places, text = [0], ""
    for part in parts.values():
        text += part
        places.append(len(text))
    table(
        "PARTS",
        "Characters that fall into simpler ones (NFKD, without the marks).",
        list(parts),
    )
    table("PARTS_AT", "Where the simpler ones of each begin.", places)
    table("PARTS_TEXT", "The simpler ones.", [ord(c) for c in text])
    names = sorted(html.entities.html5)
    places = [0]
    for name in names:
        places.append(places[-1] + len(name))
    print(
        f'// The names of the HTML entities, one after the other.\npriv const ENTITIES: str = "{"".join(names)}"\n'
    )
    table("ENTITIES_AT", "Where each name begins.", places)
    table(
        "ENTITIES_TEXT",
        "One or two characters for each name, or 0.",
        [
            n
            for name in names
            for n in ([ord(c) for c in html.entities.html5[name]] + [0])[:2]
        ],
    )
    table(
        "NO_CHARACTER",
        "Runs of numbers that html.unescape() leaves out.",
        sorted(
            n
            for c in range(1, 0x110000)
            if not 0xD800 <= c < 0xE000 and html.unescape(f"&#{c};") == ""
            for n in (c, c)
        ),
    )


if __name__ == "__main__":
    main()
