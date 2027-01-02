const text =
  /^(md|markdown|txt|log|csv|tsv|json|jsonl|ipynb|sha256|py|r|[cm]?[jt]s|[jt]sx|sh|bash|c|h|cpp|hpp|cc|java|sql|yaml|yml|toml|ini|xml|tex|bib|diff|patch)$/;
const images = /^(png|jpe?g|webp|gif|avif)$/;
const arxivHosts = new Set(["arxiv.org", "www.arxiv.org", "export.arxiv.org"]);
const arxivPdfPath =
  /^\/pdf\/(?:\d{4}\.\d{4,5}|[a-z][\w.-]*\/\d{7})(?:v\d+)?(?:\.pdf)?$/i;
export const maxTextBytes = 1024 * 1024;

// UTF-16 auto-detection relies on BOM (FF FE / FE FF).
// Strict mode (fatal: true, used by snapshot bundling) rejects truncated UTF-16,
// invalid UTF-8, and any decoded U+0000 (covering BOM-less UTF-16 and embedded NULs in UTF-16/UTF-8)
// without false-rejecting legitimate 0x00 high bytes inside UTF-16LE/BE code units.
// Note: decoded UTF-8 snapshot text may differ in raw bytes / SHA-256 from original UTF-16 blobs.
export function decodeTextBytes(bytes, { fatal = true } = {}) {
  const view = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let decoded;
  if (view.length >= 2 && view[0] === 0xff && view[1] === 0xfe) {
    if (fatal && view.length % 2 !== 0)
      throw new TypeError("Truncated UTF-16LE byte stream");
    decoded = new TextDecoder("utf-16le", { fatal }).decode(view);
  } else if (view.length >= 2 && view[0] === 0xfe && view[1] === 0xff) {
    if (fatal && view.length % 2 !== 0)
      throw new TypeError("Truncated UTF-16BE byte stream");
    decoded = new TextDecoder("utf-16be", { fatal }).decode(view);
  } else {
    decoded = new TextDecoder("utf-8", { fatal }).decode(view);
  }
  if (fatal && decoded.includes("\u0000")) {
    throw new TypeError("Unexpected NUL character in decoded text");
  }
  return decoded;
}

// GitHub /blob/ paths are case-sensitive; share one parser across describe, snapshots and reader.
export function githubBlob(url) {
  try {
    const parsed = new URL(url);
    if (
      parsed.origin !== "https://github.com" ||
      parsed.username ||
      parsed.password
    )
      return;
    const match = parsed.pathname.match(/^\/([^/]+\/[^/]+)\/blob\/(.+)$/);
    if (!match) return;
    return { repo: match[1], rest: match[2] };
  } catch {}
}

function supportsAnchor(file, hash) {
  if (!hash) return true;
  const info =
    file.kind && (file.raw || file.local)
      ? file
      : file.url
        ? describe(file.url)
        : fileType(file.name || "");
  if (info.kind === "text") {
    return (
      !/^(md|markdown|txt|log)$/.test(info.ext || "") &&
      /^#L\d+(?:-L\d+)?$/.test(hash)
    );
  }
  if (info.kind === "pdf") {
    if (!info.raw) return false;
    try {
      return new URL(info.raw).hash === hash;
    } catch {
      return false;
    }
  }
  return false;
}

// Only take over an attachment link when the target matches uniquely and will not drop an explicit anchor.
export function resolveAttachmentLink(files, currentFile, rawHref) {
  if (!rawHref) return { kind: "strip" };
  if (!currentFile?.url) {
    if (!/^[a-z][a-z0-9+.-]*:|^\//i.test(rawHref) && !rawHref.startsWith("#")) {
      const hashIdx = rawHref.indexOf("#");
      const hasHash = hashIdx >= 0 && hashIdx < rawHref.length - 1;
      if (!hasHash) {
        const cleanPath = rawHref.split("?")[0].replace(/^\.\//, "");
        let decoded = cleanPath;
        try {
          decoded = decodeURIComponent(cleanPath);
        } catch {}
        const exact = [];
        files.forEach((f, idx) => {
          if (f.name === decoded) exact.push(idx);
        });
        if (exact.length === 1) return { kind: "select", index: exact[0] };
        if (!exact.length) {
          const base = decoded.split("/").pop();
          if (base) {
            const byBase = [];
            files.forEach((f, idx) => {
              const fBase = f.name.split("/").pop();
              if (f.name === base || fBase === base) byBase.push(idx);
            });
            if (byBase.length === 1)
              return { kind: "select", index: byBase[0] };
          }
        }
      }
    }
  }
  try {
    const target = currentFile?.url
      ? new URL(rawHref, currentFile.url)
      : new URL(rawHref);
    if (!["https:", "http:"].includes(target.protocol))
      return { kind: "strip" };
    const exact = [];
    files.forEach((f, idx) => {
      if (f.url === target.href) exact.push(idx);
    });
    if (exact.length === 1) {
      return supportsAnchor(files[exact[0]], target.hash)
        ? { kind: "select", index: exact[0], href: target.href }
        : { kind: "external", href: target.href };
    }
    if (!exact.length && !target.hash) {
      const baseTarget = target.href.split("#")[0];
      const byBase = [];
      files.forEach((f, idx) => {
        if (f.url?.split("#")[0] === baseTarget) byBase.push(idx);
      });
      if (byBase.length === 1)
        return { kind: "select", index: byBase[0], href: target.href };
    }
    return { kind: "external", href: target.href };
  } catch {
    return { kind: "strip" };
  }
}

export function fileType(name) {
  const ext = name.match(/\.([a-z0-9]+)$/i)?.[1].toLowerCase() || "";
  const kind = text.test(ext)
    ? "text"
    : images.test(ext)
      ? "image"
      : ext === "pdf"
        ? "pdf"
        : "link";
  return { ext, kind };
}

export function describe(url) {
  const { hostname, pathname, hash } = new URL(url);
  let name = pathname.split("/").pop();
  try {
    name = decodeURIComponent(name);
  } catch {}
  const info =
    arxivHosts.has(hostname.toLowerCase()) && arxivPdfPath.test(pathname)
      ? { ext: "pdf", kind: "pdf" }
      : fileType(name);
  const blob = githubBlob(url);
  const raw = blob
    ? "https://raw.githubusercontent.com/" +
      blob.repo +
      "/" +
      blob.rest +
      (info.kind === "pdf" ? hash : "")
    : url;
  return { name, raw, ...info };
}

// A script can be registered as both code and an attachment. Keep the contributor's label.
export function filesFor(e) {
  const files = new Map();
  function add(url, label) {
    if (!url || files.has(url)) return;
    const { name, kind } = describe(url);
    files.set(url, { url, label: label || name, evidence: e.id, kind });
  }
  if (e.materials && describe(e.materials).kind !== "link")
    add(e.materials, "调查记录");
  for (const file of e.attachments || []) add(file.url, file.label);
  add(e.code, "检测代码");
  return [...files.values()];
}
