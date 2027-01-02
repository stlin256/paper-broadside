import { spawnSync } from "node:child_process";
import { data } from "../scripts/check.mjs";
import {
  decodeTextBytes,
  filesFor,
  githubBlob,
  maxTextBytes,
} from "./attachments.mjs";

const defaultBatchBudget = 16 * 1024 * 1024;

// Only publish registered text blobs from this repository, never arbitrary working-tree files.
export function snapshotRef(url) {
  const blob = githubBlob(url);
  if (!blob || blob.repo.toLowerCase() !== "stlin256/paper-broadside") return;
  const match = blob.rest.match(/^([0-9a-f]{40})\/(submissions\/.+)$/i);
  if (!match || !match[2].startsWith("submissions/")) return;
  try {
    const path = decodeURIComponent(match[2]);
    if (
      !/[\\:\x00-\x1f]/.test(path) &&
      !path.split("/").some((p) => !p || p === ".." || p === ".")
    )
      return match[1].toLowerCase() + ":" + path;
  } catch {}
}

function runGitBatch(args, refs, cwd, maxBuffer) {
  const result = spawnSync("git", ["cat-file", ...args], {
    cwd,
    input: refs.join("\n") + "\n",
    maxBuffer,
    stdio: ["pipe", "pipe", "ignore"],
    windowsHide: true,
  });
  if (result.error || result.status !== 0 || !result.stdout) return null;
  return result.stdout;
}

export function loadSnapshots(
  evidence,
  { cwd, maxBytes = maxTextBytes, batchByteBudget = defaultBatchBudget } = {},
) {
  const result = new Map();
  const candidates = [];
  const seen = new Set();
  for (const e of evidence) {
    for (const [index, file] of filesFor(e).entries()) {
      const ref = snapshotRef(file.url);
      if (!ref || file.kind !== "text" || seen.has(file.url)) continue;
      seen.add(file.url);
      candidates.push({
        url: file.url,
        ref,
        key: e.id + "-" + index + "-" + ref.slice(0, 12),
      });
    }
  }
  if (!candidates.length) return result;

  // Inspect object types and sizes first so oversized blobs are never buffered.
  const checkOut = runGitBatch(
    ["--batch-check"],
    candidates.map((c) => c.ref),
    cwd,
    Math.max(1024 * 1024, candidates.length * 256),
  );
  if (!checkOut) return result;

  const lines = checkOut.toString("utf8").split(/\r?\n/);
  const eligible = [];
  for (let i = 0; i < candidates.length && i < lines.length; i++) {
    const line = lines[i];
    if (!line || line.endsWith(" missing")) continue;
    const parts = line.split(" ");
    if (parts.length < 3) continue;
    const type = parts[1];
    const size = Number(parts[2]);
    if (
      type === "blob" &&
      Number.isSafeInteger(size) &&
      size >= 0 &&
      size <= maxBytes
    )
      eligible.push({ ...candidates[i], size });
  }
  if (!eligible.length) return result;

  // Read eligible blobs in bounded batches via git cat-file --batch.
  let start = 0;
  while (start < eligible.length) {
    let end = start;
    let totalBytes = 0;
    while (end < eligible.length) {
      const nextSize = eligible[end].size;
      if (end > start && totalBytes + nextSize > batchByteBudget) break;
      totalBytes += nextSize;
      end++;
    }
    const chunk = eligible.slice(start, end);
    start = end;
    const maxBuffer = totalBytes + chunk.length * 256 + 64 * 1024;
    const buf = runGitBatch(
      ["--batch"],
      chunk.map((c) => c.ref),
      cwd,
      maxBuffer,
    );
    if (!buf) continue;

    let pos = 0;
    for (let i = 0; i < chunk.length && pos < buf.length; i++) {
      const nl = buf.indexOf(10, pos);
      if (nl < 0) break;
      const header = buf.subarray(pos, nl).toString("utf8");
      pos = nl + 1;
      if (header.endsWith(" missing")) continue;
      const parts = header.split(" ");
      const type = parts[1];
      const size = Number(parts[2]);
      if (!Number.isSafeInteger(size) || size < 0 || pos + size > buf.length)
        break;
      const bytes = buf.subarray(pos, pos + size);
      pos += size + 1;
      if (type !== "blob" || size > maxBytes) continue;
      try {
        const text = decodeTextBytes(bytes, { fatal: true });
        result.set(chunk[i].url, { key: chunk[i].key, text });
      } catch {
        // Non-UTF-8/UTF-16 blobs can still fall back to the original URL.
      }
    }
  }
  return result;
}

let cached;
function ensureSnapshots() {
  return (cached ??= loadSnapshots(data.evidence));
}

export const snapshots = new Proxy(new Map(), {
  get(_target, prop) {
    const map = ensureSnapshots();
    const value = Reflect.get(map, prop, map);
    return typeof value === "function" ? value.bind(map) : value;
  },
});
