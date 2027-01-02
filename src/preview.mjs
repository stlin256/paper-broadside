import {
  decodeTextBytes,
  maxTextBytes,
  resolveAttachmentLink,
} from "./attachments.mjs";
import { decorate } from "./record.mjs";

export async function readText(file, signal) {
  if (file.local) {
    if (file.local.size > maxTextBytes) throw new RangeError();
    const bytes = new Uint8Array(await file.local.arrayBuffer());
    return decodeTextBytes(bytes, { fatal: false });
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
  const combined = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    combined.set(chunk, offset);
    offset += chunk.length;
  }
  return decodeTextBytes(combined, { fatal: false });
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
  return decorate(md).render(text);
}

function publicHttps(href) {
  if (!/^https:\/\//i.test(href) || !URL.canParse(href)) return false;
  const url = new URL(href);
  return !url.username && !url.password;
}

const relativeFile = /^(?:\.\/)?evidence\//;
function recordAttachment(href, evidence) {
  if (!publicHttps(evidence?.materials)) return;
  const files = evidence.attachments ?? [];
  const target = resolveAttachmentLink(
    files,
    { url: evidence.materials },
    href,
  );
  const root = new URL("evidence/", evidence.materials);
  if (!target.href?.startsWith(root.href)) return;
  if (target.kind === "select") return { file: files[target.index].url };
  // A fragment unsupported by the in-page reader must not be dropped.
  // Preserve it on the original only if that file is uniquely registered.
  const [base, hash] = target.href.split("#");
  if (hash && files.filter((f) => f.url.split("#")[0] === base).length === 1)
    return { external: target.href };
}

export async function renderRecord(text, evidence) {
  const { default: MarkdownIt } = await import("markdown-it");
  const md = decorate(new MarkdownIt({ html: false }).disable("image"));
  md.validateLink = (href) => relativeFile.test(href) || publicHttps(href);
  md.renderer.rules.heading_open = () => "<h3>";
  md.renderer.rules.heading_close = () => "</h3>\n";
  // Bind only unambiguous references to files registered for this evidence.
  // Missing files and unsaved drafts keep the label without a broken link.
  md.core.ruler.after("inline", "record-links", (state) => {
    for (const block of state.tokens) {
      let hidden = false;
      for (const token of block.children ?? []) {
        if (token.type === "link_close") token.hidden = hidden;
        if (token.type !== "link_open") continue;
        const href = token.attrGet("href");
        hidden = false;
        if (relativeFile.test(href)) {
          const target = recordAttachment(href, evidence);
          if (!target) {
            token.hidden = hidden = true;
            continue;
          }
          if (target.file) {
            token.attrSet("data-record-file", target.file);
            token.attrSet("data-evidence", evidence.id);
            token.attrSet("href", "#attachments");
            continue;
          }
          token.attrSet("href", target.external);
        }
        token.attrSet("rel", "noopener noreferrer");
        token.attrSet("target", "_blank");
      }
    }
  });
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
