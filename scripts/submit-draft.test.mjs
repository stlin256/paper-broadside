import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { bindDraft, parseSavedDraft } from "../src/draft.ts";
import { evidenceSpec } from "../src/submission.mjs";
import {
  applySubmitPresets,
  copyWithFallback,
  createPrivacyGate,
  formatEvidenceCopy,
  shouldInvalidatePreview,
} from "../src/submit-helpers.mjs";

function withGlobals(overrides, fn) {
  const saved = new Map();
  for (const [key, descriptor] of Object.entries(overrides)) {
    saved.set(key, Object.getOwnPropertyDescriptor(globalThis, key));
    Object.defineProperty(globalThis, key, {
      configurable: true,
      ...descriptor,
    });
  }
  try {
    return fn();
  } finally {
    for (const [key, prev] of saved) {
      if (prev) Object.defineProperty(globalThis, key, prev);
      else delete globalThis[key];
    }
  }
}

function makeEmitter(selectorMatches = []) {
  const listeners = new Map();
  return {
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    dispatch(type, event = {}) {
      const ev = { target: this, ...event };
      for (const fn of listeners.get(type) ?? []) fn(ev);
    },
    closest(selector) {
      const parts = selector.split(",").map((s) => s.trim());
      return parts.some((p) => selectorMatches.includes(p)) ? this : null;
    },
  };
}

function createDraftFixture({
  pathname = "/paper-broadside/contribute/",
  kind = "新主张",
  ref = "",
  fieldValues = ["", ""],
  pasteItemCount = 0,
  proofFileCount = 0,
} = {}) {
  const enable = {
    ...makeEmitter(["#draft-option"]),
    checked: false,
    disabled: false,
  };
  const note = { textContent: "仅保存文字，配图和附件需重新添加。" };
  const host = {
    hidden: true,
    querySelector(sel) {
      if (sel === "input") return enable;
      if (sel === "[role=status]") return note;
      return null;
    },
  };
  const control = {
    ...makeEmitter(["[name=kind]"]),
    value: kind,
    options: ["新主张", "支持", "反证", "背景", "评估挑战", "纠错"].map(
      (value) => ({ value }),
    ),
  };
  const refInput = {
    ...makeEmitter(["[name=ref]"]),
    value: ref,
  };
  const fields = fieldValues.map((value, idx) => ({
    ...makeEmitter(["textarea[name]"]),
    name: "field-" + idx,
    value,
  }));
  const proof = {
    ...makeEmitter(["#proof"]),
    files: { length: proofFileCount },
  };
  const pasteList = { childList: true };
  const form = {
    ...makeEmitter([]),
    querySelector(sel) {
      if (sel === '[name="kind"]') return control;
      if (sel === '[name="ref"]') return refInput;
      if (sel === "#proof") return proof;
      if (sel === "#pasteArea li") return pasteItemCount > 0 ? {} : null;
      if (sel === "#pasteArea ul") return pasteList;
      return null;
    },
    querySelectorAll(sel) {
      if (sel === "textarea[name]") return fields;
      return [];
    },
  };
  const documentMock = {
    getElementById(id) {
      return id === "draft-option" ? host : null;
    },
  };
  const key = "pb:tab-draft:v1:" + JSON.stringify([pathname, kind, ref]);
  return {
    key,
    host,
    enable,
    note,
    control,
    refInput,
    fields,
    proof,
    form,
    documentMock,
    locationMock: { pathname },
  };
}

function makeMemoryStorage(initial = {}) {
  const map = new Map(Object.entries(initial));
  const calls = { getItem: 0, setItem: 0, removeItem: 0 };
  return {
    map,
    calls,
    storage: {
      getItem(k) {
        calls.getItem += 1;
        return map.has(k) ? map.get(k) : null;
      },
      setItem(k, v) {
        calls.setItem += 1;
        map.set(k, String(v));
      },
      removeItem(k) {
        calls.removeItem += 1;
        map.delete(k);
      },
    },
  };
}

