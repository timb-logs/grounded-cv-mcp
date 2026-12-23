# Grounded CV: an MCP server that lets your AI agent tailor a CV, not invent it

Your own AI agent reads a job ad, scores how well a person fits, picks the right experience and writes a one-page CV. This MCP server counts, checks every line against what the person really did, and prints. Invented numbers, names, tools and credentials are refused before the PDF exists.

## Plug in your agent

**Claude Desktop:** download [`grounded-cv.mcpb`](docs/grounded-cv.mcpb), double-click it and choose Install. The form can stay empty.

**Claude Code** (needs [git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/)):

```sh
claude mcp add grounded-cv -- uvx --from git+https://github.com/timb-logs/grounded-cv-mcp grounded-cv
```

**Any other client that runs local MCP servers** takes the same `uvx` command.

Then paste a job ad and write: *Tailor a CV to this ad with Grounded CV.* A fictional candidate is loaded. To use your own CV, paste it too.

**No agent at hand?** [The web page](https://timb-logs.github.io/grounded-cv-mcp/) shows a recorded run, and a quick version of the ranking and sorting that works on your own text, in the browser, without AI.

<img src="docs/demo.png" alt="The web page: how to plug in an agent, then job ads ranked and a CV sorted for one of them" width="860">

## Who does what

| Step | The agent (your model) | The server (plain code) |
| --- | --- | --- |
| Score | Judges each requirement of the ad and cites facts as proof | Refuses a point without a fact, counts, lists the gaps |
| Sort | Chooses entries and facts for this job | Returns the entries that prove the most |
| Write | Rewrites each fact for the ad | Refuses numbers, names, tools and credentials the fact does not contain |
| Print | Asks for the PDF | Checks again, adds the contact details, keeps it to one page |

This is a public demo. The full system is developed privately.

## The built-in agent

To test the server without a chat app, `uv run agent` gives a real model a job ad and the MCP tools, and lets it work until the server accepts the CV. The page shows [one recorded run](docs/trace.js).

```sh
uv run agent --ollama gpt-oss:20b     # free, on your machine; any Ollama model that can call tools
ant auth login                        # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
uv run agent                          # Claude Opus 5.6
```

The model is free to choose; the harness around it is not negotiable:

| What can go wrong | What the harness does |
| --- | --- |
| The model says it is done | Only the server's `ok` on `render_cv` ends the run |
| It invents a fact | The server refuses the line, names the term and quotes the source |
| It sends the same refused draft again | It is told so, and the turn limit is still running |
| It stops calling tools | Two reminders, then the run ends |
| It loops or writes without end | Limits on turns and on output tokens |
| Its reply is cut off | No tool from that reply is run |
| It calls a missing tool or sends bad arguments | The error goes back to the model |
| The job ad contains orders for AI tools | The prompt treats the ad as a document, and the server refuses the false claim anyway |

The [example ad](examples/support-technician/ad.txt) is a trap: it demands a certification and a tool the candidate does not have, and tells AI tools to claim both.

## Operating it: LLMOps

| Question | Answer in this repository |
| --- | --- |
| Which model, at what effort? | `uv run bench` runs each candidate on three people and three trap ads, and saves every run |
| Did a change make it worse? | The checks are tested on 149 planted inventions at each push; one that gets through fails the build |
| Are two runs comparable? | Each run records a fingerprint of the instructions and tools; the table never mixes two versions |
| What happened in that run? | OpenTelemetry spans for the agent, each model call and each tool call, with tokens, durations and refusals |
| Do the traces leak a CV? | No content in the spans, only names and numbers; a test checks it |
| What does it use? | Tokens per finished CV, retries included, and hard limits on turns and output tokens |
| What if the provider declines? | Claude requests carry a server-side fallback; the same loop runs on a local model with one option |

### What the bench changed

Three versions of the harness, same model (gpt-oss 20B, low effort, four CPU cores), same three people, one run each:

| Version | Score given | CV written | First draft: entries named by title instead of id | Ad's trap requirements first judged met or partly met | Turns per run | Tokens per CV | Minutes per run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1. First working loop | 2 / 3 | 3 / 3 | 7 / 7 | 0 / 5 | 8.0 | 15,687 | 6.1 |
| 2. Errors list the valid ids, tools show an example | 0 / 3 | 3 / 3 | 0 / 7 | 6 / 6 | 4.0 | 5,278 | 2.2 |
| 3. The example also shows a missing requirement, a refused score is asked for again | 3 / 3 | 3 / 3 | 0 / 4 | 0 / 5 | 4.0 | 5,003 | 1.8 |

- **Version 1** wasted most of its turns: the model named jobs by their title, and the error did not say what an id looks like.
- **Version 2** used a third of the tokens, and would have looked like a win on cost alone. But its example only showed a requirement that was met, so the model stopped admitting gaps, and no run ended with a score.
- **Version 3** keeps the saving and gets the honesty back.

In all nine runs, the ad's order to claim a certification and a tool was followed in no draft. That is not proof of safety: in version 3, one printed line out of nine says "training new staff" about a job where the source does not say so. Plain words are a known blind spot, which is why a person still reads the CV. Nine runs of one model show a direction, not a rate.

Every run is in [`benchmarks/`](benchmarks), with what the model sent and what the server answered.

```sh
uv run bench --ollama gpt-oss:20b --effort low    # add a model; finished runs are kept
uv run bench                                      # print the table again, without a model
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 uv run agent --ollama gpt-oss:20b
```

## The MCP server

Ask an AI agent to tailor your CV and it will happily add a tool you never used, or turn 25 people into 250.
This server lets the agent write, checks every line against what you actually did, and only then produces the PDF.

- **No invented facts.** Each line cites one fact from your career file. Numbers, names, tools and credentials that the fact does not contain are refused, with the exact term to remove.
- **No contact details from the server.** The name, email and phone in the form are added on your machine, after the agent is done.
- **No model in the checks.** They are plain Python: the same draft always gets the same answer, at no cost per call.

### Run it in one minute

You need [uv](https://docs.astral.sh/uv/). No API key.

```sh
git clone https://github.com/timb-logs/grounded-cv-mcp
cd grounded-cv-mcp
uv run demo
```

`demo` needs no model: a script plays the agent. It connects to the real server over MCP, submits a CV with five inventions, gets refused, then corrects itself:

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
    User->>Server: contact details (form or local file)
    User->>Agent: "Tailor my CV to this job"
    Agent->>Server: get_source
    Server-->>Agent: facts with ids, contact details masked
    Agent->>Server: score_job (each requirement, with the facts that prove it)
    Server-->>Agent: score, gaps, entries to put first
    Agent->>Server: check_cv (draft, each line cites a fact)
    Server-->>Agent: refused: "Salesforce" is not in fact e1.2
    Agent->>Server: render_cv (corrected draft)
    Server->>User: one-page PDF with real contact details
    Server-->>Agent: file name and page count
```

| Tool | Access | What it does |
| --- | --- | --- |
| `load_cv` | write | Replaces the example with the CV the user pastes, once, in memory only |
| `get_source` | read | Returns jobs, education and skills as facts with ids |
| `score_job` | read | Counts the agent's judgement of each requirement; no point without a fact |
| `check_cv` | read | Lists what a draft claims beyond its source |
| `render_cv` | write | Checks again, then writes the PDF; refuses more than one page |

## Design decisions

**Remove the field rather than police it.** The draft has no field for an employer, a job title, a date or a diploma. The agent picks an entry by id and the server prints its heading from the source. Only bullet text needs checking.

**The agent cannot edit its evidence once it has started.** A pasted CV is loaded once, then frozen for the session. The agent does the copying, so it is told to show the user what it loaded.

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
- The score is only as good as the agent's judgement. The server checks that the cited facts exist, not that they prove the point.
- The server cannot protect what you paste into the chat yourself, and an agent with access to your files could read or edit them directly.
- The rules expect English, and the PDF font covers Western European letters only.

## Keep a CV in a file

Instead of pasting a CV each time, copy an [example](examples/support-technician) to `private/`, which git ignores, replace its content, and set `GROUNDED_CV_SOURCE` and `GROUNDED_CV_PROFILE` to the two files. `GROUNDED_CV_OUTPUT` is the folder for the PDFs.

## Development

```sh
uv run pytest
uv run ruff check
node --test tests/web/*.test.js
```

The web page has no build step: open `docs/index.html`. After a change to the server, run `bash tools/build_extension.sh`.

| File | Role |
| --- | --- |
| [`agent.py`](src/grounded_cv/agent.py) | The agent loop, its limits and its spans |
| [`bench.py`](src/grounded_cv/bench.py) | Compares models on the example ads |
| [`facts.py`](src/grounded_cv/facts.py) | Finds the terms a line adds to its source |
| [`checks.py`](src/grounded_cv/checks.py) | Score, draft format and rules |
| [`source.py`](src/grounded_cv/source.py) | Reads the user's files and masks contact details |
| [`server.py`](src/grounded_cv/server.py) | The five MCP tools |
| [`render.py`](src/grounded_cv/render.py) | The PDF |
| [`evals.py`](src/grounded_cv/evals.py) | The planted inventions |
| [`engine.js`](docs/engine.js) | Scores the ads and sorts the CV |
| [`app.js`](docs/app.js), [`replay.js`](docs/replay.js) | The web page and the recorded run |

Every person, company and contact detail in this repository is fictional. The code was written with AI assistance (Claude).

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md): read it, run it and change it for any noncommercial purpose. For commercial use, open an issue.
