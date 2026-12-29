import { maxTextBytes } from "./attachments.mjs";

export async function readText(file, signal) {
  if (file.local) {
    if (file.local.size > maxTextBytes) throw new RangeError();
    return file.local.text();
  }
  const response = await fetch(file.snapshot || file.raw, {
    credentials: "omit",
    referrerPolicy: "no-referrer",
    signal,
  });
  if (!response.ok || !response.body) throw new Error("Unavailable");
  if (file.snapshot) return response.json();

  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > maxTextBytes) {
      await reader.cancel();
      throw new RangeError();
    }
    chunks.push(value);
  }
  return new Blob(chunks).text();
}

// Keep the language grammars out of the initial page and ordinary text previews.
export async function loadSyntax() {
  return import("./highlight.mjs").catch(() => undefined);
}

export async function renderMarkdown(text) {
  const { default: MarkdownIt } = await import("markdown-it");
  // Never run submitted HTML or request embedded images. Resolve links in the reader.
  const syntax = /(?:`{3,}|~{3,})\s*\w/.test(text) && (await loadSyntax());
  const md = new MarkdownIt({
    html: false,
    highlight: syntax?.highlight,
  }).disable("image");
  return md.render(text);
}

export async function parseTable(text, ext) {
  const { default: Papa } = await import("papaparse");
  const maxRows = 5001; // Header and 5000 data rows.
  const result = Papa.parse(text, {
    delimiter: ext === "tsv" ? "\t" : ",",
    skipEmptyLines: true,
    preview: maxRows + 1,
  });
  if (
    result.errors.length ||
    result.meta.truncated ||
    result.data.length > maxRows ||
    result.data.reduce((n, row) => n + row.length, 0) > 50000
  )
    return;
  return result.data;
}
