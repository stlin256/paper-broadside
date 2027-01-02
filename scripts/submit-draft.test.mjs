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
  defaultKind = "新主张",
  defaultRef = "",
  enableChecked = false,
  fieldValues = ["", ""],
  pasteItemCount = 0,
  proofFileCount = 0,
} = {}) {
  const enable = {
    ...makeEmitter(["#draft-option"]),
    checked: enableChecked,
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
    defaultValue: defaultRef,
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
      if (sel === '[name="kind"]' || sel === 'select[name="kind"]')
        return control;
      if (sel === '[name="ref"]' || sel === 'input[name="ref"]')
        return refInput;
      if (sel === "#draft-option input") return enable;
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
  const key =
    "pb:tab-draft:v1:" + JSON.stringify([pathname, defaultKind, defaultRef]);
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

test("draft.ts 普通投稿页刷新后键名稳定、保留附件提醒且取消暂存后不再复活", () => {
  const mem = makeMemoryStorage();

  // 1) 初次访问 /contribute/：开启暂存、修改 kind/ref、填写正文并添加附件
  const first = createDraftFixture({ proofFileCount: 1 });
  withGlobals(
    {
      document: { value: first.documentMock, writable: true },
      location: { value: first.locationMock, writable: true },
      sessionStorage: { value: mem.storage, writable: true },
      MutationObserver: { value: undefined, writable: true },
    },
    () => {
      const defaults = applySubmitPresets(first.form, "");
      assert.deepEqual(
        { kind: defaults.kind, ref: defaults.ref },
        { kind: "新主张", ref: "" },
      );
      bindDraft(first.form, () => {}, defaults);

      first.enable.checked = true;
      first.enable.dispatch("change");
      first.control.value = "反证";
      first.form.dispatch("change", { target: first.control });
      first.refInput.value = "PIR-2026-000001";
      first.form.dispatch("input", { target: first.refInput });
      first.fields[0].value = "复查标题";
      first.fields[1].value = "复查正文";
      first.form.dispatch("input", { target: first.fields[1] });
    },
  );

  assert.deepEqual([...mem.map.keys()], [first.key]);
  assert.deepEqual(JSON.parse(mem.map.get(first.key)), {
    kind: "反证",
    ref: "PIR-2026-000001",
    body: ["复查标题", "复查正文"],
    hasFiles: true,
  });

  // 2) 模拟 F5 刷新：浏览器在脚本执行前恢复 kind/ref/正文/复选框，但清空文件输入
  const reloaded = createDraftFixture({
    kind: "反证",
    ref: "PIR-2026-000001",
    fieldValues: ["复查标题", "复查正文"],
    enableChecked: true,
    proofFileCount: 0,
  });
  let reloadChanged = 0;
  withGlobals(
    {
      document: { value: reloaded.documentMock, writable: true },
      location: { value: reloaded.locationMock, writable: true },
      sessionStorage: { value: mem.storage, writable: true },
      MutationObserver: { value: undefined, writable: true },
    },
    () => {
      const defaults = applySubmitPresets(reloaded.form, "");
      assert.deepEqual(
        { kind: defaults.kind, ref: defaults.ref },
        { kind: "新主张", ref: "" },
      );
      bindDraft(
        reloaded.form,
        () => {
          reloadChanged += 1;
        },
        defaults,
      );

      assert.equal(reloaded.enable.checked, true);
      assert.equal(reloaded.control.value, "反证");
      assert.equal(reloaded.refInput.value, "PIR-2026-000001");
      assert.equal(reloadChanged, 1);
      assert.equal(
        reloaded.note.textContent,
        "正文已恢复。请重新添加配图和附件并恢复框选。",
      );

      // 取消勾选暂存应精确删除同一键，不留孤儿键
      reloaded.enable.checked = false;
      reloaded.enable.dispatch("change");
      assert.equal(mem.map.size, 0);
      assert.match(reloaded.note.textContent, /已关闭暂存/);
    },
  );

  // 3) 同标签页再次全新访问 /contribute/：已删除草稿不得复活
  const fresh = createDraftFixture();
  let freshChanged = 0;
  withGlobals(
    {
      document: { value: fresh.documentMock, writable: true },
      location: { value: fresh.locationMock, writable: true },
      sessionStorage: { value: mem.storage, writable: true },
      MutationObserver: { value: undefined, writable: true },
    },
    () => {
      const defaults = applySubmitPresets(fresh.form, "");
      bindDraft(
        fresh.form,
        () => {
          freshChanged += 1;
        },
        defaults,
      );
      assert.equal(fresh.enable.checked, false);
      assert.equal(fresh.control.value, "新主张");
      assert.equal(fresh.refInput.value, "");
      assert.deepEqual(
        fresh.fields.map((f) => f.value),
        ["", ""],
      );
      assert.equal(freshChanged, 0);
    },
  );
});

test("draft.ts 历史恢复的未保存 kind/ref 修改受保护且不被旧暂存覆盖", () => {
  const savedDraft = JSON.stringify({
    kind: "反证",
    ref: "PIR-2026-000001",
    body: ["旧标题", "旧正文"],
    hasFiles: true,
  });

  // 1) 仅 kind 存在较新的未暂存编辑（即使正文为空或与旧草稿相同，且浏览器恢复了 enable.checked）
  for (const fieldValues of [
    ["", ""],
    ["旧标题", "旧正文"],
  ]) {
    const fx = createDraftFixture({
      kind: "纠错",
      ref: "PIR-2026-000001",
      fieldValues,
      enableChecked: true,
    });
    const mem = makeMemoryStorage({ [fx.key]: savedDraft });
    let changedCalls = 0;
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: mem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        const defaults = applySubmitPresets(fx.form, "");
        bindDraft(
          fx.form,
          () => {
            changedCalls += 1;
          },
          defaults,
        );
        assert.equal(fx.enable.checked, false);
        assert.equal(fx.control.value, "纠错");
        assert.equal(fx.refInput.value, "PIR-2026-000001");
        assert.deepEqual(
          fx.fields.map((f) => f.value),
          fieldValues,
        );
        assert.equal(changedCalls, 0);
        assert.equal(mem.calls.removeItem, 0);
        assert.equal(mem.map.get(fx.key), savedDraft);
      },
    );
  }

  // 2) 仅 ref 存在较新的未暂存编辑（即使未显式传 defaults 也能依靠 HTML 默认值保护）
  for (const passDefaults of [true, false]) {
    const fx = createDraftFixture({
      kind: "反证",
      ref: "PIR-2026-000099",
      fieldValues: ["旧标题", "旧正文"],
      enableChecked: true,
    });
    const mem = makeMemoryStorage({ [fx.key]: savedDraft });
    let changedCalls = 0;
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: mem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        const defaults = passDefaults
          ? applySubmitPresets(fx.form, "")
          : undefined;
        bindDraft(
          fx.form,
          () => {
            changedCalls += 1;
          },
          defaults,
        );
        assert.equal(fx.enable.checked, false);
        assert.equal(fx.control.value, "反证");
        assert.equal(fx.refInput.value, "PIR-2026-000099");
        assert.equal(changedCalls, 0);
        assert.equal(mem.calls.removeItem, 0);
        assert.equal(mem.map.get(fx.key), savedDraft);
      },
    );
  }

  // 3) 暂存已在其他视图删除、返回历史页时浏览器恢复了 enable.checked=true，应复位复选框并保留表单
  {
    const fx = createDraftFixture({
      kind: "支持",
      ref: "PIR-2026-000055",
      fieldValues: ["未保存正文", ""],
      enableChecked: true,
    });
    const mem = makeMemoryStorage();
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: mem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        const defaults = applySubmitPresets(fx.form, "");
        bindDraft(fx.form, () => {}, defaults);
        assert.equal(fx.enable.checked, false);
        assert.equal(fx.control.value, "支持");
        assert.equal(fx.refInput.value, "PIR-2026-000055");
        assert.equal(fx.fields[0].value, "未保存正文");
      },
    );
  }
});

