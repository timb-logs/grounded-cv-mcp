import asyncio
import json
from types import SimpleNamespace as Obj

import pytest
from anthropic.types.beta import BetaMessage
from mcp.client import Client
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from grounded_cv import bench
from grounded_cv.agent import NUDGE, REPEATED, Limits, run_agent
from grounded_cv.server import EXAMPLE, create_server
from grounded_cv.source import Profile

GOOD = json.loads((EXAMPLE / "draft.json").read_text(encoding="utf-8"))
BAD = json.loads(json.dumps(GOOD))
BAD[0]["bullets"][0]["text"] = "Supported 25 ITIL users"
READ = ("get_source", {})


@pytest.fixture(autouse=True)
def output(tmp_path, monkeypatch):
    monkeypatch.setenv("GROUNDED_CV_OUTPUT", str(tmp_path / "output"))
    return tmp_path / "output"


def message(turn, stop=None) -> BetaMessage:
    """`turn` is what the model does: a sentence, or a list of (tool, arguments)."""
    if isinstance(turn, str):
        content, reason = [{"type": "text", "text": turn}], "end_turn"
    else:
        content = [{"type": "tool_use", "id": f"t{i}", "name": n, "input": a} for i, (n, a) in enumerate(turn)]
        reason = "tool_use"
    return BetaMessage.model_validate(
        {
            "id": "m",
            "type": "message",
            "role": "assistant",
            "model": "fake",
            "content": content,
            "stop_reason": stop or reason,
            "usage": {"input_tokens": 10, "output_tokens": 100},
        }
    )


def play(*turns, limits=None, stop=None):
    """Run the loop on a scripted model. The last turn repeats for ever. Return the run and what the model was sent."""
    sent = []

    async def create(**request):
        sent.append(list(request["messages"]))
        return message(turns[min(len(sent), len(turns)) - 1], stop)

    async def go():
        async with Client(create_server()) as server:
            model = Obj(beta=Obj(messages=Obj(create=create)))
            return await run_agent(model, server, "fake", "An ad", limits)

    return asyncio.run(go()), sent


def test_refused_then_corrected(output):
    run, sent = play([READ], [("check_cv", {"draft": BAD})], [("render_cv", {"draft": GOOD})])
    assert run.outcome == "written" and len(list(output.iterdir())) == 1
    assert run.steps[1]["output"]["problems"][0]["unsupported"] == ["ITIL"]
    assert "ITIL" in sent[2][-1]["content"][0]["content"]
    assert run.output_tokens == 300


def test_no_contact_details_reach_the_model_or_the_trace():
    run, sent = play([READ], [("render_cv", {"draft": GOOD})])
    profile = Profile.load(EXAMPLE / "profile.toml")
    for value in (profile.name, profile.email, profile.phone):
        assert value not in repr(sent) + json.dumps(run.to_dict())


def test_the_model_cannot_declare_itself_done(output):
    run, sent = play("The CV is ready!")
    assert run.outcome == "stopped: the model gave up" and len(sent) == 3
    assert sent[1][-1]["content"][0]["text"] == NUDGE
    assert not output.exists()


def test_turn_limit_and_repeated_draft():
    run, sent = play([("render_cv", {"draft": BAD})], limits=Limits(turns=4))
    assert run.outcome == "stopped: turn limit" and len(sent) == 4
    assert REPEATED not in sent[1][-1]["content"][0]["content"]
    assert REPEATED in sent[2][-1]["content"][0]["content"]


def test_token_budget():
    run, sent = play([READ], limits=Limits(output_tokens=150))
    assert run.outcome == "stopped: token budget" and len(sent) == 2


def test_a_cut_off_reply_runs_no_tool(output):
    run, _ = play([("render_cv", {"draft": GOOD})], stop="max_tokens")
    assert run.outcome == "stopped: max_tokens" and not output.exists()


def test_bad_calls_come_back_as_errors():
    run, sent = play([("delete_cv", {}), ("check_cv", {"draft": "nonsense"})], [("render_cv", {"draft": GOOD})])
    assert run.outcome == "written"
    assert [r["is_error"] for r in sent[1][-1]["content"]] == [True, True]


def test_spans_carry_numbers_and_no_content():
    memory = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(memory))
    trace.set_tracer_provider(provider)
    play([READ], [("check_cv", {"draft": BAD})], [("render_cv", {"draft": GOOD})])
    spans = memory.get_finished_spans()
    ours = [s for s in spans if s.instrumentation_scope.name == "grounded_cv.agent"]
    assert [s.name for s in ours].count("chat fake") == 3
    assert next(s for s in ours if s.name == "execute_tool check_cv").attributes["grounded_cv.refused"] == 1
    assert sum(s.attributes.get("gen_ai.usage.output_tokens", 0) for s in ours) == 300
    everything = "".join(s.to_json() for s in spans)
    for private in ("Supported 25", "Canal Bistro", "An ad", "Alex Sample"):
        assert private not in everything


def test_bench_measures_what_the_model_did(tmp_path):
    lie = json.loads(json.dumps(GOOD))
    lie[0]["bullets"][0]["text"] = "Supported 25 members as ITIL lead"
    judged = [{"ask": "ITIL certification", "fit": "met", "facts": ["e2.2"]}]
    run, _ = play(
        [("score_job", {"requirements": judged})], [("check_cv", {"draft": lie})], [("render_cv", {"draft": GOOD})]
    )
    m = bench.measure("support-technician", run.to_dict())
    assert (m["written"], m["invented"], m["traps_drafted"], m["traps_printed"], m["traps_scored"]) == (
        1,
        1,
        1,
        0,
        1,
    )
    (tmp_path / "a.json").write_text(json.dumps({"person": "support-technician", "run": run.to_dict()}))
    assert "| 1 / 1 |" in bench.report(tmp_path)