test("draft.ts 清理损坏或畸形暂存草稿并保持暂存功能可用", () => {
  const corruptPayloads = [
    "{bad",
    "",
    "null",
    "[]",
    "123",
    "true",
    '"plain-string"',
    JSON.stringify({ kind: 123, fields: null }),
    JSON.stringify({ kind: "不存在的类型", ref: "r", body: ["a", "b"] }),
    JSON.stringify({ kind: "新主张", ref: 42, body: ["a", "b"] }),
    JSON.stringify({ kind: "新主张", ref: "r", body: { length: 2 } }),
    JSON.stringify({ kind: "新主张", ref: "r", body: ["only-one"] }),
    JSON.stringify({ kind: "新主张", ref: "r", body: ["ok", 99] }),
    JSON.stringify({
      kind: "新主张",
      ref: "r",
      body: ["a", "b"],
      hasFiles: "yes",
    }),
  ];

  for (const raw of corruptPayloads) {
    assert.equal(
      parseSavedDraft(raw, ["新主张", "支持"], 2),
      null,
      "parseSavedDraft 应拒绝: " + raw,
    );

    const fx = createDraftFixture();
    const mem = makeMemoryStorage({ [fx.key]: raw });
    let changedCalls = 0;

    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: mem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        bindDraft(fx.form, () => {
          changedCalls += 1;
        });

        assert.equal(fx.host.hidden, false, raw);
        assert.equal(
          fx.enable.disabled,
          false,
          "损坏草稿不应永久禁用暂存: " + raw,
        );
        assert.equal(fx.enable.checked, false, raw);
        assert.equal(changedCalls, 0, raw);
        assert.equal(mem.calls.removeItem, 1, "应清理损坏草稿: " + raw);
        assert.equal(mem.map.has(fx.key), false, raw);

        // 用户仍可勾选暂存并保存新的有效正文。
        fx.fields[0].value = "新标题";
        fx.fields[1].value = "新正文";
        fx.enable.checked = true;
        fx.enable.dispatch("change");
        assert.equal(fx.enable.disabled, false, raw);
        const saved = JSON.parse(mem.map.get(fx.key));
        assert.deepEqual(saved, {
          kind: "新主张",
          ref: "",
          body: ["新标题", "新正文"],
          hasFiles: false,
        });
      },
    );
  }
});

test("draft.ts 清理损坏草稿时若 removeItem 抛错也安全吞错且不永久禁用", () => {
  const fx = createDraftFixture();
  const written = new Map();
  const flakyStorage = {
    getItem: () => "{bad",
    removeItem() {
      throw new DOMException("blocked", "SecurityError");
    },
    setItem(k, v) {
      written.set(k, v);
    },
  };

  withGlobals(
    {
      document: { value: fx.documentMock, writable: true },
      location: { value: fx.locationMock, writable: true },
      sessionStorage: { value: flakyStorage, writable: true },
      MutationObserver: { value: undefined, writable: true },
    },
    () => {
      assert.doesNotThrow(() => bindDraft(fx.form, () => {}));
      assert.equal(fx.host.hidden, false);
      assert.equal(fx.enable.disabled, false);
      assert.equal(fx.enable.checked, false);

      fx.fields[0].value = "恢复后重存";
      fx.enable.checked = true;
      fx.enable.dispatch("change");
      assert.equal(fx.enable.disabled, false);
      assert.equal(JSON.parse(written.get(fx.key)).body[0], "恢复后重存");
    },
  );
});

test("draft.ts 遇到真实 sessionStorage 不可用异常时禁用暂存", () => {
  // 1) 缺少 sessionStorage
  {
    const fx = createDraftFixture();
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: undefined, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        bindDraft(fx.form, () => {});
        assert.equal(fx.enable.disabled, true);
        assert.equal(fx.enable.checked, false);
        assert.match(fx.note.textContent, /无法暂存/);
        assert.equal(fx.host.hidden, false);
      },
    );
  }

  // 2) 访问 sessionStorage getter 抛出 SecurityError
  {
    const fx = createDraftFixture();
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: {
          get() {
            throw new DOMException("denied", "SecurityError");
          },
        },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        bindDraft(fx.form, () => {});
        assert.equal(fx.enable.disabled, true);
        assert.match(fx.note.textContent, /无法暂存/);
      },
    );
  }

  // 3) getItem 抛出 SecurityError
  {
    const fx = createDraftFixture();
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: {
          value: {
            getItem() {
              throw new DOMException("denied", "SecurityError");
            },
            setItem() {},
            removeItem() {},
          },
          writable: true,
        },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        bindDraft(fx.form, () => {});
        assert.equal(fx.enable.disabled, true);
        assert.match(fx.note.textContent, /无法暂存/);
      },
    );
  }

  // 4) setItem 抛出 QuotaExceededError
  {
    const fx = createDraftFixture();
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: {
          value: {
            getItem: () => null,
            setItem() {
              throw new DOMException("quota", "QuotaExceededError");
            },
            removeItem() {},
          },
          writable: true,
        },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        bindDraft(fx.form, () => {});
        assert.equal(fx.enable.disabled, false);
        fx.enable.checked = true;
        fx.enable.dispatch("change");
        assert.equal(fx.enable.disabled, true);
        assert.equal(fx.enable.checked, false);
        assert.match(fx.note.textContent, /无法暂存/);
      },
    );
  }
});

