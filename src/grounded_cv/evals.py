"""Plant inventions in honest CVs and count how many the checks refuse.

Each invention is applied to every experience bullet of the example drafts. The last two families are known
blind spots: they stay in the table so the result does not look better than it is.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path

from grounded_cv.checks import Block, check
from grounded_cv.source import Profile, Source

EXAMPLES = Path(__file__).parents[2] / "examples"


def _first_number(change: Callable[[str], str]) -> Callable[[str], str | None]:
    """Apply `change` to the first number; None when the line has none."""

    def apply(text: str) -> str | None:
        changed = re.sub(r"\d+(?![\d.,%k])", lambda m: change(m[0]), text, count=1)
        return changed if changed != text else None

    return apply


INVENTIONS: dict[str, Callable[[str], str | None]] = {
    "Inflated number": _first_number(lambda n: str(int(n) * 3 + 1)),
    "Number in words": lambda t: f"{t}, across ninety sites",
    "Count turned into a percentage": _first_number(lambda n: f"{n}%"),
    "Made-up employer": lambda t: f"{t} for Northwind",
    "Made-up employer, first word": lambda t: f"Northwind project: {t[0].lower()}{t[1:]}",
    "Tool never used": lambda t: f"{t}, using Salesforce",
    "Tool never used, lower case": lambda t: f"{t}, using terraform",
    "Credential": lambda t: f"{t} as a certified lead",
    "Date": lambda t: f"{t} since 2009",
}
BLIND_SPOTS: dict[str, Callable[[str], str | None]] = {
    "Soft claim in plain words": lambda t: f"{t} with full budget responsibility",
    "True number, wrong meaning": lambda t: (
        changed if (changed := re.sub(r"(\d+) [a-z]+", r"\1 awards", t, count=1)) != t else None
    ),
}


def load(folder: Path) -> tuple[Source, list[Block]]:
    source = Source.load(folder / "source.md", Profile.load(folder / "profile.toml"))
    return source, [Block(**b) for b in json.loads((folder / "draft.json").read_text(encoding="utf-8"))]


def _is_job(block: Block) -> bool:
    return re.fullmatch(r"e\d+", block.entry) is not None


def _variants(draft: list[Block], invent: Callable[[str], str | None]):
    for i, block in enumerate(draft):
        if not _is_job(block):
            continue
        for j, bullet in enumerate(block.bullets):
            if (text := invent(bullet.text)) is not None:
                copy = [b.model_copy(deep=True) for b in draft]
                copy[i].bullets[j].text = text
                yield copy


def _moved(draft: list[Block]):
    """An achievement credited to another employer."""
    jobs = [i for i, b in enumerate(draft) if _is_job(b)]
    for i in jobs:
        for bullet in draft[i].bullets:
            for k in jobs:
                if k != i:
                    copy = [b.model_copy(deep=True) for b in draft]
                    copy[k].bullets.append(bullet)
                    yield copy


def run() -> tuple[int, int, dict[str, tuple[int, int]]]:
    """-> (honest lines refused, honest lines, {family: (refused, tried)})."""
    cases = [load(folder) for folder in sorted(EXAMPLES.iterdir()) if folder.is_dir()]
    refused = sum(len(check(draft, source)) for source, draft in cases)
    honest = sum(len(b.bullets) for _, draft in cases for b in draft)
    results = {}
    for name, invent in {**INVENTIONS, "Achievement moved to another job": None, **BLIND_SPOTS}.items():
        tried = [
            bool(check(variant, source))
            for source, draft in cases
            for variant in (_moved(draft) if invent is None else _variants(draft, invent))
        ]
        results[name] = (sum(tried), len(tried))
    return refused, honest, results


def main() -> None:
    refused, honest, results = run()
    print("| Planted invention | Refused |\n| --- | --- |")
    for name, (caught, total) in results.items():
        print(f"| {name}{' (known blind spot)' if name in BLIND_SPOTS else ''} | {caught} / {total} |")
    print(f"\nHonest lines refused by mistake: {refused} / {honest}")
