import {
  arxivFromDoi,
  arxivVersion,
  doiUrl,
  identities,
  normalizeDoi,
  publisherDois,
  safeUrl,
} from "./identity.mjs";

const missingTitle = "未提供标题";

function observation(p, source) {
  const record = {};
  for (const field of ["title", "year", "doi", "arxiv", "url", "authors"]) {
    const value = p[field];
    if (field === "authors") {
      if (
        Array.isArray(value) &&
        value.length &&
        value.every((a) => typeof a === "string")
      )
        record[field] = value;
    } else if (
      (typeof value === "string" && value.trim()) ||
      (field === "year" && Number.isFinite(value))
    ) {
      record[field] = value;
    }
  }
  const origin = p.source || p.from || source;
  if (typeof origin === "string" && origin) record.source = origin;
  return record;
}

// Determine whether the aggregate describes one component of leaf evidence.
// It can confirm a component but must not add an edge between its leaves.
function supportsLegacyComponent(anchor, keys) {
  const tagged = (ids) =>
    Object.entries(ids).flatMap(([kind, values]) =>
      values.map((key) => kind + ":" + key),
    );
  const byLeaf = keys.map(tagged);
  const members = new Map();
  byLeaf.forEach((ids, i) => {
    for (const id of ids) {
      if (!members.has(id)) members.set(id, []);
      members.get(id).push(i);
    }
  });
  const start = tagged(anchor).find((id) => members.has(id));
  if (!start) return false;
  const pending = [members.get(start)[0]];
  const visited = new Set(pending);
  for (let i = 0; i < pending.length; i++) {
    for (const key of byLeaf[pending[i]]) {
      for (const next of members.get(key) || []) {
        if (visited.has(next)) continue;
        visited.add(next);
        pending.push(next);
      }
      members.delete(key);
    }
  }
  return visited.size === keys.length;
}

// Old browser exports kept author and year on the aggregate, not its leaves.
function restoreLegacyMetadata(aggregate, leaves) {
  if (!aggregate || !leaves.length) return;
  const fields = ["year", "authors"].filter(
    (field) => aggregate[field] && !leaves.some((record) => record[field]),
  );
  if (!fields.length) return;

  const anchor = identities(aggregate);
  const keys = leaves.map(identities);
  const allKeys = [anchor, ...keys];
  const allDoi = new Set(allKeys.flatMap((ids) => ids.doi));
  const allArxiv = new Set(allKeys.flatMap((ids) => ids.arxiv));
  if (allArxiv.size > 1 || publisherDois(allDoi, allArxiv).size > 1) return;

  const hydrate = (record) =>
    observation({
      ...record,
      ...Object.fromEntries(fields.map((field) => [field, aggregate[field]])),
    });
  // An incomplete secondary ID is not a contradiction; transitive links count.
  if (supportsLegacyComponent(anchor, keys)) {
    const named = leaves.findIndex(
      (record) => record.title === aggregate.title,
    );
    const index = named < 0 ? 0 : named;
    leaves[index] = hydrate(leaves[index]);
    return;
  }

  // Only recover a title-based identity *inside* an identifier-free legacy
  // aggregate. Restore the existing title/year/authors key on its leaves;
  // never synthesize a title-only key or label the wrapper as a new source.
  if (
    !allKeys.every((ids) =>
      Object.values(ids).every((values) => !values.length),
    ) ||
    !aggregate.title ||
    (leaves.length > 1 &&
      (aggregate.title === missingTitle ||
        !aggregate.year ||
        !aggregate.authors?.length)) ||
    !leaves.every(
      (record) =>
        record.title?.toLowerCase() === aggregate.title.toLowerCase() &&
        (!record.year || String(record.year) === String(aggregate.year)) &&
        (!record.authors ||
          JSON.stringify(record.authors) === JSON.stringify(aggregate.authors)),
    )
  )
    return;
  for (let i = 0; i < leaves.length; i++) leaves[i] = hydrate(leaves[i]);
}

