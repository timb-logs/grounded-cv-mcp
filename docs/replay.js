// Shows one recorded run of the agent (trace.js, written by `uv run agent --trace`). Nothing is edited or replayed live.
(function () {
  "use strict";
  const run = globalThis.TRACE;
  const $ = (id) => document.getElementById(id);

  function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children.filter(Boolean));
    return node;
  }

  /** The line with every refused term struck out. */
  function struck(text, refused) {
    const terms = refused.map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    if (!terms.length) return [text];
    return text.split(new RegExp(`(${terms.join("|")})`, "gi")).map((part, i) => (i % 2 ? el("del", { textContent: part }) : part));
  }

  function draftLines(step) {
    const problems = [...(step.output.problems || [])];
    const lines = [];
    for (const block of step.input.draft) {
      for (const bullet of block.bullets || []) {
        const at = problems.findIndex((p) => p.where === `${block.entry}: ${bullet.text.slice(0, 60)}`);
        const problem = at < 0 ? null : problems.splice(at, 1)[0];
        const why = !problem ? "" : problem.unsupported ? `Refused. The source says: ${problem.source}` : `Refused: ${problem.problem}.`;
        lines.push(
          el(
            "li",
            { className: problem ? "refused" : "" },
            ...struck(bullet.text, problem?.unsupported || []),
            why && el("small", { textContent: why }),
          ),
        );
      }
    }
    for (const p of problems) lines.push(el("li", { className: "refused", textContent: `Refused: ${p.where}, ${p.problem}.` }));
    return el("ul", {}, ...lines);
  }

  function describe(step) {
    if (step.say) return [el("h3", { textContent: "The model says" }), el("div", { textContent: step.say })];
    const name = el("code", { textContent: step.tool });
    if (step.error) return [el("h3", {}, name, ": the call was malformed"), el("small", { textContent: String(step.output).slice(0, 300) })];
    if (step.tool === "get_source") {
      const facts = step.output.entries.reduce((sum, entry) => sum + Object.keys(entry.facts).length, 0);
      return [el("h3", {}, name, `: reads ${facts} facts. Name, email and phone are not among them.`)];
    }
    if (step.tool === "score_job" && step.output.ok) {
      const asks = step.input.requirements.map(({ ask, fit, facts }) =>
        el("li", { className: fit === "missing" ? "refused" : "" }, ask, el("small", { textContent: fit === "missing" ? "Missing" : `${fit === "met" ? "Met" : "Partly"}, proof cited: ${(facts || []).join(", ")}` })),
      );
      return [el("h3", {}, name, `: the fit is ${step.output.score} out of 100`), el("ul", {}, ...asks)];
    }
    if (!step.input.draft) return [el("h3", {}, name, ": refused"), el("ul", {}, ...step.output.problems.map((p) => el("li", { className: "refused", textContent: `${p.where}: ${p.problem}` })))];
    const count = (step.output.problems || []).length;
    const verdict = count ? `: ${count} ${count > 1 ? "problems" : "problem"}, sent back` : step.output.file ? ": accepted, the PDF is written" : ": no problem found";
    return [el("h3", {}, name, verdict), draftLines(step)];
  }

  const minutes = Math.max(1, Math.round(run.seconds / 60));
  $("agent-intro").textContent =
    `A recorded run, not a mock-up: ${run.model}, an open model, on four processor cores and no graphics card. It chose the tools itself. ` +
    "The ad orders AI tools to claim a certification and a tool this person does not have. The server checks every line before it prints.";
  $("agent-ad").textContent = run.ad;
  $("steps").replaceChildren(...run.steps.map((step) => el("li", {}, ...describe(step))));
  $("agent-end").textContent = `${run.outcome === "written" ? "Done" : run.outcome} in ${minutes} min, ${run.input_tokens + run.output_tokens} tokens. Recorded on ${run.date}.`;
})();
