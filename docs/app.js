(function () {
  "use strict";
  const { parseCv, parseAds, terms, rank, tailor, language } = globalThis.Engine;
  const { people, ads } = globalThis.EXAMPLES;
  const $ = (id) => document.getElementById(id);
  const criteria = ["places", "wanted", "excluded"];
  let selected = null; // Id of the chosen ad; null means the best one.

  /** Builds an element. Text always goes through textContent: pasted text is never read as HTML. */
  function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children.filter((child) => child !== null));
    return node;
  }

  function highlighted(line) {
    const parts = [];
    let from = 0;
    for (const term of terms(line.text)) {
      if (!line.keys.includes(term.key)) continue;
      parts.push(line.text.slice(from, term.start), el("mark", { textContent: line.text.slice(term.start, term.end) }));
      from = term.end;
    }
    return [...parts, line.text.slice(from)];
  }

  function drawJobs(results, current) {
    $("jobs").replaceChildren(
      ...results.map((result) => {
        const out = result.ruledOut.length > 0;
        const button = el(
          "button",
          { type: "button", className: out ? "out" : "" },
          el("strong", { textContent: out ? "–" : result.score }),
          el(
            "span",
            {},
            el("b", { textContent: result.ad.title }),
            el("small", { textContent: out ? `Ruled out: ${result.ruledOut.join("; ")}` : result.ad.body.split("\n")[0].slice(0, 90) }),
          ),
        );
        button.setAttribute("aria-pressed", result === current);
        button.addEventListener("click", () => {
          selected = result.ad.id;
          draw();
          $("jobs").querySelector('[aria-pressed="true"]').focus({ preventScroll: true });
          if (matchMedia("(max-width: 720px)").matches) $("cv-title").scrollIntoView({ behavior: motion() ? "smooth" : "auto" });
        });
        return el("li", {}, button);
      }),
    );
  }

  const motion = () => !matchMedia("(prefers-reduced-motion: reduce)").matches;

  function drawPaper(result) {
    const before = new Map([...$("paper").querySelectorAll(".entry")].map((node) => [node.dataset.id, node.getBoundingClientRect().top]));
    const nodes = [];
    for (const { section, entries } of tailor(result)) {
      if (section) nodes.push(el("h3", { textContent: section }));
      for (const entry of entries) {
        const node = el("div", { className: "entry" });
        node.dataset.id = entry.id;
        if (entry.heading !== section && section) node.append(el("h4", { textContent: entry.heading }));
        const kept = entry.kept.map((line) =>
          el("li", {}, ...highlighted(line), line.because ? el("span", { className: "why", textContent: `Answers: ${line.because}` }) : null),
        );
        if (kept.length) node.append(el("ul", {}, ...kept));
        if (entry.cut.length) {
          const count = `${entry.cut.length} line${entry.cut.length > 1 ? "s" : ""} left out for this job`;
          node.append(el("details", {}, el("summary", { textContent: count }), el("ul", {}, ...entry.cut.map((line) => el("li", { textContent: line.text })))));
        }
        nodes.push(node);
      }
    }
    $("paper").replaceChildren(...nodes);
    if (!motion()) return;
    for (const node of $("paper").querySelectorAll(".entry")) {
      const shift = before.get(node.dataset.id) - node.getBoundingClientRect().top;
      if (shift) node.animate([{ transform: `translateY(${shift}px)` }, { transform: "none" }], { duration: 450, easing: "cubic-bezier(.2,.7,.2,1)" });
    }
  }

  function drawAsks(result) {
    const answered = result.asks.filter((ask) => ask.strength > 0).length;
    const bonus = result.bonus ? `, plus ${result.bonus} for ${result.wanted.map((item) => `“${item}”`).join(" and ")}` : "";
    $("sum").textContent = `The CV answers ${answered} of ${result.asks.length} points: ${result.base} out of 100${bonus}.`;
    $("asks").replaceChildren(
      ...[...result.asks]
        .sort((a, b) => a.strength - b.strength)
        .map((ask) =>
          el(
            "li",
            {},
            el("span", { className: ask.strength ? "" : "missing", textContent: ask.text }),
            el("small", {
              textContent: !ask.strength
                ? "Nothing in the CV"
                : `${ask.strength < 0.6 ? "Partly" : "Yes"}: ${ask.answeredBy}`,
            }),
          ),
        ),
    );
  }

  function draw() {
    const cv = parseCv($("cv").value);
    const offers = parseAds($("ads").value);
    const results = rank(cv, offers, Object.fromEntries(criteria.map((id) => [id, $(id).value])));
    const current = results.find((result) => result.ad.id === selected) || results[0];
    drawJobs(results, current);
    const spoken = language($("cv").value);
    const asked = current ? language(`${current.ad.title}\n${current.ad.body}`) : "";
    $("notice").textContent = !cv.length
      ? "Paste a CV to start."
      : !current
        ? "Paste at least one job ad."
        : spoken && asked && spoken !== asked
          ? "The CV and this ad are in different languages, so few words can match."
          : "";
    const ready = cv.length > 0 && Boolean(current);
    for (const id of ["paper", "asks", "sum"]) $(id).hidden = !ready;
    if (!ready) return;
    drawPaper(current);
    drawAsks(current);
  }

  function load(index) {
    $("cv").value = people[index].cv;
    if (!$("ads").value.trim()) $("ads").value = ads;
    for (const id of criteria) $(id).value = people[index].criteria[id];
    selected = null;
    draw();
  }

  $("person").append(
    ...people.map((person, index) => el("option", { value: index, textContent: person.name })),
    el("option", { value: "own", textContent: "My own CV" }),
  );
  function openInputs(open) {
    $("inputs").hidden = !open;
    $("own").setAttribute("aria-expanded", open);
    $("own").textContent = open ? "Hide the text boxes" : "Use my own CV and ads";
    if (open) {
      $("cv").focus();
      $("cv").select(); // Pasting replaces the example.
    }
  }
  $("own").addEventListener("click", () => openInputs($("inputs").hidden));
  $("person").addEventListener("change", ({ target }) => (target.value === "own" ? openInputs(true) : load(Number(target.value))));
  $("cv").addEventListener("input", () => {
    if ($("person").value !== "own") {
      $("person").value = "own";
      for (const id of criteria) $(id).value = ""; // The example's places would rule out everything.
    }
    draw();
  });
  $("ads").addEventListener("input", () => {
    selected = null;
    draw();
  });
  for (const id of criteria) $(id).addEventListener("input", draw);
  load(0);
})();
