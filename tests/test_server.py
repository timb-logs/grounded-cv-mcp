import asyncio
import json

import pytest
from mcp.client import Client
from pypdf import PdfReader

from grounded_cv import demo
from grounded_cv.server import EXAMPLE, create_server
from grounded_cv.source import Profile

DRAFT = json.loads((EXAMPLE / "draft.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def output(tmp_path, monkeypatch):
    monkeypatch.setenv("GROUNDED_CV_OUTPUT", str(tmp_path / "output"))
    return tmp_path / "output"


def call(tool: str, **arguments):
    async def run():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments)

    return asyncio.run(run())


def test_annotations():
    async def run():
        async with Client(create_server()) as client:
            return (await client.list_tools()).tools

    read_only = {t.name: t.annotations.read_only_hint for t in asyncio.run(run())}
    assert read_only == {
        "load_cv": False,
        "get_source": True,
        "score_job": True,
        "check_cv": True,
        "render_cv": False,
    }


def test_pdf_has_the_contact_details_and_the_reply_does_not(output):
    reply = call("render_cv", draft=DRAFT)
    assert reply.structured_content["ok"] and reply.structured_content["pages"] == 1
    (pdf,) = output.iterdir()
    text = PdfReader(pdf).pages[0].extract_text()
    profile = Profile.load(EXAMPLE / "profile.toml")
    for value in (profile.name, profile.email, profile.phone):
        assert value in text
        assert value not in reply.model_dump_json() + call("get_source").model_dump_json()
    assert "Canal Bistro" in text and "2017–2023" in text


def test_render_refuses_an_invention_without_check_first(output):
    draft = json.loads(json.dumps(DRAFT))
    draft[0]["bullets"][0]["text"] = "Supported 250 members"
    assert not call("render_cv", draft=draft).structured_content["ok"]
    assert not output.exists()


def test_two_pages_are_refused(output):
    draft = json.loads(json.dumps(DRAFT))
    draft[0]["bullets"] *= 40
    assert "limit is one" in call("render_cv", draft=draft).structured_content["problems"][0]["problem"]
    assert not output.exists()


def test_broken_profile_is_reported_without_its_content(tmp_path, monkeypatch):
    path = tmp_path / "profile.toml"
    path.write_text('name = "Alex Sample"\nemail = secret@example.org\n')
    monkeypatch.setenv("GROUNDED_CV_PROFILE", str(path))
    reply = call("get_source")
    assert reply.is_error and "secret" not in reply.model_dump_json()


def test_demo_over_stdio(tmp_path, capsys):
    asyncio.run(demo.play(tmp_path))
    printed = capsys.readouterr().out
    assert printed.count("refused  ") == 5 and "received: 0" in printed
    assert len(list(tmp_path.glob("*.pdf"))) == 1


def test_score_needs_facts():
    def ask(fit, *facts):
        return {"ask": f"{fit} {facts}", "fit": fit, "facts": list(facts)}

    good = call("score_job", requirements=[ask("met", "e2.2", "ed1.1"), ask("partly", "ed1.1"), ask("missing")])
    assert good.structured_content == {
        "ok": True,
        "score": 50,
        "gaps": ["missing ()"],
        "put_first": ["ed1", "e2"],
    }
    bad = call("score_job", requirements=[ask("met"), ask("met", "e9.9")]).structured_content
    assert not bad["ok"] and len(bad["problems"]) == 2
    assert call("score_job", requirements=[ask("excellent", "e2.2")]).is_error


OWN = """## Experience
### Acme | Welder | Leeds | 2019–2024
- Welded 40 frames a week. Call Sam Placeholder on +44 113 496 0000.
"""


def test_own_cv_and_form_details(output, monkeypatch):
    monkeypatch.setenv("GROUNDED_CV_NAME", "Sam Placeholder")
    monkeypatch.setenv("GROUNDED_CV_EMAIL", "sam@example.org")

    async def run():
        async with Client(create_server()) as client:
            broken = await client.call_tool("load_cv", {"markdown": "Acme, welder"})
            loaded = await client.call_tool("load_cv", {"markdown": OWN})
            again = await client.call_tool("load_cv", {"markdown": OWN.replace("40", "400")})
            source = await client.call_tool("get_source", {})
            draft = [{"entry": "e1", "bullets": [{"fact": "e1.1", "text": "Welded 40 frames a week"}]}]
            done = await client.call_tool("render_cv", {"draft": draft})
            return broken, loaded, again, source, done

    broken, loaded, again, source, done = asyncio.run(run())
    assert broken.is_error and again.is_error
    assert loaded.structured_content == {"ok": True, "entries": 1, "facts": 1, "note": ""}
    facts = source.model_dump_json()
    assert "40 frames" in facts and "Placeholder" not in facts and "496" not in facts
    assert done.structured_content["ok"]
    assert "Sam Placeholder" in PdfReader(next(output.iterdir())).pages[0].extract_text()


def test_a_pasted_cv_stays_in_its_session():
    assert "Canal Bistro" in call("get_source").model_dump_json()