test("draft.ts 与 URL 预设页联用：键名独立稳定、刷新不覆盖未保存修改且删除互不干扰", () => {
  const search = "?type=反证&case=PIR-2026-000001";
  const plainKey =
    "pb:tab-draft:v1:" +
    JSON.stringify(["/paper-broadside/contribute/", "新主张", ""]);
  const presetKey =
    "pb:tab-draft:v1:" +
    JSON.stringify(["/paper-broadside/contribute/", "反证", "PIR-2026-000001"]);
  const mem = makeMemoryStorage({
    [plainKey]: JSON.stringify({
      kind: "新主张",
      ref: "",
      body: ["普通页草稿", ""],
      hasFiles: false,
    }),
  });

  // 1) 初次访问预设 URL：写入独立预设键，修改 kind/ref 并附带文件
  const first = createDraftFixture({
    pasteItemCount: 1,
  });
  withGlobals(
    {
      document: { value: first.documentMock, writable: true },
      location: { value: first.locationMock, writable: true },
      sessionStorage: { value: mem.storage, writable: true },
      MutationObserver: { value: undefined, writable: true },
    },
    () => {
      const defaults = applySubmitPresets(first.form, search);
      assert.deepEqual(
        { kind: defaults.kind, ref: defaults.ref },
        { kind: "反证", ref: "PIR-2026-000001" },
      );
      assert.equal(first.control.value, "反证");
      assert.equal(first.refInput.value, "PIR-2026-000001");

      bindDraft(first.form, () => {}, defaults);
      first.enable.checked = true;
      first.enable.dispatch("change");
      first.control.value = "支持";
      first.form.dispatch("change", { target: first.control });
      first.refInput.value = "PIR-2026-000002";
      first.form.dispatch("input", { target: first.refInput });
      first.fields[0].value = "预设页标题";
      first.fields[1].value = "预设页正文";
      first.form.dispatch("input", { target: first.fields[1] });
    },
  );
  assert.equal(mem.map.has(presetKey), true);
  assert.equal(mem.map.has(plainKey), true);

  // 2) 预设 URL 刷新且浏览器恢复了较新的未保存修改：applySubmitPresets 与 bindDraft 均不得覆盖
  const unsavedReload = createDraftFixture({
    kind: "纠错",
    ref: "PIR-2026-000099",
    fieldValues: ["预设页标题", "预设页正文"],
    enableChecked: true,
  });
  let unsavedChanged = 0;
  withGlobals(
    {
      document: { value: unsavedReload.documentMock, writable: true },
      location: { value: unsavedReload.locationMock, writable: true },
      sessionStorage: { value: mem.storage, writable: true },
      MutationObserver: { value: undefined, writable: true },
    },
    () => {
      const defaults = applySubmitPresets(unsavedReload.form, search);
      assert.deepEqual(
        { kind: defaults.kind, ref: defaults.ref },
        { kind: "反证", ref: "PIR-2026-000001" },
      );
      assert.equal(unsavedReload.control.value, "纠错");
      assert.equal(unsavedReload.refInput.value, "PIR-2026-000099");

      bindDraft(
        unsavedReload.form,
        () => {
          unsavedChanged += 1;
        },
        defaults,
      );
      assert.equal(unsavedReload.enable.checked, false);
      assert.equal(unsavedReload.control.value, "纠错");
      assert.equal(unsavedReload.refInput.value, "PIR-2026-000099");
      assert.equal(unsavedChanged, 0);
      assert.equal(mem.map.has(presetKey), true);
    },
  );

  // 3) 预设 URL 正常 F5 刷新（恢复与草稿一致的值）：恢复附件提醒并可精确删除预设键
  const matchingReload = createDraftFixture({
    kind: "支持",
    ref: "PIR-2026-000002",
    fieldValues: ["预设页标题", "预设页正文"],
    enableChecked: true,
  });
  withGlobals(
    {
      document: { value: matchingReload.documentMock, writable: true },
      location: { value: matchingReload.locationMock, writable: true },
      sessionStorage: { value: mem.storage, writable: true },
      MutationObserver: { value: undefined, writable: true },
    },
    () => {
      const defaults = applySubmitPresets(matchingReload.form, search);
      bindDraft(matchingReload.form, () => {}, defaults);
      assert.equal(matchingReload.enable.checked, true);
      assert.equal(matchingReload.control.value, "支持");
      assert.equal(matchingReload.refInput.value, "PIR-2026-000002");
      assert.equal(
        matchingReload.note.textContent,
        "正文已恢复。请重新添加配图和附件并恢复框选。",
      );

      matchingReload.enable.checked = false;
      matchingReload.enable.dispatch("change");
      assert.equal(mem.map.has(presetKey), false);
      assert.equal(mem.map.has(plainKey), true);
    },
  );

  // 4) 预设 URL 下把 kind 改回 HTML 默认值 "新主张" 并暂存，刷新后也能正确恢复为 "新主张"
  {
    const resetKindMem = makeMemoryStorage({
      [presetKey]: JSON.stringify({
        kind: "新主张",
        ref: "PIR-2026-000001",
        body: ["改回默认类型", ""],
        hasFiles: false,
      }),
    });
    const fx = createDraftFixture({
      kind: "新主张",
      ref: "PIR-2026-000001",
      fieldValues: ["改回默认类型", ""],
      enableChecked: true,
    });
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: resetKindMem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        const defaults = applySubmitPresets(fx.form, search);
        assert.deepEqual(
          { kind: defaults.kind, ref: defaults.ref },
          { kind: "反证", ref: "PIR-2026-000001" },
        );
        assert.equal(fx.control.value, "新主张");
        bindDraft(fx.form, () => {}, defaults);
        assert.equal(fx.enable.checked, true);
        assert.equal(fx.control.value, "新主张");
        assert.equal(fx.refInput.value, "PIR-2026-000001");
      },
    );
  }
});

