"""The MCP server: two read tools and one write tool, over stdio.

Standard output carries the protocol, so nothing here prints.
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from grounded_cv.checks import Block, Requirement, check, score
from grounded_cv.render import render
from grounded_cv.source import Profile, Source, SourceError

EXAMPLE = Path(__file__).parents[2] / "examples" / "support-technician"
Draft = Annotated[list[Block], Field(description="The CV, in printing order.")]


def _path(variable: str, default: Path) -> Path:
    return Path(os.environ.get(variable) or default).expanduser()


def create_server() -> MCPServer:
    server = MCPServer("grounded-cv", title="Grounded CV", version="0.1.0", log_level="WARNING")

    def load() -> tuple[Source, Profile]:
        """Read on every call, so an edit to the source counts at once."""
        try:
            profile = Profile.load(_path("GROUNDED_CV_PROFILE", EXAMPLE / "profile.toml"))
            return Source.load(_path("GROUNDED_CV_SOURCE", EXAMPLE / "source.md"), profile), profile
        except SourceError as error:
            raise ToolError(f"The user's files need a fix: {error}") from None
        except (OSError, ValueError) as error:  # the original message could quote the profile
            raise ToolError(f"The user's files cannot be read ({type(error).__name__}).") from None

    def verdict(draft: list[Block], source: Source) -> dict[str, Any]:
        problems = check(draft, source)
        return {"ok": not problems, "problems": [p.model_dump(exclude_defaults=True) for p in problems]}

    @server.tool(
        annotations=ToolAnnotations(title="Read the career source", read_only_hint=True, open_world_hint=False)
    )
    def get_source() -> dict[str, Any]:
        """Return the user's career source: entries (jobs, education, skills) and their facts, each with an id.
        Contact details are replaced by markers. The source can only be changed by the user, in their own file."""
        source, _ = load()
        return {
            "entries": [
                {"id": e.id, "section": e.section, "heading": list(e.heading), "facts": e.facts}
                for e in source.entries.values()
            ]
        }

    @server.tool(annotations=ToolAnnotations(title="Score a job ad", read_only_hint=True, open_world_hint=False))
    def score_job(requirements: Annotated[list[Requirement], Field(min_length=1, max_length=30)]) -> dict[str, Any]:
        """Score how well the user fits a job ad. List each requirement of the ad with your judgement and the facts that
        prove it. A requirement counted as met or partly met without an existing fact is refused. Return the score out
        of 100, the gaps, and the entries to put first on the CV."""
        source, _ = load()
        return score(requirements, source)

    @server.tool(annotations=ToolAnnotations(title="Check a CV draft", read_only_hint=True, open_world_hint=False))
    def check_cv(draft: Draft) -> dict[str, Any]:
        """Compare each line of a CV draft with the source fact it cites. Return ok, or the list of problems:
        numbers, names, tools and credentials the fact does not contain, and facts placed under the wrong job."""
        source, _ = load()
        return verdict(draft, source)

    @server.tool(
        annotations=ToolAnnotations(
            title="Render the CV", read_only_hint=False, destructive_hint=False, open_world_hint=False
        )
    )
    def render_cv(draft: Draft) -> dict[str, Any]:
        """Check a CV draft, then write it as a one-page PDF on the user's computer with their contact details.
        A draft that fails a check or runs over one page is not written. Return the file name, not its content."""
        source, profile = load()
        result = verdict(draft, source)
        if not result["ok"]:
            return result
        pdf, pages = render(draft, source, profile)
        if pages > 1:
            return {
                "ok": False,
                "problems": [{"where": "draft", "problem": f"{pages} pages; the limit is one"}],
            }
        folder = _path("GROUNDED_CV_OUTPUT", Path("output"))
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"cv-{datetime.now():%Y%m%d-%H%M%S-%f}.pdf"
        target.write_bytes(pdf)
        return {"ok": True, "file": target.name, "pages": pages}

    return server


def main() -> None:
    create_server().run("stdio")
