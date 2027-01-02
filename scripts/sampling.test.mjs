import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import { canShuffle, createSampler } from "../src/sampling.mjs";

function seededRng(seed) {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeItems(count, categories = ["A", "B", "C", "D"]) {
  return Array.from({ length: count }, (_, i) => ({
    url: `/paper-broadside/cases/PIR-2026-${String(i + 1).padStart(6, "0")}/#story`,
    category: categories[i % categories.length],
    headline: `Headline ${i + 1}`,
    summary: `Summary ${i + 1}`,
  }));
}

function extractScript(filePath, matcher) {
  const source = readFileSync(filePath, "utf8");
  const scripts = [...source.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(
    (m) => m[1],
  );
  const found = scripts.find((s) => matcher(s));
  assert(found, `Missing expected <script> in ${filePath}`);
  return found;
}

test("createSampler handles boundary pool sizes 0..20 without duplicates or crashes", () => {
  for (const n of [0, 1, 2, 3, 4, 5, 7, 8, 9, 20]) {
    const items = makeItems(n);
    const sampler = createSampler(items, 4, seededRng(100 + n));
    assert.equal(sampler.size, n);
    assert.equal(sampler.canShuffle, n >= 8);
    assert.equal(canShuffle(n, 4), n >= 8);

    const expectedLen = Math.min(n, 4);
    let prev = null;
    for (let round = 0; round < 30; round++) {
      const batch = sampler.draw();
      assert.equal(batch.length, expectedLen, `n=${n} round=${round}`);
      for (const item of batch) {
        assert(item && typeof item.url === "string", `n=${n} defined item`);
      }
      const urls = new Set(batch.map((item) => item.url));
      assert.equal(urls.size, expectedLen, `n=${n} round=${round} unique`);

      if (prev && n > 4) {
        const overlap = batch.filter((item) => prev.has(item.url)).length;
        const expectedOverlap = n >= 8 ? 0 : 8 - n;
        assert.equal(overlap, expectedOverlap, `n=${n} round=${round} overlap`);
      }
      prev = urls;
    }
  }
});

test("createSampler prevents tail-item starvation across full cycles", () => {
  for (const n of [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 20, 177]) {
    for (const rngFactory of [
      () => seededRng(42 + n),
      () => () => 0,
      () => () => 0.9999999999999999,
    ]) {
      const items = makeItems(n);
      const sampler = createSampler(items, 4, rngFactory());
      const drawsForFullCycle = Math.ceil(n / Math.min(n, 4));
      const seen = new Set();
      for (let d = 0; d < drawsForFullCycle; d++) {
        for (const item of sampler.draw()) seen.add(item.url);
      }
      assert.equal(
        seen.size,
        n,
        `all ${n} items must appear within ${drawsForFullCycle} draws`,
      );
    }
  }
});

test("createSampler specifically consumes the 9th leftover item on draw 3 before replenishing", () => {
  const items = makeItems(9);
  const sampler = createSampler(items, 4, () => 0);
  const draw1 = sampler.draw();
  const draw2 = sampler.draw();
  const draw3 = sampler.draw();

  const seenFirstTwo = new Set([...draw1, ...draw2].map((i) => i.url));
  assert.equal(seenFirstTwo.size, 8);
  const tailItem = items.find((i) => !seenFirstTwo.has(i.url));
  assert(tailItem);
  assert.equal(draw3[0].url, tailItem.url);
  assert.equal(new Set(draw3.map((i) => i.url)).size, 4);
  const draw2Urls = new Set(draw2.map((i) => i.url));
  assert.equal(
    draw3.filter((i) => draw2Urls.has(i.url)).length,
    0,
    "draw 3 avoids repeating draw 2 items",
  );
});

test("createSampler is deterministic with a fixed RNG and resilient to out-of-range RNG or inputs", () => {
  const items = makeItems(9);
  const a = createSampler(items, 4, seededRng(999));
  const b = createSampler(items, 4, seededRng(999));
  for (let i = 0; i < 10; i++) {
    assert.deepEqual(a.draw(), b.draw());
  }

  for (const badRng of [() => -5, () => 1, () => 42, () => Number.NaN]) {
    const sampler = createSampler(items, 4, badRng);
    const batch = sampler.draw();
    assert.equal(batch.length, 4);
    assert.equal(new Set(batch.map((i) => i.url)).size, 4);
  }

  assert.deepEqual(createSampler(null, 4).draw(), []);
  assert.deepEqual(createSampler(items, 0).draw(), []);
  assert.deepEqual(createSampler(items, -3).draw(), []);
  assert.deepEqual(createSampler(items, Number.NaN).draw(), []);
  assert.deepEqual(createSampler(items, Number.POSITIVE_INFINITY).draw(), []);
  assert.equal(canShuffle(10, 0), false);
  assert.equal(canShuffle(0, 0), false);
  assert.equal(canShuffle(10, Number.NaN), false);
});

test("createSampler maximizes category diversity and handles all-same-category pools", () => {
  const clustered = [
    ...makeItems(4, ["A"]),
    ...makeItems(4, ["B"]).map((x, i) => ({ ...x, url: `/b/${i}` })),
    ...makeItems(4, ["C"]).map((x, i) => ({ ...x, url: `/c/${i}` })),
    ...makeItems(4, ["D"]).map((x, i) => ({ ...x, url: `/d/${i}` })),
  ];
  const sampler = createSampler(clustered, 4, () => 0);
  for (let i = 0; i < 8; i++) {
    const batch = sampler.draw();
    assert.equal(new Set(batch.map((item) => item.category)).size, 4);
  }

  const singleCategory = makeItems(5, ["同一类型"]);
  const singleSampler = createSampler(singleCategory, 4, seededRng(7));
  const firstTwo = new Set();
  for (let i = 0; i < 2; i++) {
    const batch = singleSampler.draw();
    assert.equal(batch.length, 4);
    assert.equal(new Set(batch.map((item) => item.url)).size, 4);
    for (const item of batch) firstTwo.add(item.url);
  }
  assert.equal(firstTwo.size, 5);
});

test("createSampler deduplicates duplicate URLs and isolates caller mutations", () => {
  const base = makeItems(3);
  const withDupes = [base[0], { ...base[0] }, base[1], null, base[2]];
  const sampler = createSampler(withDupes, 4, seededRng(1));
  assert.equal(sampler.size, 3);
  assert.equal(sampler.canShuffle, false);

  withDupes.length = 0;
  const batch = sampler.draw();
  assert.equal(batch.length, 3);
  assert.equal(new Set(batch.map((i) => i.url)).size, 3);
  batch.pop();
  assert.equal(sampler.draw().length, 3);
});

function runHomeSamplingScript(fetchedPayload, initialSlotCount = 4) {
  const raw = extractScript("src/pages/index.astro", (s) =>
    s.includes("createSampler"),
  );
  const stripped = stripTypeScriptTypes(
    raw.replace(/^\s*import\s+[^;]+;\s*$/m, ""),
  );

  const section = { hidden: false };
  const slots = Array.from({ length: initialSlotCount }, (_, i) => {
    const children = {
      small: { textContent: `static-cat-${i}` },
      h3: { textContent: `static-head-${i}` },
      p: { textContent: `static-sum-${i}` },
    };
    const attrs = new Map([["href", `/static/${i}`]]);
    return {
      hidden: false,
      get href() {
        return attrs.get("href") ?? "";
      },
      set href(v) {
        attrs.set("href", String(v));
      },
      getAttribute(name) {
        return attrs.has(name) ? attrs.get(name) : null;
      },
      removeAttribute(name) {
        attrs.delete(name);
      },
      querySelector(sel) {
        return children[sel] ?? null;
      },
      children,
    };
  });

  const sampleEl = {
    dataset: { poolUrl: "/paper-broadside/sample.json" },
    querySelectorAll(sel) {
      return sel === "a" ? slots : [];
    },
    closest(sel) {
      return sel === ".sampling" ? section : null;
    },
  };

  const listeners = new Map();
  const shuffleEl = {
    hidden: true,
    addEventListener(type, fn) {
      listeners.set(type, [...(listeners.get(type) ?? []), fn]);
    },
    click() {
      for (const fn of listeners.get("click") ?? []) fn();
    },
  };

  const tabs = [
    { onclick: null, setAttribute() {} },
    { onclick: null, setAttribute() {} },
  ];
  const feeds = [{ hidden: false }, { hidden: true }];

  let observerCallback = null;
  class FakeIntersectionObserver {
    constructor(cb) {
      observerCallback = cb;
    }
    observe() {}
    disconnect() {}
  }

  const document = {
    querySelectorAll(sel) {
      if (sel === ".feed") return feeds;
      if (sel === "#latest,#added") return tabs;
      return [];
    },
    querySelector(sel) {
      if (sel === "#sample") return sampleEl;
      if (sel === "#shuffle") return shuffleEl;
      return null;
    },
  };

  const fetch = async () => ({
    ok: true,
    statusText: "OK",
    json: async () => fetchedPayload,
  });

  const fn = new Function(
    "createSampler",
    "document",
    "IntersectionObserver",
    "fetch",
    stripped,
  );
  fn(createSampler, document, FakeIntersectionObserver, fetch);
  assert(observerCallback, "IntersectionObserver should be registered");
  observerCallback([{ isIntersecting: true }]);

  return new Promise((resolve) =>
    setImmediate(() =>
      resolve({
        section,
        slots,
        shuffleEl,
        clickListeners: listeners.get("click") ?? [],
      }),
    ),
  );
}

test("index.astro sampling guards items.length 0, 1, 3, 4, 5, 9 and non-array payloads", async () => {
  const empty = await runHomeSamplingScript([], 4);
  assert.equal(empty.section.hidden, true);
  assert.equal(empty.shuffleEl.hidden, true);
  assert.equal(empty.clickListeners.length, 0);
  for (const slot of empty.slots) {
    assert.equal(slot.hidden, true);
    assert.equal(slot.getAttribute("href"), null);
    assert.equal(slot.children.small.textContent, "");
    assert.equal(slot.children.h3.textContent, "");
    assert.equal(slot.children.p.textContent, "");
  }

  for (const n of [1, 2, 3, 4, 5]) {
    const res = await runHomeSamplingScript(makeItems(n), 4);
    assert.equal(res.section.hidden, false, `n=${n}`);
    assert.equal(res.shuffleEl.hidden, true, `n=${n} shuffle hidden`);
    assert.equal(res.clickListeners.length, 0, `n=${n} no click listener`);
    const visible = res.slots.filter((s) => !s.hidden);
    assert.equal(visible.length, Math.min(n, 4), `n=${n} visible count`);
    assert.equal(
      new Set(visible.map((s) => s.href)).size,
      visible.length,
      `n=${n} unique visible hrefs`,
    );
    for (const hidden of res.slots.slice(Math.min(n, 4))) {
      assert.equal(hidden.hidden, true);
      assert.equal(hidden.getAttribute("href"), null);
      assert.equal(hidden.children.h3.textContent, "");
    }
  }

  const nine = await runHomeSamplingScript(makeItems(9), 4);
  assert.equal(nine.section.hidden, false);
  assert.equal(nine.shuffleEl.hidden, false);
  assert.equal(nine.clickListeners.length, 1);
  const draw1 = nine.slots.map((s) => s.href);
  nine.shuffleEl.click();
  const draw2 = nine.slots.map((s) => s.href);
  nine.shuffleEl.click();
  const draw3 = nine.slots.map((s) => s.href);
  assert.equal(new Set([...draw1, ...draw2, ...draw3]).size, 9);
  assert.equal(
    draw3.filter((u) => draw2.includes(u)).length,
    0,
    "shuffle avoids previous draw overlap",
  );

  const malformed = await runHomeSamplingScript({ unexpected: true }, 4);
  assert.equal(malformed.section.hidden, false);
  assert.equal(malformed.slots[0].href, "/static/0");

  const zeroSlots = await runHomeSamplingScript(makeItems(9), 0);
  assert.equal(zeroSlots.section.hidden, true);
  assert.equal(zeroSlots.shuffleEl.hidden, true);
  assert.equal(zeroSlots.clickListeners.length, 0);
});