test("applySubmitPresets 在表单存在任意历史恢复痕迹时整体跳过预设覆盖，仅在全新空白访问时预填", () => {
  const search = "?type=反证&case=PIR-2026-000001";
  const presetKey =
    "pb:tab-draft:v1:" +
    JSON.stringify(["/paper-broadside/contribute/", "反证", "PIR-2026-000001"]);

  function runInit(fixtureOpts, initialStorage = {}) {
    const fx = createDraftFixture(fixtureOpts);
    const mem = makeMemoryStorage(initialStorage);
    let changedCalls = 0;
    let defaults;
    withGlobals(
      {
        document: { value: fx.documentMock, writable: true },
        location: { value: fx.locationMock, writable: true },
        sessionStorage: { value: mem.storage, writable: true },
        MutationObserver: { value: undefined, writable: true },
      },
      () => {
        defaults = applySubmitPresets(fx.form, search);
        bindDraft(
          fx.form,
          () => {
            changedCalls += 1;
          },
          defaults,
        );
      },
    );
    return { fx, mem, defaults, changedCalls };
  }

  // 1) 全新空白访问：同时预填 kind 与 ref；若有暂存则正常恢复
  {
    const { fx, defaults, changedCalls } = runInit({});
    assert.deepEqual(
      { kind: defaults.kind, ref: defaults.ref },
      { kind: "反证", ref: "PIR-2026-000001" },
    );
    assert.equal(fx.control.value, "反证");
    assert.equal(fx.refInput.value, "PIR-2026-000001");
    assert.equal(fx.enable.checked, false);
    assert.equal(changedCalls, 0);
  }
  {
    const saved = JSON.stringify({
      kind: "支持",
      ref: "PIR-2026-000002",
      body: ["旧标题", "旧正文"],
      hasFiles: true,
    });
    const { fx, changedCalls } = runInit({}, { [presetKey]: saved });
    assert.equal(fx.enable.checked, true);
    assert.equal(fx.control.value, "支持");
    assert.equal(fx.refInput.value, "PIR-2026-000002");
    assert.deepEqual(
      fx.fields.map((f) => f.value),
      ["旧标题", "旧正文"],
    );
    assert.equal(changedCalls, 1);
  }

  // 2) Case A：恢复了 kind="支持" 且用户清空 ref=""（HTML 默认值）+ 标题已填
  {
    const { fx, defaults, changedCalls } = runInit({
      kind: "支持",
      ref: "",
      fieldValues: ["未保存标题", ""],
    });
    assert.deepEqual(
      { kind: defaults.kind, ref: defaults.ref },
      { kind: "反证", ref: "PIR-2026-000001" },
    );
    assert.equal(fx.control.value, "支持");
    assert.equal(fx.refInput.value, "");
    assert.deepEqual(
      fx.fields.map((f) => f.value),
      ["未保存标题", ""],
    );
    assert.equal(changedCalls, 0);
  }
  // Case A + 已有暂存（即使暂存 kind 也为 "支持" 且正文一致或为空，清空后的 ref="" 仍受保护）
  {
    const saved = JSON.stringify({
      kind: "支持",
      ref: "PIR-2026-000002",
      body: ["旧标题", "旧正文"],
      hasFiles: true,
    });
    for (const fieldValues of [
      ["未保存标题", ""],
      ["旧标题", "旧正文"],
      ["", ""],
    ]) {
      const { fx, mem, changedCalls } = runInit(
        { kind: "支持", ref: "", fieldValues },
        { [presetKey]: saved },
      );
      assert.equal(fx.control.value, "支持");
      assert.equal(fx.refInput.value, "");
      assert.deepEqual(
        fx.fields.map((f) => f.value),
        fieldValues,
      );
      assert.equal(fx.enable.checked, false);
      assert.equal(changedCalls, 0);
      assert.equal(mem.map.get(presetKey), saved);
    }
  }

  // 3) Case B：用户将 kind 改回 "新主张"（HTML 默认值）且恢复了 ref="PIR-2026-000002" + 标题已填
  {
    const { fx, defaults, changedCalls } = runInit({
      kind: "新主张",
      ref: "PIR-2026-000002",
      fieldValues: ["未保存标题", ""],
    });
    assert.deepEqual(
      { kind: defaults.kind, ref: defaults.ref },
      { kind: "反证", ref: "PIR-2026-000001" },
    );
    assert.equal(fx.control.value, "新主张");
    assert.equal(fx.refInput.value, "PIR-2026-000002");
    assert.deepEqual(
      fx.fields.map((f) => f.value),
      ["未保存标题", ""],
    );
    assert.equal(changedCalls, 0);
  }
  // Case B + 已有暂存（即使暂存 ref 也为 "PIR-2026-000002" 且正文一致或为空，改回的 kind="新主张" 仍受保护）
  {
    const saved = JSON.stringify({
      kind: "反证",
      ref: "PIR-2026-000002",
      body: ["旧标题", "旧正文"],
      hasFiles: true,
    });
    for (const fieldValues of [
      ["未保存标题", ""],
      ["旧标题", "旧正文"],
      ["", ""],
    ]) {
      const { fx, mem, changedCalls } = runInit(
        { kind: "新主张", ref: "PIR-2026-000002", fieldValues },
        { [presetKey]: saved },
      );
      assert.equal(fx.control.value, "新主张");
      assert.equal(fx.refInput.value, "PIR-2026-000002");
      assert.deepEqual(
        fx.fields.map((f) => f.value),
        fieldValues,
      );
      assert.equal(fx.enable.checked, false);
      assert.equal(changedCalls, 0);
      assert.equal(mem.map.get(presetKey), saved);
    }
  }

  // 4) 对照组：kind="支持" + ref="PIR-2026-000002" + 标题已填，均保留
  {
    const { fx, defaults } = runInit({
      kind: "支持",
      ref: "PIR-2026-000002",
      fieldValues: ["未保存标题", ""],
    });
    assert.deepEqual(
      { kind: defaults.kind, ref: defaults.ref },
      { kind: "反证", ref: "PIR-2026-000001" },
    );
    assert.equal(fx.control.value, "支持");
    assert.equal(fx.refInput.value, "PIR-2026-000002");
    assert.equal(fx.fields[0].value, "未保存标题");
  }

  // 5) 仅标题存在编辑（kind="新主张"、ref="" 均处于 HTML 默认值）：不得覆盖任一预设字段
  {
    const { fx, defaults } = runInit({
      kind: "新主张",
      ref: "",
      fieldValues: ["未保存标题", ""],
    });
    assert.deepEqual(
      { kind: defaults.kind, ref: defaults.ref },
      { kind: "反证", ref: "PIR-2026-000001" },
    );
    assert.equal(fx.control.value, "新主张");
    assert.equal(fx.refInput.value, "");
    assert.equal(fx.fields[0].value, "未保存标题");
  }
  {
    const saved = JSON.stringify({
      kind: "反证",
      ref: "PIR-2026-000001",
      body: ["旧标题", "旧正文"],
      hasFiles: true,
    });
    const { fx, mem, changedCalls } = runInit(
      { kind: "新主张", ref: "", fieldValues: ["旧标题", "旧正文"] },
      { [presetKey]: saved },
    );
    assert.equal(fx.control.value, "新主张");
    assert.equal(fx.refInput.value, "");
    assert.equal(fx.enable.checked, false);
    assert.equal(changedCalls, 0);
    assert.equal(mem.map.get(presetKey), saved);
  }

  // 6) 仅暂存复选框被浏览器恢复为勾选（kind/ref/正文均处 HTML 默认值）
  {
    const { fx } = runInit({
      kind: "新主张",
      ref: "",
      fieldValues: ["", ""],
      enableChecked: true,
    });
    assert.equal(fx.control.value, "新主张");
    assert.equal(fx.refInput.value, "");
    assert.equal(fx.enable.checked, false);
  }
  {
    const saved = JSON.stringify({
      kind: "新主张",
      ref: "",
      body: ["", ""],
      hasFiles: false,
    });
    const { fx, changedCalls } = runInit(
      { kind: "新主张", ref: "", fieldValues: ["", ""], enableChecked: true },
      { [presetKey]: saved },
    );
    assert.equal(fx.control.value, "新主张");
    assert.equal(fx.refInput.value, "");
    assert.equal(fx.enable.checked, true);
    assert.equal(changedCalls, 1);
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
  function makePresetForm({ kind = "新主张", ref = "" } = {}) {
    const decoyInput = { value: "decoy" };
    const refInput = { value: ref, defaultValue: "" };
    const kindSelect = {
      value: kind,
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
    return { form, decoyInput, refInput, kindSelect };
  }

  {
    const { form, decoyInput, refInput, kindSelect } = makePresetForm();
    const res = applySubmitPresets(form, "?type=纠错&paper=10.1000/demo");
    assert.equal(kindSelect.value, "纠错");
    assert.equal(refInput.value, "10.1000/demo");
    assert.equal(res.kind, "纠错");
    assert.equal(res.ref, "10.1000/demo");
    assert.equal(decoyInput.value, "decoy");
  }

  {
    const { form, refInput } = makePresetForm();
    const res = applySubmitPresets(form, "?paper=10.1000/other&case=INVALID");
    assert.equal(refInput.value, "10.1000/other");
    assert.equal(res.kind, "新主张");
    assert.equal(res.ref, "10.1000/other");
  }

  {
    const { form, decoyInput, refInput } = makePresetForm();
    const res = applySubmitPresets(
      form,
      "?paper=10.1000/other&case=PIR-2026-000123",
    );
    assert.equal(refInput.value, "PIR-2026-000123");
    assert.equal(res.kind, "新主张");
    assert.equal(res.ref, "PIR-2026-000123");
    assert.equal(decoyInput.value, "decoy");
  }

  // 浏览器刷新恢复了非默认 kind/ref 时，applySubmitPresets 不得覆盖，同时仍返回确定的 URL 默认值
  {
    const { form, refInput, kindSelect } = makePresetForm({
      kind: "支持",
      ref: "PIR-2026-000999",
    });
    const res = applySubmitPresets(form, "?type=反证&case=PIR-2026-000123");
    assert.equal(kindSelect.value, "支持");
    assert.equal(refInput.value, "PIR-2026-000999");
    assert.equal(res.kind, "反证");
    assert.equal(res.ref, "PIR-2026-000123");
  }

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

  // 确认 Submit.astro 源码已接入显式选择器、change 监听、闸门控制器与确定性草稿默认值
  const submitSource = readFileSync("src/Submit.astro", "utf8");
  assert.doesNotMatch(submitSource, /f\.querySelector\(["']input["']\)/);
  assert.doesNotMatch(submitSource, /f\.querySelector\(["']select["']\)/);
  assert.doesNotMatch(submitSource, /finally\s*\{\s*zip\.disabled\s*=\s*false/);
  assert(submitSource.includes("applySubmitPresets(f, location.search)"));
  assert(
    submitSource.includes("bindDraft(f, invalidatePreview, draftDefaults)"),
  );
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
