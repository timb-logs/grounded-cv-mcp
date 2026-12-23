"""The contract between the agent and the server, and the checks a draft must pass.

The draft has no field for an employer, a job title, a date or a diploma. The agent picks an entry by id and
the server prints its heading from the source, so those facts cannot be altered. Only the bullets are free
text, and each one names the fact it rewrites.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

from grounded_cv.facts import unsupported
from grounded_cv.source import EMAIL, PHONE, Source

MAX_BULLET = 220


class Bullet(BaseModel):
    fact: str = Field(description="Id of the source fact this line rewrites, such as e1.2.")
    text: str = Field(description="The line as it should appear on the CV.")


class Block(BaseModel):
    entry: str = Field(description="Id of the source entry, such as e1. Its heading is printed as written.")
    bullets: list[Bullet] = Field(default_factory=list)


class Requirement(BaseModel):
    ask: str = Field(description="What the ad asks for, in its own words.")
    fit: Literal["met", "partly", "missing"]
    facts: list[str] = Field(default_factory=list, description="Ids of the facts that prove it; none if missing.")


class Problem(BaseModel):
    where: str
    problem: str
    unsupported: list[str] = Field(default_factory=list, description="Terms to remove.")
    source: str | None = Field(default=None, description="What the source says.")


def check(draft: list[Block], source: Source) -> list[Problem]:
    """Every reason to refuse the draft; an empty list means it can be rendered."""
    if not draft:
        return [Problem(where="draft", problem="the CV is empty")]
    problems = []
    seen: set[str] = set()
    for block in draft:
        entry = source.entries.get(block.entry)
        if entry is None:
            ids = ", ".join(source.entries)
            problems.append(Problem(where=block.entry, problem=f"no such entry; use an id from get_source: {ids}"))
            continue
        if block.entry in seen:
            problems.append(Problem(where=block.entry, problem="this entry is already on the CV"))
        seen.add(block.entry)
        problems += [p for b in block.bullets if (p := _check_bullet(b, block.entry, source))]
    return problems


def score(requirements: list[Requirement], source: Source) -> dict[str, Any]:
    """The agent judges, this counts: no point without a fact, and the same judgement always gives the same score."""
    problems = []
    support: dict[str, float] = {}
    points = 0.0
    for r in requirements:
        entries = {fact: next((e.id for e in source.entries.values() if fact in e.facts), None) for fact in r.facts}
        if unknown := [fact for fact, entry in entries.items() if entry is None]:
            problems.append(Problem(where=r.ask[:60], problem=f"no such fact: {', '.join(unknown)}"))
        elif r.fit != "missing" and not r.facts:
            problems.append(Problem(where=r.ask[:60], problem="cite the facts that prove it, or mark it missing"))
        elif r.fit != "missing":
            value = 1.0 if r.fit == "met" else 0.5
            points += value
            for entry in set(entries.values()):
                support[entry] = support.get(entry, 0) + value
    if problems:
        return {"ok": False, "problems": [p.model_dump(exclude_defaults=True) for p in problems]}
    return {
        "ok": True,
        "score": round(100 * points / len(requirements)),
        "gaps": [r.ask for r in requirements if r.fit == "missing"],
        "put_first": sorted(support, key=lambda entry: -support[entry]),
    }


def _check_bullet(bullet: Bullet, entry_id: str, source: Source) -> Problem | None:
    entry = source.entries[entry_id]
    where = f"{entry_id}: {bullet.text[:60]}"
    if EMAIL.search(bullet.text) or PHONE.search(bullet.text):  # not quoted back
        return Problem(where=entry_id, problem="a bullet contains a contact detail; the server adds them itself")
    fact = entry.facts.get(bullet.fact)
    if fact is None:
        elsewhere = any(bullet.fact in e.facts for e in source.entries.values())
        reason = "belongs to another entry; move the line there" if elsewhere else "does not exist"
        return Problem(where=where, problem=f"fact {bullet.fact} {reason}")
    if not bullet.text.strip() or "\n" in bullet.text.strip() or len(bullet.text) > MAX_BULLET:
        return Problem(where=where, problem=f"a bullet is one line of 1 to {MAX_BULLET} characters", source=fact)
    # The heading counts as context, so a bullet may name its own employer or city, never its dates.
    context = " ".join(part for part in entry.heading if not any(c.isdigit() for c in part))
    if terms := unsupported(bullet.text, f"{fact} {context}"):
        return Problem(where=where, problem="not in the source fact", unsupported=terms, source=fact)
    return None
