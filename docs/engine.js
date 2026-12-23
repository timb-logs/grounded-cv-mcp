// Ranks job ads against a CV, then sorts the CV for one ad. Plain word matching: no model, no network.
// Every score can be traced back to a CV line and the sentence of the ad it answers.
(function (root) {
  "use strict";

  const STOP = new Set(
    (
      "a about above all also an and any are as at be been both but by can could do does each for from get had has have " +
      "how if in including into is it its least like may more most must new nice no not of on one or other our out over " +
      "own per plus shall should so some such than that the their them then there these they this those through to under up " +
      "us use using very was we well were what when where which who will with within would you your year month week day " +
      "years months weeks days during end take before after between " +
      "alors au aux avec avoir ce ces cet cette chez comme dans de des dont du elle en entre est et etc etre eu il ils je " +
      "la le les leur leurs lors mais mes moins mon ne nos notre nous ont ou par pas plus pour qu que qui sa sans se ses " +
      "seront sera si son sont sous sur ta te tes ton tous tout toute toutes tres tu un une vers vos votre vous serez " +
      "avez etes ans annee annees mois semaine semaines jour jours afin ainsi via"
    ).split(" "),
  );
  const SUFFIXES = (
    "issements issement ications ication ations ation itions ition ements ement ments ment iques ique ings ing ières iere " +
    "ieres iers ier euses euse eurs eur rices rice ees ee ers er ors or ies ied ed es ir ez ent ant ants ance ence ly al " +
    "aux s e y"
  )
    .split(" ")
    .sort((a, b) => b.length - a.length);
  // Words found in nearly every ad: they count, but not enough to match on their own.
  const WEAK = new Set(
    (
      "ability able activity experience experienced team work working role job position candidate company environment good " +
      "great strong excellent knowledge skill skills required requirement preferred profile mission missions daily help " +
      "need looking join people person level first full time part tool tools software solid proven run make take small " +
      "large clear weekly monthly yearly daily lead keep write create " +
      "aptitude capacite connaissance connaissances competence competences poste entreprise equipe equipes travail bon " +
      "bonne bonnes maitrise requis requise souhaite souhaitee profil candidat recherche recherchons environnement outil " +
      "outils logiciel logiciels sein participer assurer niveau temps premiere premier minimum"
    )
      .split(" ")
      .map(stem),
  );
  const ALIASES = {
    led: "lead", ran: "run", wrote: "write", written: "write", taught: "teach", built: "build", sold: "sell", held: "hold",
    kept: "keep", oversaw: "supervise", customers: "client", customer: "client", clients: "client",
  }; // prettier-ignore
  const HEADINGS =
    /^(?:(?:professional|work|relevant|other)\s+)?(?:experiences?|employment(?: history)?|education|training|skills|languages|projects|certifications?|volunteering|interests|hobbies|summary|profile)$|^(?:experiences?|parcours)(?:\s+professionnel(?:le)?s?)?$|^(?:formations?|diplomes?|competences|langues|projets|benevolat|loisirs|centres? d'interets?|profil|resume)(?:\s+\S+){0,2}$/;
  const ABOUT_OFFER = /\b(we offer|benefits|perks|salary|we are|founded|about us|nous offrons|avantages|salaire|remuneration|mutuelle|ticket restaurant|a propos)\b/;
  const EXPERIENCE = /experience|employment|parcours|volunteer|benevolat|project|projet/;
  const BULLET = /^\s*(?:[-*•●▪◦‣–·]|\d{1,2}[.)])\s+/;
  const YEAR = /\b(?:19|20)\d{2}\b/;

  function fold(text) {
    return text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[’‘]/g, "'").toLowerCase();
  }

  function stem(word) {
    for (const suffix of SUFFIXES) {
      if (word.endsWith(suffix) && word.length - suffix.length >= 4) {
        word = word.slice(0, -suffix.length);
        break;
      }
    }
    return word.length > 4 ? word.replace(/([bdfglmnprst])\1$/, "$1") : word;
  }

  /** [{key, start, end, weight}] for the words of `text` that carry meaning. */
  function terms(text) {
    const found = [];
    for (const match of text.matchAll(/[\p{L}\p{N}][\p{L}\p{N}\p{M}+#]*(?:\.[\p{L}]{2,})?/gu)) {
      const raw = match[0];
      const word = fold(raw);
      if (STOP.has(word) || /^\d/.test(word) || (word.length < 2 && !/^[CR]$/.test(raw))) continue;
      const key = Object.hasOwn(ALIASES, word) ? ALIASES[word] : stem(word);
      const before = text.slice(0, match.index).trimEnd();
      const opensSentence = before === "" || /[.!?:;•\-–|\n]$/.test(before);
      const isName = /[+#\p{Lu}]/u.test(raw.slice(1)) || (/^\p{Lu}/u.test(raw) && !opensSentence);
      found.push({ key, start: match.index, end: match.index + raw.length, weight: WEAK.has(key) ? 0.25 : isName ? 2 : 1 });
    }
    return found;
  }

  const isHeading = (line) => HEADINGS.test(fold(line).replace(/^#+\s*/, "").replace(/\s*:$/, "").trim());

  /** Accepts the Markdown of the examples and text copied out of a PDF. */
  function parseCv(text) {
    const entries = [];
    let section = "";
    let entry = null;
    let last = null;
    let blank = true;
    let bullets = 0; // In the current entry.
    const open = (heading) => {
      bullets = 0;
      entries.push((entry = { id: `e${entries.length + 1}`, section, heading, lines: [] }));
    };
    const add = (line) => {
      if (!entry) open(section || "CV");
      entry.lines.push((last = { text: line }));
    };
    for (const source of text.split(/\r?\n/)) {
      const line = source.trim();
      if (!line) {
        blank = true;
        continue;
      }
      if (isHeading(line) || /^##?\s/.test(line)) {
        section = line.replace(/^#+\s*/, "").replace(/\s*:$/, "");
        entry = last = null;
      } else if (/^###/.test(line)) {
        open(line.replace(/^#+\s*/, ""));
        last = null;
      } else if (BULLET.test(source)) {
        add(line.replace(BULLET, ""));
        bullets++;
      } else if (last && !blank && !YEAR.test(line) && /^[\p{Ll}\d(]/u.test(line)) {
        last.text += ` ${line}`; // A PDF breaks long bullets over several lines.
      } else if (YEAR.test(line) && line.length < 140 && !line.endsWith(".")) {
        // Title, employer and dates often take two or three lines: put them back together.
        if (entry && !blank && !bullets && entry.lines.length < 3 && !YEAR.test(entry.heading)) {
          entry.heading = [entry.heading, ...entry.lines.map((item) => item.text), line].join(" | ");
          entry.lines = [];
        } else open(line);
        last = null;
      } else if (section && line.length < 80 && !/[.;,]$/.test(line) && (blank || !entry) && !/,.*,/.test(line)) {
        open(line);
        last = null;
      } else {
        add(line);
      }
      blank = false;
    }
    return entries;
  }

  /** Ads are separated by a line of three dashes or more. The first line is the title. */
  function parseAds(text) {
    return text
      .split(/^\s*-{3,}\s*$/m)
      .map((block) => block.trim())
      .filter(Boolean)
      .map((block, index) => {
        const [first, ...rest] = block.split(/\r?\n/);
        return { id: `ad${index + 1}`, title: first.replace(/^#+\s*/, "").trim(), body: rest.join("\n").trim() };
      });
  }

  function sentences(ad) {
    const found = [];
    const body = ad.body.split(/\n/);
    // "Company, city. Contract." under the title is not something a CV can answer.
    if (body.length > 1 && body[0].length < 100 && !BULLET.test(body[0])) body.shift();
    for (const line of [ad.title, ...body]) {
      for (const part of line.replace(BULLET, "").split(/(?<=[.!?;])\s+(?=\p{Lu})/u)) {
        const text = part.trim();
        const list = terms(text);
        if (!list.some((term) => term.weight >= 1) || isHeading(text) || ABOUT_OFFER.test(fold(text))) continue;
        found.push({ text, terms: list, isTitle: found.length === 0 && line === ad.title });
      }
    }
    return found;
  }

  const unique = (list) => [...new Map(list.map((term) => [term.key, term])).values()];
  const total = (list) => list.reduce((sum, term) => sum + term.weight, 0);

  /** How well a CV line answers one sentence of the ad, from 0 to 1. */
  function overlap(line, sentence) {
    const keys = new Map(line.terms.map((term) => [term.key, term]));
    const shared = unique(sentence.terms).filter((term) => keys.has(term.key));
    const strongest = shared.map((term) => Math.max(term.weight, keys.get(term.key).weight));
    if (!shared.some((term) => term.weight >= 1)) return { strength: 0, keys: [] };
    const got = strongest.reduce((sum, weight) => sum + weight, 0);
    return { strength: Math.min(1, got / Math.max(2, total(unique(sentence.terms)) * 0.5)), keys: shared.map((term) => term.key) };
  }

  const list = (text) => (text || "").split(/[,;\n]/).map((item) => item.trim()).filter(Boolean);

  function mentions(text, phrase) {
    const escaped = fold(phrase).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return new RegExp(`(?<![\\p{L}\\p{N}])${escaped}(?![\\p{L}\\p{N}])`, "u").test(fold(text));
  }

  /** Scores one ad and sorts the CV for it. `criteria`: {places, wanted, excluded}, comma-separated. */
  function match(cv, ad, criteria = {}) {
    const asks = sentences(ad).map((sentence) => ({ ...sentence, strength: 0, answeredBy: null }));
    // Lines above the first heading are a name and contact details: shown, never matched.
    const hasSections = cv.some((entry) => entry.section);
    const entries = cv.map((entry) => {
      if (hasSections && !entry.section) return { ...entry, score: 0, lines: entry.lines.map((line) => ({ ...line, score: 0, keys: [] })) };
      const lines = entry.lines.map((line) => {
        const own = { text: line.text, terms: terms(line.text), score: 0, because: null, keys: [] };
        for (const ask of asks) {
          const { strength, keys } = overlap(own, ask);
          const value = strength * (ask.isTitle ? 0.8 : 1);
          if (value > own.score) Object.assign(own, { score: value, because: ask.text, keys });
          if (strength > ask.strength) Object.assign(ask, { strength, answeredBy: line.text });
        }
        return own;
      });
      const heading = { terms: terms(entry.heading) };
      for (const ask of asks) {
        const { strength } = overlap(heading, ask);
        if (strength > ask.strength) Object.assign(ask, { strength, answeredBy: entry.heading });
      }
      const ranked = lines.map((line) => line.score).sort((a, b) => b - a);
      return { ...entry, lines, score: (ranked[0] || 0) + 0.3 * (ranked[1] || 0) + 0.1 * (ranked[2] || 0) };
    });

    const base = asks.length ? Math.round((100 * asks.reduce((sum, ask) => sum + ask.strength, 0)) / asks.length) : 0;
    const whole = `${ad.title}\n${ad.body}`;
    const wanted = list(criteria.wanted).filter((item) => mentions(whole, item));
    const excluded = list(criteria.excluded).filter((item) => mentions(whole, item));
    const places = list(criteria.places);
    const place = places.find((item) => mentions(whole, item));
    const ruledOut = [
      ...excluded.map((item) => `the ad mentions “${item}”`),
      ...(places.length && !place ? [`none of your places: ${places.join(", ")}`] : []),
    ];
    return {
      ad,
      base,
      bonus: Math.min(15, wanted.length * 5),
      score: ruledOut.length ? 0 : Math.min(100, base + Math.min(15, wanted.length * 5)),
      ruledOut,
      wanted,
      place: place || null,
      asks: asks.map(({ text, strength, answeredBy }) => ({ text, strength, answeredBy })),
      entries,
    };
  }

  function rank(cv, ads, criteria) {
    return ads
      .map((ad) => match(cv, ad, criteria))
      .sort((a, b) => a.ruledOut.length - b.ruledOut.length || b.score - a.score || b.base - a.base);
  }

  /**
   * The sorted CV: best entries first in each section, nothing rewritten. Jobs keep their `perEntry` best lines;
   * education, skills and languages keep everything, because a missing language level would mislead.
   */
  function tailor(result, perEntry = 3) {
    const sections = [...new Set(result.entries.map((entry) => entry.section))];
    const canCut = (section) => EXPERIENCE.test(fold(section)) || sections.length === 1;
    return sections.map((section) => ({
      section,
      entries: result.entries
        .filter((entry) => entry.section === section)
        .map((entry) => {
          const order = [...entry.lines].sort((a, b) => b.score - a.score);
          const kept = canCut(section) ? order.filter((line) => line.score > 0).slice(0, perEntry) : order;
          return { ...entry, kept, cut: order.filter((line) => !kept.includes(line)) };
        })
        .sort((a, b) => b.score - a.score),
    }));
  }

  /** "fr", "en" or "" when unsure. */
  function language(text) {
    const words = fold(text).match(/[a-z']+/g) || [];
    const count = (sample) => words.filter((word) => sample.has(word)).length;
    const en = count(new Set("the and of to with for from in a you our".split(" ")));
    const fr = count(new Set("le la les des du de et avec pour une un vous nos en au aux".split(" ")));
    return en > fr * 1.5 ? "en" : fr > en * 1.5 ? "fr" : "";
  }

  const api = { parseCv, parseAds, terms, match, rank, tailor, language };
  if (typeof module !== "undefined") module.exports = api;
  else root.Engine = api;
})(globalThis);