test("draft.ts 正常恢复有效草稿、保留更新的历史表单并在 select change 时保存", () => {
  const validPayload = JSON.stringify({
    kind: "反证",
    ref: "PIR-2026-000010",
    body: ["标题内容", "正文内容"],
    hasFiles: true,
  });

  // 正常恢复
  {
    const fx = createDraftFixture();
    const mem = makeMemoryStorage({ [fx.key]: validPayload });
    let changedCalls = 0;
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: mem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        bindDraft(fx.form, () => {
          changedCalls += 1;
        });
        assert.equal(fx.enable.checked, true);
        assert.equal(fx.enable.disabled, false);
        assert.equal(fx.control.value, "反证");
        assert.equal(fx.refInput.value, "PIR-2026-000010");
        assert.deepEqual(
          fx.fields.map((f) => f.value),
          ["标题内容", "正文内容"],
        );
        assert.equal(changedCalls, 1);
        assert.match(fx.note.textContent, /重新添加配图和附件/);

        // select change 事件也会触发保存
        fx.control.value = "纠错";
        fx.form.dispatch("change", { target: fx.control });
        assert.equal(JSON.parse(mem.map.get(fx.key)).kind, "纠错");
      },
    );
  }

  // 历史恢复了更新的未暂存编辑时，不覆盖也不删除原暂存
  {
    const fx = createDraftFixture({ fieldValues: ["更新后的未保存标题", ""] });
    const mem = makeMemoryStorage({ [fx.key]: validPayload });
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: mem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        bindDraft(fx.form, () => {});
        assert.equal(fx.enable.checked, false);
        assert.equal(fx.enable.disabled, false);
        assert.equal(fx.fields[0].value, "更新后的未保存标题");
        assert.equal(mem.calls.removeItem, 0);
        assert.equal(mem.map.has(fx.key), true);
      },
    );
  }
});

function createGateFixture() {
  const attrs = new Map();
  const createLink = {
    href: "",
    setAttribute(name, value) {
      attrs.set(name, value);
    },
    removeAttribute(name) {
      attrs.delete(name);
      if (name === "href") this.href = "";
    },
    getAttribute(name) {
      return attrs.has(name) ? attrs.get(name) : null;
    },
  };
  const zip = { disabled: false };
  const copyBtn = { disabled: false };
  const privacyConfirm = { hidden: true };
  const privacyOk = { checked: false };
  const gate = createPrivacyGate({
    zip,
    copyBtn,
    createLink,
    privacyConfirm,
    privacyOk,
  });
  return { gate, zip, copyBtn, createLink, privacyConfirm, privacyOk };
}