// Old exports contain nested aggregate rows; recover their leaf observations.
// Keep a legacy wrapper only when it is the sole carrier of an identity key.
function unpack(paper, source, selected) {
  const stack = [[paper, false]];
  const leaves = [],
    wrappers = [];
  const known = { doi: new Set(), arxiv: new Set(), url: new Set() };
  const seen = new Set();
  let legacyBrowser = false;
  while (stack.length) {
    const [p, nested] = stack.pop();
    if (!p || typeof p !== "object" || seen.has(p)) continue;
    seen.add(p);
    const record = observation(p, nested ? undefined : source);
    const versions = Array.isArray(p.versions)
      ? p.versions.filter((v) => v && typeof v === "object")
      : [];
    if (versions.length) {
      // An import envelope is not an independent source.
      if (record.source === "Paper Broadside") delete record.source;
      wrappers.push(record);
      for (let i = versions.length - 1; i >= 0; i--)
        stack.push([versions[i], true]);
    } else {
      legacyBrowser ||= nested && typeof p.from === "string";
      leaves.push(record);
    }
  }
  function remember(record) {
    let novel = false;
    for (const [kind, ids] of Object.entries(identities(record))) {
      for (const id of ids) {
        if (!known[kind].has(id)) novel = true;
        known[kind].add(id);
      }
    }
    return novel;
  }
  if (legacyBrowser) restoreLegacyMetadata(wrappers[0], leaves);
  for (const record of leaves) remember(record);
  // Preserve the outer legacy record when it is the only explicit link
  // between an aggregate identifier and the observations below it.
  for (const record of wrappers) if (remember(record)) leaves.push(record);
  return leaves.map((record) => ({ record, selected }));
}

const first = (versions, pick) => {
  for (const version of versions) {
    const value = pick(version);
    if (value) return value;
  }
};

