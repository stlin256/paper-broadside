// Identity keys are normalized; original observations remain available in versions.
function httpUrl(value) {
  try {
    const url = new URL(value);
    if (/^https?:$/.test(url.protocol) && !url.username && !url.password)
      return url;
  } catch {}
}

export function safeUrl(value) {
  if (typeof value === "string" && httpUrl(value)) return value.trim();
}

export function normalizeDoi(value) {
  if (typeof value !== "string") return;
  const id = value.trim().replace(/^doi:\s*/i, "");
  const url = httpUrl(id);
  let doi = id;
  if (url && ["doi.org", "dx.doi.org"].includes(url.hostname)) {
    try {
      doi = decodeURIComponent(url.pathname.slice(1));
    } catch {
      return;
    }
  }
  if (/^10\.\d{4,}\/\S+$/i.test(doi)) return doi.toLowerCase();
}

export function doiUrl(value) {
  const doi = normalizeDoi(value);
  if (!doi) return;
  const slash = doi.indexOf("/") + 1;
  try {
    const url =
      "https://doi.org/" +
      doi.slice(0, slash) +
      encodeURIComponent(doi.slice(slash));
    if (normalizeDoi(url) === doi) return url;
  } catch {}
}

export function arxivVersion(value) {
  if (typeof value !== "string") return;
  let id = value.trim().replace(/^arxiv:\s*/i, "");
  const url = httpUrl(id);
  if (
    url &&
    ["arxiv.org", "www.arxiv.org", "export.arxiv.org"].includes(url.hostname)
  )
    id = url.pathname.replace(/^\/(?:abs|pdf)\//i, "").replace(/\.pdf$/i, "");
  if (/^(?:\d{4}\.\d{4,5}|[a-z][\w.-]*\/\d{7})(?:v\d+)?$/i.test(id))
    return id.toLowerCase();
}

export function identities(p) {
  const doi = [
    ...new Set([normalizeDoi(p.doi), normalizeDoi(p.url)].filter(Boolean)),
  ];
  const arxiv = [
    ...new Set(
      [p.arxiv, p.url]
        .map(arxivVersion)
        .filter(Boolean)
        .map((id) => id.replace(/v\d+$/, "")),
    ),
  ];
  const url = safeUrl(p.url);
  return {
    doi,
    arxiv,
    url: url && !normalizeDoi(url) && !arxivVersion(url) ? [url] : [],
  };
}