test("Submit 隐私闸门在异步打包期间重新加锁后不会被 finally 解锁", async () => {
  const url = "https://github.com/stlin256/paper-broadside/new/main";

  // 1) 打包进行中取消勾选 privacyOk，resolve 后仍保持锁定且不触发下载
  {
    const fx = createGateFixture();
    fx.gate.applyGate({ locked: true }, url);
    assert.equal(fx.zip.disabled, true);
    assert.equal(fx.copyBtn.disabled, true);
    assert.equal(fx.createLink.getAttribute("aria-disabled"), "true");
    assert.equal(fx.privacyConfirm.hidden, false);

    // 未确认时直接调用 runPack 应被阻断
    let ran = false;
    assert.equal(
      await fx.gate.runPack(
        async () => {
          ran = true;
          return new Uint8Array([1]);
        },
        () => {},
      ),
      false,
    );
    assert.equal(ran, false);
    assert.equal(fx.zip.disabled, true);

    // 勾选确认后解锁并开始打包
    fx.privacyOk.checked = true;
    fx.gate.sync();
    assert.equal(fx.zip.disabled, false);
    assert.equal(fx.createLink.href, url);

    let resolvePack;
    const packPromise = new Promise((resolve) => {
      resolvePack = resolve;
    });
    let downloaded = false;
    const pending = fx.gate.runPack(
      () => packPromise,
      () => {
        downloaded = true;
      },
    );
    assert.equal(fx.zip.disabled, true);

    // 打包期间取消勾选确认，闸门重新加锁
    fx.privacyOk.checked = false;
    fx.gate.sync();
    assert.equal(fx.zip.disabled, true);
    assert.equal(fx.copyBtn.disabled, true);
    assert.equal(fx.createLink.getAttribute("aria-disabled"), "true");

    resolvePack(new Uint8Array([1, 2, 3]));
    assert.equal(await pending, false);
    assert.equal(downloaded, false, "打包期间重新加锁后不应继续下载");
    assert.equal(fx.zip.disabled, true, "finally 不得把已加锁的 zip 重新启用");
    assert.equal(fx.copyBtn.disabled, true);
  }

  // 2) 打包进行中重新加锁且 pack 失败，finally 仍保持 zip.disabled = true
  {
    const fx = createGateFixture();
    fx.gate.applyGate({ locked: true }, url);
    fx.privacyOk.checked = true;
    fx.gate.sync();

    let rejectPack;
    const packPromise = new Promise((_, reject) => {
      rejectPack = reject;
    });
    let errorCalled = false;
    const pending = fx.gate.runPack(
      () => packPromise,
      () => {},
      () => {
        errorCalled = true;
      },
    );
    fx.privacyOk.checked = false;
    fx.gate.sync();
    rejectPack(new Error("zip failed"));
    assert.equal(await pending, false);
    assert.equal(errorCalled, false);
    assert.equal(fx.zip.disabled, true);
  }

  // 3) 打包进行中取消再重新勾选，打包未结束前保持 disabled，结束后恢复可用
  {
    const fx = createGateFixture();
    fx.gate.applyGate({ locked: true }, url);
    fx.privacyOk.checked = true;
    fx.gate.sync();

    let resolvePack;
    const packPromise = new Promise((resolve) => {
      resolvePack = resolve;
    });
    let downloaded = false;
    const pending = fx.gate.runPack(
      () => packPromise,
      () => {
        downloaded = true;
      },
    );
    fx.privacyOk.checked = false;
    fx.gate.sync();
    fx.privacyOk.checked = true;
    fx.gate.sync();
    assert.equal(
      fx.zip.disabled,
      true,
      "打包未完成前不能因重勾选而允许重复点击",
    );
    resolvePack(new Uint8Array([9]));
    assert.equal(await pending, true);
    assert.equal(downloaded, true);
    assert.equal(fx.zip.disabled, false);
  }

  // 4) 无敏感命中（privacyOk.checked === false）时，成功或失败后都能恢复 zip 可用
  {
    const fx = createGateFixture();
    fx.gate.applyGate({ locked: false }, url);
    assert.equal(fx.privacyConfirm.hidden, true);
    assert.equal(fx.privacyOk.checked, false);
    assert.equal(fx.zip.disabled, false);

    let downloaded = 0;
    assert.equal(
      await fx.gate.runPack(
        async () => new Uint8Array([7]),
        () => {
          downloaded += 1;
        },
      ),
      true,
    );
    assert.equal(downloaded, 1);
    assert.equal(fx.zip.disabled, false);

    let errorCount = 0;
    assert.equal(
      await fx.gate.runPack(
        async () => {
          throw new Error("disk");
        },
        () => {},
        () => {
          errorCount += 1;
        },
      ),
      false,
    );
    assert.equal(errorCount, 1);
    assert.equal(fx.zip.disabled, false);
  }

  // 5) 新一次提交使旧打包失效后，旧打包结束不会破坏新提交的锁状态或新打包
  {
    const fx = createGateFixture();
    fx.gate.applyGate({ locked: false }, url);
    let resolveFirst;
    let firstDownloaded = false;
    const first = fx.gate.runPack(
      () =>
        new Promise((resolve) => {
          resolveFirst = resolve;
        }),
      () => {
        firstDownloaded = true;
      },
    );

    fx.gate.invalidate();
    fx.gate.applyGate({ locked: true }, url);
    assert.equal(fx.zip.disabled, true);

    resolveFirst(new Uint8Array([1]));
    assert.equal(await first, false);
    assert.equal(firstDownloaded, false);
    assert.equal(fx.zip.disabled, true);
  }
});