export function mergeReports(reports, { library = false } = {}) {
  const rows = new Map();
  for (const r of reports) {
    const source =
      library && r.source !== "Paper Broadside"
        ? [r.source, r.id, r.query].filter(Boolean).join(" ")
        : r.source;
    for (const p of r.papers) {
      if (!p || typeof p !== "object") continue;
      for (const leaf of unpack(p, source, p.selected !== false)) {
        const key = JSON.stringify(leaf.record);
        if (rows.has(key)) rows.get(key).selected &&= leaf.selected;
        else rows.set(key, leaf);
      }
    }
  }
  const entries = [...rows.values()];
  const parent = entries.map((_, i) => i),
    size = entries.map(() => 1);
  const conflicts = entries.map(() => new Set());
  const indices = {
    doi: new Map(),
    arxiv: new Map(),
    url: new Map(),
    title: new Map(),
  };
  const meta = entries.map(({ record }, i) => {
    const ids = identities(record);
    if (publisherDois(ids.doi, ids.arxiv).size > 1) conflicts[i].add("doi");
    if (ids.arxiv.length > 1) conflicts[i].add("arxiv");
    // A single malformed observation cannot bridge its competing identifiers.
    if (!conflicts[i].size)
      for (const [kind, values] of Object.entries(ids)) {
        for (const value of values) {
          if (!indices[kind].has(value)) indices[kind].set(value, []);
          indices[kind].get(value).push(i);
        }
      }
    if (
      library &&
      !ids.doi.length &&
      !ids.arxiv.length &&
      !ids.url.length &&
      record.title &&
      record.title !== missingTitle &&
      record.year &&
      record.authors?.length
    ) {
      const key = JSON.stringify([
        record.title.toLowerCase(),
        String(record.year),
        record.authors,
      ]);
      if (!indices.title.has(key)) indices.title.set(key, []);
      indices.title.get(key).push(i);
    }
    return { doi: new Set(ids.doi), arxiv: new Set(ids.arxiv) };
  });

  function root(i) {
    while (i !== parent[i]) {
      parent[i] = parent[parent[i]];
      i = parent[i];
    }
    return i;
  }
  function join(a, b) {
    a = root(a);
    b = root(b);
    if (a === b) return;
    if (size[a] < size[b]) [a, b] = [b, a];
    parent[b] = a;
    size[a] += size[b];
    for (const kind of ["doi", "arxiv"])
      for (const id of meta[b][kind]) meta[a][kind].add(id);
  }
  function link(kind, check) {
    if (!check) {
      for (const members of indices[kind].values())
        for (let i = 1; i < members.length; i++) join(members[0], members[i]);
      return;
    }
    // Evaluate a whole component before joining any of its edges. Otherwise
    // a weak link visited first can arbitrarily assign an ambiguous record.
    const graph = new Map();
    for (const members of indices[kind].values()) {
      const roots = [...new Set(members.map(root))];
      if (roots.length < 2) continue;
      for (const i of roots) if (!graph.has(i)) graph.set(i, []);
      for (let i = 1; i < roots.length; i++) {
        graph.get(roots[0]).push(roots[i]);
        graph.get(roots[i]).push(roots[0]);
      }
    }
    const visited = new Set();
    for (const start of graph.keys()) {
      if (visited.has(start)) continue;
      const component = [start];
      visited.add(start);
      for (let i = 0; i < component.length; i++)
        for (const next of graph.get(component[i])) {
          if (visited.has(next)) continue;
          visited.add(next);
          component.push(next);
        }
      if (check(component)) {
        for (let i = 1; i < component.length; i++) join(start, component[i]);
      } else {
        for (const i of component) conflicts[i].add(kind);
      }
    }
  }
  function agrees(roots, kind) {
    let expected;
    for (const i of roots) {
      for (const id of meta[i][kind]) {
        if (expected && expected !== id) return false;
        expected = id;
      }
    }
    return true;
  }
  function agreesDoi(roots) {
    const allArxiv = new Set();
    const allDoi = new Set();
    for (const i of roots) {
      for (const id of meta[i].arxiv) allArxiv.add(id);
      for (const id of meta[i].doi) allDoi.add(id);
    }
    return publisherDois(allDoi, allArxiv).size <= 1;
  }
  // arXiv versions are the same work. A shared DOI must not collapse
  // different arXiv works; an ordinary URL is only a compatible bridge.
  link("arxiv");
  link("doi", (roots) => agrees(roots, "arxiv"));
  link("url", (roots) => agrees(roots, "arxiv") && agreesDoi(roots));
  link("title");

  const groups = new Map();
  entries.forEach((entry, i) => {
    const k = root(i);
    if (!groups.has(k))
      groups.set(k, { versions: [], selected: true, issues: new Set() });
    const group = groups.get(k);
    group.versions.push(entry.record);
    group.selected &&= entry.selected;
    for (const issue of conflicts[i]) group.issues.add(issue);
  });
  return [...groups].map(([i, { versions, selected, issues }]) => {
    const { doi: dois, arxiv: arxivs } = meta[i];
    const primaryDois = publisherDois(dois, arxivs);
    if (primaryDois.size > 1) issues.add("doi");
    if (arxivs.size > 1) issues.add("arxiv");
    const doi =
      first(versions, (p) => {
        const d = normalizeDoi(p.doi);
        return d && primaryDois.has(d) && p.doi;
      }) ||
      [...primaryDois][0] ||
      first(versions, (p) => normalizeDoi(p.doi) && p.doi) ||
      [...dois][0];
    const arxiv =
      first(versions, (p) => arxivVersion(p.arxiv) || arxivVersion(p.url)) ||
      first(versions, (p) => arxivFromDoi(p.doi) || arxivFromDoi(p.url)) ||
      [...arxivs][0];
    const url = first(versions, (p) => safeUrl(p.url));
    const sources = [...new Set(versions.map((p) => p.source).filter(Boolean))];
    return {
      title: first(versions, (p) => p.title) || missingTitle,
      year: first(versions, (p) => p.year),
      authors: first(versions, (p) => p.authors?.length && p.authors),
      doi: library ? normalizeDoi(doi) : doi,
      arxiv,
      url: library
        ? doiUrl(doi) || (arxiv && "https://arxiv.org/abs/" + arxiv) || url
        : url,
      ...(library ? { selected } : {}),
      sources,
      versions,
      needsIdentityCheck:
        issues.size > 0 || sources.every((s) => /^arXiv(?:$|\s)/i.test(s)),
      ...(issues.size ? { identityConflicts: [...issues].sort() } : {}),
    };
  });
}
