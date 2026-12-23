"""The two files the user writes: the career source (shown to the agent) and the contact profile (never shown)."""

import os
import re
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

from grounded_cv.facts import fold

EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,4}")
PHONE = re.compile(r"(?<![\w.])\+?\(?\d(?:[\s.()-]{0,2}\d){8,13}(?!\w)")


class SourceError(Exception):
    """The user's files need a fix. The message never quotes a contact detail."""


@dataclass(frozen=True)
class Profile:
    name: str
    email: str
    phone: str = ""
    city: str = ""

    @classmethod
    def load(cls, path: Path) -> "Profile":
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        if missing := [f for f in ("name", "email") if not data.get(f)]:
            raise SourceError(f"{path.name}: missing {', '.join(missing)}")
        return cls(**{f.name: str(data.get(f.name, "")) for f in fields(cls)})

    @classmethod
    def from_env(cls) -> "Profile | None":
        """The details typed in the extension's form, or None when it was left empty."""
        values = {f.name: os.environ.get(f"GROUNDED_CV_{f.name.upper()}", "").strip() for f in fields(cls)}
        if not values["name"]:
            return None
        if not values["email"]:
            raise SourceError("the form has a name but no email")
        return cls(**values)

    def mask(self, text: str) -> str:
        """Replace contact details with markers. The city stays: "Lyon" in a job line is not a leak."""
        for value, marker in ((self.email, "<email>"), (self.phone, "<phone>"), (self.name, "<name>")):
            if value:
                pattern = r"\s+".join(re.escape(part) for part in value.split())
                text = re.sub(rf"(?<!\w){pattern}(?!\w)", marker, text, flags=re.IGNORECASE)
        return PHONE.sub("<phone>", EMAIL.sub("<email>", text))


@dataclass(frozen=True)
class Entry:
    """A job, a course or a skill group, with its facts. `heading` is printed as the user wrote it."""

    id: str
    section: str
    heading: tuple[str, ...]
    facts: dict[str, str]


@dataclass(frozen=True)
class Source:
    entries: dict[str, Entry]

    @classmethod
    def parse(cls, markdown: str) -> "Source":
        entries: dict[str, Entry] = {}
        section, current = "", None
        prefixes: dict[str, str] = {}
        for number, line in enumerate(markdown.splitlines(), 1):
            line = line.strip()
            if line.startswith("## "):
                section, current = line[3:].strip(), None
                if section in prefixes or not (name := fold(section)):
                    raise SourceError(f"line {number}: each section needs its own name")
                # Shortest free prefix: "e" for Experience, then "ed" for Education.
                sizes = range(1, len(name) + 1)
                prefixes[section] = next((name[:n] for n in sizes if name[:n] not in prefixes.values()), name)
            elif line.startswith("### ") and section:
                position = 1 + sum(e.section == section for e in entries.values())
                heading = tuple(part.strip() for part in line[4:].split(" | "))
                current = Entry(f"{prefixes[section]}{position}", section, heading, {})
                entries[current.id] = current
            elif line.startswith("- ") and current:
                current.facts[f"{current.id}.{len(current.facts) + 1}"] = line[2:].strip()
            elif line and not line.startswith("# "):
                raise SourceError(f"line {number}: expected “## Section”, “### Heading” or “- fact”")
        if not entries:
            raise SourceError("the source has no entry")
        return cls(entries)

    @classmethod
    def load(cls, path: Path, profile: Profile) -> "Source":
        return cls.parse(profile.mask(path.read_text(encoding="utf-8")))
