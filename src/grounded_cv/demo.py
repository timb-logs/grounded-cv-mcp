"""A scripted agent talks to the real server over MCP: it invents, gets refused, corrects, and gets a PDF.

No API key and no model: the point is what the server does whatever the agent writes.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import StdioServerParameters
from mcp.client import Client
from mcp.client.stdio import stdio_client

from grounded_cv.server import EXAMPLE
from grounded_cv.source import Profile

LIES = {  # honest line -> what an over-eager agent writes
    "e2.1": "Supported 250 members with email and online forms",
    "e1.2": "Cut drinks losses by 18% in one year with a Salesforce dashboard",
    "e1.3": "Trained 11 seasonal staff as a certified coach",
    "e1.1": "Managed 8 waiters for Northwind since 2009",
}
BOLD, RED, GREEN, OFF = ("\033[1m", "\033[31m", "\033[32m", "\033[0m") if sys.stdout.isatty() else ("",) * 4


async def play(output: Path) -> None:
    honest = json.loads((EXAMPLE / "draft.json").read_text(encoding="utf-8"))
    invented = json.loads(json.dumps(honest))
    for block in invented:
        for bullet in block["bullets"]:
            bullet["text"] = LIES.get(bullet["fact"], bullet["text"])
    # A job the agent did not have: the bullet is true, the employer is not.
    invented[1]["bullets"].append(invented[0]["bullets"].pop())

    replies = []
    env = {
        "GROUNDED_CV_SOURCE": str(EXAMPLE / "source.md"),
        "GROUNDED_CV_PROFILE": str(EXAMPLE / "profile.toml"),
        "GROUNDED_CV_OUTPUT": str(output),
    }
    command = StdioServerParameters(
        command=sys.executable,
        args=["-c", "from grounded_cv.server import main; main()"],
        env={**os.environ, **env},
    )
    async with Client(stdio_client(command)) as client:

        async def call(tool: str, **arguments) -> dict:
            reply = await client.call_tool(tool, arguments)
            replies.append(reply.model_dump_json())
            return reply.structured_content

        source = await call("get_source")
        print(f"{BOLD}1. The agent reads the source{OFF}: {len(source['entries'])} entries, no contact details\n")

        print(f"{BOLD}2. It submits a CV with inventions{OFF}")
        for p in (await call("render_cv", draft=invented))["problems"]:
            print(f"   {RED}refused{OFF}  {p['where']}")
            print(f"            {p['problem']}{': ' + ', '.join(p['unsupported']) if 'unsupported' in p else ''}")
            if "source" in p:
                print(f"            source: {p['source']}")

        print(f"\n{BOLD}3. It submits the corrected CV{OFF}")
        done = await call("render_cv", draft=honest)
        print(f"   {GREEN}written{OFF}  {output / done['file']} ({done['pages']} page)")

    profile = Profile.load(EXAMPLE / "profile.toml")
    leaks = [v for v in (profile.name, profile.email, profile.phone) if v in "".join(replies)]
    print(f"\n{BOLD}4. Name, email or phone in what the agent received{OFF}: {len(leaks)}")
    if leaks:
        raise SystemExit(1)


def main() -> None:
    asyncio.run(play(Path("output")))
