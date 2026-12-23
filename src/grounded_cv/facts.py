"""Find what a rewritten line claims that its source does not say.

No model is involved: the same text always gets the same answer, and every refusal names the exact term.
"""

import re
import unicodedata

NUMBER = re.compile(r"(?<![\w.])(\d+(?:,\d{3})*(?:\.\d+)?)\s?(%|percent\b|[kKmM]\b)?")
WORD = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")
NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "dozen": 12, "dozens": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    "hundreds": 100, "thousand": 1000, "thousands": 1000, "million": 1_000_000, "millions": 1_000_000,
}  # fmt: skip
# Claims that matter even in lower case, where the capital-letter rule cannot help.
TOOLS = frozenset(
    "ableton airtable asana autocad aws azure docker excel figma git hubspot java javascript jira kubernetes "
    "linux notion photoshop postgresql powerpoint python quickbooks react salesforce sap sql tableau terraform "
    "typescript xero zendesk".split()
)
CREDENTIAL = re.compile(r"(?:certif|accredit|licen[cs]ed|diploma|degree|bachelor|master'?s|mba|phd|doctora)\w*$")
# A CV line opens with a verb, so any other capitalised first word is treated as a name.
IRREGULAR_VERBS = frozenset(
    "began bought brought built chose cut drew drove fed found gave grew held kept led made met oversaw put ran "
    "rebuilt sold sent set spoke taught took undertook won wrote".split()
)


def fold(text: str) -> str:
    """Lower case, no accents, straight apostrophes."""
    text = unicodedata.normalize("NFKD", text.replace("’", "'"))
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def words(text: str) -> set[str]:
    found = set()
    for match in WORD.finditer(fold(text)):
        found |= {match.group(), *re.split(r"['-]", match.group())}
    return found


def numbers(text: str) -> dict[tuple[float, str], str]:
    """{(value, unit): as written}. "3,200" and "3.2k" are the same number; "18" and "18%" are not."""
    found = {}
    for match in NUMBER.finditer(text):
        value, unit = float(match[1].replace(",", "")), (match[2] or "").lower()
        if unit in ("k", "m"):
            value, unit = value * (1_000 if unit == "k" else 1_000_000), ""
        found[value, "%" if unit else ""] = match.group().strip()
    for match in WORD.finditer(text):
        for part in match.group().split("-"):
            if part.lower() in NUMBER_WORDS:
                found[float(NUMBER_WORDS[part.lower()]), ""] = part
    return found


def unsupported(line: str, source: str) -> list[str]:
    """Numbers, names, tools and credentials in `line` that `source` does not contain, in reading order."""
    known_words, known_numbers = words(source), numbers(source)
    found = [written for key, written in numbers(line).items() if key not in known_numbers]

    for match in WORD.finditer(line):
        word = match.group()
        parts = [p for p in re.split(r"['-]", fold(word)) if p and p != "s"]
        if fold(word) in known_words or all(p in known_words for p in parts):
            continue
        before = line[: match.start()].rstrip()
        opens_sentence = not before or before[-1] in ".!?"
        is_verb = parts[0].endswith("ed") or parts[0] in IRREGULAR_VERBS
        is_name = word[0].isupper() and not (opens_sentence and is_verb)
        is_claim = any(p in TOOLS or CREDENTIAL.match(p) for p in parts)
        is_mixed = any(c.isdigit() for c in word) and any(c.isalpha() for c in word) and not NUMBER.match(word)
        if (is_name or is_claim or is_mixed) and word.lower() not in NUMBER_WORDS:
            found.append(word)
    return sorted(dict.fromkeys(found), key=line.find)
