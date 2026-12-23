const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const test = require("node:test");
const { language, match, parseAds, parseCv, rank, tailor } = require("../../docs/engine.js");
require("../../docs/examples.js");

const { people, ads } = globalThis.EXAMPLES;
const offers = parseAds(ads);
const cvs = people.map((person) => parseCv(person.cv));

test("each example ranks its own trade first", () => {
  const first = people.map((person, i) => rank(cvs[i], offers, person.criteria)[0].ad.title);
  assert.deepEqual(first, ["IT support technician", "Theatre sound technician", "Accounts payable officer"]);
});

test("the same CV opens with a different job depending on the ad", () => {
  const opening = (title) => {
    const ad = offers.find((offer) => offer.title === title);
    return tailor(match(cvs[0], ad))[0].entries[0].heading.split(" | ")[0];
  };
  assert.equal(opening("Digital inclusion adviser"), "Second Thread");
  assert.equal(opening("Restaurant operations manager"), "Canal Bistro");
});

test("sorting never loses, adds or rewrites a line", () => {
  for (const cv of cvs) {
    const before = cv.flatMap((entry) => entry.lines.map((line) => line.text)).sort();
    for (const ad of offers) {
      const after = tailor(match(cv, ad)).flatMap(({ entries }) =>
        entries.flatMap((entry) => [...entry.kept, ...entry.cut].map((line) => line.text)),
      );
      assert.deepEqual(after.sort(), before);
    }
  }
});

test("languages and education stay even when the ad ignores them", () => {
  for (const { section, entries } of tailor(match(cvs[0], offers[2]))) {
    if (section !== "Experience") assert.ok(entries.every((entry) => entry.cut.length === 0), section);
  }
});

test("criteria rule out, and say why", () => {
  const [ad] = parseAds("Clerk\nAcme, Paris. Night shifts.\n- Process invoices.");
  assert.deepEqual(match(cvs[2], ad, { excluded: "night shifts" }).ruledOut, ["the ad mentions “night shifts”"]);
  assert.deepEqual(match(cvs[2], ad, { places: "Tours" }).ruledOut, ["none of your places: Tours"]);
  assert.deepEqual(match(cvs[2], ad, { places: "paris" }).ruledOut, []);
  assert.deepEqual(match(cvs[2], ad, { places: "Par" }).ruledOut, ["none of your places: Par"]);
});

test("an unrelated ad scores zero", () => {
  const [ad] = parseAds("Pastry chef\n- Bake croissants before dawn.\n- Decorate wedding cakes.");
  for (const cv of cvs) assert.equal(match(cv, ad).score, 0);
});

test("reads a French CV copied from a PDF", () => {
  const cv = parseCv(readFileSync(`${__dirname}/cv-fr.txt`, "utf8"));
  assert.deepEqual(
    cv.map((entry) => [entry.section, entry.lines.length]),
    [["", 1], ["EXPÉRIENCES PROFESSIONNELLES", 3], ["EXPÉRIENCES PROFESSIONNELLES", 1], ["FORMATION", 0], ["COMPÉTENCES", 1], ["LANGUES", 0]],
  );
  assert.equal(cv[1].lines[0].text, "Rédaction de la newsletter mensuelle envoyée à 4 000 abonnés");
  const [ad] = parseAds("Chargé de communication\n- Animer les réseaux sociaux\n- Organiser des événements\n- Suivre le budget");
  assert.deepEqual(match(cv, ad).asks.map((ask) => ask.strength > 0), [true, true, true, false]);
});

test("reads an English CV with two-line headings and an ad written in prose", () => {
  const cv = parseCv(readFileSync(`${__dirname}/cv-en.txt`, "utf8"));
  const jobs = cv.filter((entry) => entry.section === "WORK EXPERIENCE");
  assert.deepEqual(jobs.map((entry) => entry.heading), ["Data Analyst | Bluebird Retail, Leeds | Jan 2021 – Present", "Shop Assistant | Corner Books, York | 2018 – 2020"]);
  const [ad] = parseAds(
    "Senior Data Analyst\n\nAbout us\nWe are a friendly company founded in 1999. You will build dashboards in Tableau and write SQL queries. " +
      "You will also present findings to managers. We offer a great salary and dental benefits.",
  );
  const result = match(cv, ad);
  assert.deepEqual(result.asks.map((ask) => ask.text), [
    "Senior Data Analyst",
    "You will build dashboards in Tableau and write SQL queries.",
    "You will also present findings to managers.",
  ]);
  assert.equal(tailor(result).find((part) => part.section === "WORK EXPERIENCE").entries[0].heading, jobs[0].heading);
});

test("odd input does not crash", () => {
  for (const text of ["", "\n\n", "---", "one line", "- a\n- b", "constructor __proto__ toString", "🎧 C++ C# .NET R"]) {
    const cv = parseCv(text);
    for (const ad of parseAds(text)) tailor(match(cv, ad, { places: "(", wanted: "[a", excluded: "*" }));
  }
});

test("tells French from English", () => {
  assert.equal(language(people[0].cv), "en");
  assert.equal(language("Gestion des stocks et de la caisse avec une équipe"), "fr");
});