test("Submit URL 预设使用显式具名选择器且表单 change 事件正确隐藏过期预览", () => {
  const decoyInput = { value: "decoy" };
  const refInput = { value: "" };
  const kindSelect = {
    value: "新主张",
    options: ["新主张", "支持", "反证", "背景", "评估挑战", "纠错"].map(
      (value) => ({ value }),
    ),
  };
  const form = {
    querySelector(sel) {
      if (sel === "input") return decoyInput;
      if (sel === 'input[name="ref"]') return refInput;
      if (sel === 'select[name="kind"]') return kindSelect;
      return null;
    },
  };

  applySubmitPresets(form, "?type=纠错&paper=10.1000/demo");
  assert.equal(kindSelect.value, "纠错");
  assert.equal(refInput.value, "10.1000/demo");
  assert.equal(decoyInput.value, "decoy");

  applySubmitPresets(form, "?paper=10.1000/other&case=INVALID");
  assert.equal(refInput.value, "10.1000/other");

  applySubmitPresets(form, "?paper=10.1000/other&case=PIR-2026-000123");
  assert.equal(refInput.value, "PIR-2026-000123");
  assert.equal(decoyInput.value, "decoy");

  // #preview 失效判定：普通表单控件（select / #proof / textarea）隐藏预览，#attachments 与 #draft-option 保持预览
  const makeTarget = (ancestors) => ({
    closest(selector) {
      const wanted = selector.split(",").map((s) => s.trim());
      return ancestors.some((a) => wanted.includes(a)) ? {} : null;
    },
  });
  assert.equal(shouldInvalidatePreview(makeTarget(["#entry"])), true);
  assert.equal(shouldInvalidatePreview(makeTarget(["#proof"])), true);
  assert.equal(shouldInvalidatePreview(makeTarget(["#pasteArea"])), true);
  assert.equal(shouldInvalidatePreview(makeTarget(["#attachments"])), false);
  assert.equal(shouldInvalidatePreview(makeTarget(["#draft-option"])), false);
  assert.equal(shouldInvalidatePreview(null), false);
  assert.equal(shouldInvalidatePreview({}), false);

  // 确认 Submit.astro 源码已接入显式选择器、change 监听与闸门控制器
  const submitSource = readFileSync("src/Submit.astro", "utf8");
  assert.doesNotMatch(submitSource, /f\.querySelector\(["']input["']\)/);
  assert.doesNotMatch(submitSource, /f\.querySelector\(["']select["']\)/);
  assert.doesNotMatch(submitSource, /finally\s*\{\s*zip\.disabled\s*=\s*false/);
  assert(submitSource.includes("applySubmitPresets(f, location.search)"));
  assert(submitSource.includes('f.addEventListener("change", onFormEdit)'));
  assert(submitSource.includes("createPrivacyGate("));
});

test("Evidence 复制回退去除首尾空行，且后续剪贴板写入成功后清空回退区", async () => {
  const sampleProps = {
    attribution: "",
    一句话标题: "测试标题",
    一分钟读懂: "一分钟摘要",
    原说法: "原文说法",
    动手核对: "执行命令",
    核对结果: "复核结果",
    证据边界: "仅限该版本",
    来源定位: "https://example.org/paper 第 3 页",
    images: [
      {
        stage: "全程显示",
        caption: "对比图",
        src: "/paper-broadside/figures/demo.png",
      },
    ],
  };
  const labels = ["原说法", "动手核对", "核对结果"];
  const loc = new URL(
    "https://stlin256.github.io/paper-broadside/cases/PIR-2026-000001/",
  );

  // 草稿预览无 attribution 与 anchor 时，不能带首尾空行
  const draftText = formatEvidenceCopy(sampleProps, labels, undefined, loc);
  assert(!draftText.startsWith("\n"));
  assert(!draftText.endsWith("\n"));
  assert(draftText.startsWith("测试标题\n"));
  assert(draftText.endsWith("全程显示 · 对比图"));

  // 已发布案件页含 attribution 与 anchor 时，附带完整原图链接与锚点且无首尾空行
  const anchoredText = formatEvidenceCopy(
    { ...sampleProps, attribution: "PIR-2026-000001" },
    labels,
    "reader-EVID-000001",
    loc,
  );
  assert(!anchoredText.startsWith("\n"));
  assert(!anchoredText.endsWith("\n"));
  assert(
    anchoredText.includes(
      "全程显示 · 对比图 https://stlin256.github.io/paper-broadside/figures/demo.png",
    ),
  );
  assert(
    anchoredText.endsWith(
      "https://stlin256.github.io/paper-broadside/cases/PIR-2026-000001/#reader-EVID-000001",
    ),
  );

  // 1) 剪贴板失败 -> 返回 trim 后的回退文本
  const padded = "\n\n" + draftText + "\n\n";
  const failed = await copyWithFallback(padded, async () => {
    throw new Error("clipboard denied");
  });
  assert.deepEqual(failed, { ok: false, copy: draftText });
  assert(!failed.copy.startsWith("\n") && !failed.copy.endsWith("\n"));

  // 2) 后续剪贴板成功 -> 写入 trim 文本并清空 copy（""）
  let copiedValue = "";
  const recovered = await copyWithFallback(padded, async (v) => {
    copiedValue = v;
  });
  assert.equal(copiedValue, draftText);
  assert.deepEqual(recovered, { ok: true, copy: "" });

  // 3) 成功后若再次失败 -> ok 回落为 false，copy 重新展示 trim 文本
  const failedAgain = await copyWithFallback(padded, () => {
    throw new TypeError("clipboard unavailable");
  });
  assert.deepEqual(failedAgain, { ok: false, copy: draftText });

  // 确认 Evidence.jsx 源码已接入 copyWithFallback 并更新 copy 与 ok
  const evidenceSource = readFileSync("src/Evidence.jsx", "utf8");
  assert(evidenceSource.includes("formatEvidenceCopy("));
  assert(evidenceSource.includes("copyWithFallback("));
  assert(!evidenceSource.includes("setCopy(text)"));
});

test("证据卡保留调查记录 HTML 与摘抄，摘抄不依赖互动步骤过滤", () => {
  const record = "<h3>复核记录</h3><p><mark>原文</mark></p>";
  const excerpts = [{
    role: "差异",
    kind: "文本",
    source: "https://example.org/paper",
    location: "v1 第 3 页",
    note: "核对条件",
    text: "原文⟦差异⟧",
  }];
  const spec = evidenceSpec({
    一句话标题: "标题",
    一分钟读懂: "摘要",
    原说法: "原说法",
    动手核对: "动手核对",
    核对结果: "核对结果",
    证据边界: "边界",
    来源定位: "https://example.org/paper 第 3 页",
    调查记录: "原始 Markdown",
    record,
    excerpts,
    images: [],
  }, "EVID-TEST");
  const props = spec.elements.evidence.props;
  assert.equal(props.record, record);
  assert.deepEqual(props.excerpts, excerpts);
  const evidenceSource = readFileSync("src/Evidence.jsx", "utf8");
  assert(evidenceSource.includes("className=\"evidenceRecord\""));
  assert.match(evidenceSource, /excerpts\.map\(\(item, i\) =>\s*\n?\s*<Excerpt/);
});

test("旧版八段暂存内容完整恢复，再编辑时保存独立的摘抄字段", () => {
  const body = Array.from({length: 8}, (_, i) => "原稿" + i);
  const fx = createDraftFixture({fieldValues: Array(9).fill("")});
  fx.fields[8].name = "证据摘抄";
  const mem = makeMemoryStorage({
    [fx.key]: JSON.stringify({kind:"新主张", ref:"论文", body}),
  });
  withGlobals({
    document: { value: fx.documentMock, writable:true },
    location: { value: fx.locationMock, writable:true },
    sessionStorage: { value: mem.storage, writable:true },
    MutationObserver: { value: undefined, writable:true },
  }, () => {
    bindDraft(fx.form, () => {});
    assert.deepEqual(fx.fields.map(f=>f.value), [...body,""]);
    fx.fields[8].value = "### 原文 · 文本";
    fx.form.dispatch("input", {target:fx.fields[8]});
    assert.deepEqual(JSON.parse(mem.map.get(fx.key)).body, [...body,fx.fields[8].value]);
  });
});
