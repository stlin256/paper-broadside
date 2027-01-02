export const STARS_CACHE_KEY = "pb:stars:stlin256/paper-broadside";
export const STARS_CACHE_TTL_MS = 5 * 60 * 1000;

const thousands = new Intl.NumberFormat("en-US", {
  useGrouping: false,
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

// Compact only the visible label so the cache and tooltip keep the source value.
export function formatStarCount(text) {
  const value = /k$/i.test(text)
    ? Number(text.slice(0, -1))
    : Number(text.replaceAll(",", "")) / 1000;
  return Number.isFinite(value) && value >= 1
    ? `${thousands.format(value)}k`
    : text;
}

export function parseStarText(value) {
  if (typeof value === "number") {
    return Number.isSafeInteger(value) && value >= 0
      ? value.toLocaleString("en-US")
      : null;
  }
  if (typeof value !== "string") return null;
  const text = value.trim();
  if (/^\d+(?:,\d{3})*$/.test(text)) {
    const count = Number(text.replaceAll(",", ""));
    return Number.isSafeInteger(count) && count >= 0
      ? count.toLocaleString("en-US")
      : null;
  }
  if (/^\d+(?:\.\d+)?[kMGT]$/i.test(text)) return text;
  return null;
}

export function extractStarDisplay(data, backup) {
  if (!data || typeof data !== "object") return null;
  if (backup) {
    return typeof data.message === "string"
      ? parseStarText(data.message)
      : null;
  }
  return typeof data.stargazers_count === "number"
    ? parseStarText(data.stargazers_count)
    : null;
}

export function readStarCache(
  storage,
  now = Date.now(),
  ttlMs = STARS_CACHE_TTL_MS,
  key = STARS_CACHE_KEY,
) {
  try {
    const raw = storage?.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return null;
    const text = parseStarText(parsed.text);
    if (
      !text ||
      typeof parsed.source !== "string" ||
      !parsed.source.trim() ||
      !Number.isFinite(parsed.at)
    ) {
      return null;
    }
    const age = now - parsed.at;
    if (age < 0 || age >= ttlMs) return null;
    return { text, source: parsed.source, at: parsed.at };
  } catch {
    return null;
  }
}

export function writeStarCache(storage, entry, key = STARS_CACHE_KEY) {
  try {
    storage?.setItem(key, JSON.stringify(entry));
  } catch {
    // Ignore storage quota or privacy-mode errors.
  }
}
