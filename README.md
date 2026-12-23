# Grounded CV: rank job ads, sort the CV, and stop the AI agent from lying

**[Try it in your browser](https://timb-logs.github.io/grounded-cv-mcp/)** with your own CV and job ads. Nothing to install, and what you paste stays in the page.

<img src="docs/demo.png" alt="Job ads ranked on the left, the CV sorted for the chosen ad in the middle, what the ad asks on the right" width="860">

| Step | What you see | Where |
| --- | --- | --- |
| 1. Score | Each ad gets a score from the CV and your criteria, with the points the CV does not answer | [web page](docs/engine.js) |
| 2. Sort | The most relevant experience moves up, and each line shows the sentence of the ad it answers | [web page](docs/engine.js) |
| 3. Write | An AI agent rewrites the lines; every invented fact is refused before the PDF exists | [MCP server](src/grounded_cv/server.py) |

Steps 1 and 2 compare words, with no AI model: free, instant and explainable, but blind to synonyms. This is a public demo. The full product, developed privately, also watches job boards every day and uses an AI agent for the judgement calls.

# The MCP server

Ask an AI agent to tailor your CV and it will happily add a tool you never used, or turn 25 people into 250.
This server lets the agent write, checks every line against what you actually did, and only then produces the PDF.

- **No invented facts.** Each line cites one fact from your career file. Numbers, names, tools and credentials that the fact does not contain are refused, with the exact term to remove.
- **No contact details in the model's context.** Your name, email and phone are added on your machine, after the agent is done.
- **No model inside.** The checks are plain Python: the same draft always gets the same answer, at no cost per call.

## Run it in one minute

You need [uv](https://docs.astral.sh/uv/). No API key.

```sh
git clone https://github.com/timb-logs/grounded-cv-mcp
cd grounded-cv-mcp
uv run demo
```

A scripted agent connects to the real server over MCP, submits a CV with five inventions, gets refused, then corrects itself:

```text
2. It submits a CV with inventions
   refused  e2: Supported 250 members with email and online forms
            not in the source fact: 250
            source: Helped 25 members use email and complete online forms.
   refused  e1: Cut drinks losses by 18% in one year with a Salesforce dashb
            not in the source fact: Salesforce
            source: Rebuilt drinks stock tracking in Excel: losses down 18% in one year.
   ...
3. It submits the corrected CV
   written  output/cv-20261222-203937-718673.pdf (1 page)

4. Name, email or phone in what the agent received: 0
```

<img src="docs/cv.png" alt="The one-page CV written by the demo, for a fictional support technician" width="560">

## How it works

```mermaid
sequenceDiagram
    actor User
    participant Agent as AI agent
    participant Server as MCP server
    User->>Server: source.md and profile.toml (local files)
    User->>Agent: "Tailor my CV to this job"
    Agent->>Server: get_source
    Server-->>Agent: facts with ids, contact details masked
    Agent->>Server: check_cv (draft, each line cites a fact)
    Server-->>Agent: refused: "Salesforce" is not in fact e1.2
    Agent->>Server: render_cv (corrected draft)
    Server->>User: one-page PDF with real contact details
    Server-->>Agent: file name and page count
```

| Tool | Access | What it does |
| --- | --- | --- |
| `get_source` | read | Returns jobs, education and skills as facts with ids |
| `check_cv` | read | Lists what a draft claims beyond its source |
| `render_cv` | write | Checks again, then writes the PDF; refuses more than one page |

## Design decisions

**Remove the field rather than police it.** The draft has no field for an employer, a job title, a date or a diploma. The agent picks an entry by id and the server prints its heading from the source. Only bullet text needs checking.

**The agent cannot edit its own evidence.** There is no tool to change the source. If a true fact is missing, the user adds it to their file.

**Errors are written for the agent.** A refusal gives the line, the terms to remove and the original fact, which is what a model needs to fix it without guessing.

**The final tool trusts nothing.** `render_cv` repeats every check, so skipping `check_cv` gains nothing.

**Rules before a second model.** An AI judge would catch softer exaggerations, but it costs money per call and can be argued with. These rules cannot, and they show exactly why they refused.

## Does it catch inventions?

`uv run evals` plants inventions in the experience bullets of three fictional CVs and counts the refusals.

| Planted invention | Refused |
| --- | --- |
| Inflated number | 12 / 12 |
| Number in words | 15 / 15 |
| Count turned into a percentage | 12 / 12 |
| Made-up employer | 15 / 15 |
| Made-up employer, first word | 15 / 15 |
| Tool never used | 15 / 15 |
| Tool never used, lower case | 15 / 15 |
| Credential | 15 / 15 |
| Date | 15 / 15 |
| Achievement moved to another job | 20 / 20 |
| Soft claim in plain words (known blind spot) | 0 / 15 |
| True number, wrong meaning (known blind spot) | 0 / 12 |

Honest lines refused by mistake: 0 / 22.

Read this as a regression suite, not a benchmark: the inventions and the rules were written together, on small examples.

## Limits

- "Full budget responsibility" passes if you never had it: plain words are not checked. So does "11 awards" when the source says "11 staff". A person still has to read the CV.
- Lower-case tool names are caught only if they are in a short list in [`facts.py`](src/grounded_cv/facts.py).
- The server cannot protect what you paste into the chat yourself, and an agent with access to your files could read or edit them directly.
- The rules expect English, and the PDF font covers Western European letters only.

## Use it with your own agent

Copy an [example](examples/support-technician) to `private/`, which git ignores, and replace its content with yours. Then add the server to your client. For Claude Code:

```sh
claude mcp add grounded-cv \
  -e GROUNDED_CV_SOURCE="$PWD/private/source.md" \
  -e GROUNDED_CV_PROFILE="$PWD/private/profile.toml" \
  -e GROUNDED_CV_OUTPUT="$PWD/output" \
  -- uv run --directory "$PWD" grounded-cv
```

Any client that runs local MCP servers takes the same command and variables. Without them, the server uses the fictional support technician.

## Development

```sh
uv run pytest
uv run ruff check
node --test tests/web/*.test.js
```

The web page has no build step: open `docs/index.html`.

| File | Role |
| --- | --- |
| [`facts.py`](src/grounded_cv/facts.py) | Finds the terms a line adds to its source |
| [`checks.py`](src/grounded_cv/checks.py) | Draft format and rules |
| [`source.py`](src/grounded_cv/source.py) | Reads the user's files and masks contact details |
| [`server.py`](src/grounded_cv/server.py) | The three MCP tools |
| [`render.py`](src/grounded_cv/render.py) | The PDF |
| [`evals.py`](src/grounded_cv/evals.py) | The planted inventions |
| [`engine.js`](docs/engine.js) | Scores the ads and sorts the CV |
| [`app.js`](docs/app.js) | The web page |

Every person, company and contact detail in this repository is fictional. The code was written with AI assistance (Claude).

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md): read it, run it and change it for any noncommercial purpose. For commercial use, open an issue.
