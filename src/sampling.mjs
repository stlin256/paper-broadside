function keyOf(item) {
  return item.url ?? item;
}

function pick(candidates, categories, random) {
  const fresh = candidates.filter((item) => !categories.has(item.category));
  const options = fresh.length ? fresh : candidates;
  const raw = random();
  const index = Number.isFinite(raw)
    ? Math.min(
        options.length - 1,
        Math.max(0, Math.floor(raw * options.length)),
      )
    : 0;
  return options[index];
}

export function canShuffle(itemCount, slotCount) {
  const items = Number.isFinite(itemCount) ? Math.floor(itemCount) : 0;
  const slots = Number.isFinite(slotCount) ? Math.floor(slotCount) : 0;
  return slots > 0 && items >= slots * 2;
}

export function createSampler(items, slotCount, random = Math.random) {
  const pool = [];
  const seen = new Set();
  if (Array.isArray(items)) {
    for (const item of items) {
      if (!item || typeof item !== "object") continue;
      const key = keyOf(item);
      if (seen.has(key)) continue;
      seen.add(key);
      pool.push(item);
    }
  }
  const slots = Number.isFinite(slotCount)
    ? Math.max(0, Math.floor(slotCount))
    : 0;
  const count = Math.min(pool.length, slots);
  const rng = typeof random === "function" ? random : Math.random;
  let remaining = [...pool];
  let previous = new Set();

  function draw() {
    if (count === 0) return [];
    const batch = [];
    const picked = new Set();
    const categories = new Set();

    while (batch.length < count) {
      if (remaining.length === 0) {
        remaining = pool.filter((item) => !picked.has(keyOf(item)));
      }
      const unseen = remaining.filter((item) => !previous.has(keyOf(item)));
      const candidates = unseen.length ? unseen : remaining;
      const item = pick(candidates, categories, rng);
      const index = remaining.indexOf(item);
      if (index >= 0) remaining.splice(index, 1);
      picked.add(keyOf(item));
      categories.add(item.category);
      batch.push(item);
    }

    previous = picked;
    return batch;
  }

  return {
    draw,
    get size() {
      return pool.length;
    },
    get canShuffle() {
      return canShuffle(pool.length, slots);
    },
  };
}
