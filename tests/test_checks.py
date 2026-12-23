import pytest

from grounded_cv import evals
from grounded_cv.checks import Block, check
from grounded_cv.source import Profile, Source, SourceError

SOURCE, DRAFT = evals.load(evals.EXAMPLES / "support-technician")


def one(entry: str, fact: str, text: str):
    return check([Block(entry=entry, bullets=[{"fact": fact, "text": text}])], SOURCE)


def test_evals():
    refused, honest, results = evals.run()
    assert refused == 0 and honest > 20
    for name, (caught, total) in results.items():
        assert total > 0
        assert caught == (0 if name in evals.BLIND_SPOTS else total), name


def test_a_problem_tells_the_agent_what_to_fix():
    (problem,) = one("e1", "e1.3", "Trained 40 staff")
    assert problem.unsupported == ["40"] and problem.source.startswith("Trained 11")


def test_a_bullet_may_name_its_employer_but_not_reuse_its_dates():
    assert one("e1", "e1.3", "Trained 11 seasonal staff at Canal Bistro in Lyon") == []
    assert one("e1", "e1.3", "Trained 2017 staff")[0].unsupported == ["2017"]


@pytest.mark.parametrize(
    "entry, fact, text, reason",
    [
        ("e9", "e9.1", "Anything", "no such entry"),
        ("e1", "e1.9", "Anything", "does not exist"),
        ("e1", "e2.1", "Helped 25 members", "another entry"),
        ("e1", "e1.1", "Led a team\nof 8 waiters", "one line"),
        ("e1", "e1.1", " ", "one line"),
        ("e1", "e1.1", "Led a team of 8 waiters " * 20, "one line"),
    ],
)
def test_structure(entry, fact, text, reason):
    assert reason in one(entry, fact, text)[0].problem


def test_empty_and_repeated_entries():
    assert check([], SOURCE)
    assert "already" in check([Block(entry="e1"), Block(entry="e1")], SOURCE)[0].problem


@pytest.mark.parametrize("contact", ["someone@example.org", "+33 6 00 00 00 00"])
def test_contact_detail_is_refused_and_not_quoted(contact):
    (problem,) = one("e1", "e1.1", f"Led a team of 8 waiters {contact}")
    assert contact not in problem.model_dump_json()


def test_contact_details_are_masked_in_the_source(tmp_path):
    path = tmp_path / "source.md"
    path.write_text(
        "## Experience\n### Shop | Lyon | 2020\n- alex  SAMPLE, a@example.org, other@example.org, 06 00 00 00 00\n"
    )
    facts = Source.load(path, Profile("Alex Sample", "a@example.org", city="Lyon")).entries["e1"]
    assert facts.facts["e1.1"] == "<name>, <email>, <email>, <phone>"
    assert "Lyon" in facts.heading


@pytest.mark.parametrize("text", ["", "## Jobs\nfree text", "- orphan fact", "## Skills\n### A\n## Skills\n### B"])
def test_unreadable_source(text):
    with pytest.raises(SourceError):
        Source.parse(text)


def test_sections_with_the_same_initial_get_distinct_ids():
    source = Source.parse("## Experience\n### Shop\n## Education\n### School\n### College\n")
    assert list(source.entries) == ["e1", "ed1", "ed2"]
