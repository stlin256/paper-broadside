// Optional per-tab draft. Never serialize file inputs, object URLs or previews.
type SavedDraft = {
  kind: string;
  ref: string;
  body: string[];
  hasFiles: boolean;
};

function getSessionStorage(): Storage | null {
  try {
    const storage = globalThis.sessionStorage;
    if (
      !storage ||
      typeof storage.getItem !== "function" ||
      typeof storage.setItem !== "function" ||
      typeof storage.removeItem !== "function"
    ) {
      return null;
    }
    return storage;
  } catch {
    return null;
  }
}

export function parseSavedDraft(
  raw: string,
  kinds: readonly string[],
  fieldCount: number,
): SavedDraft | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    return null;
  }
  const record = parsed as Record<string, unknown>;
  if (
    typeof record.kind !== "string" ||
    !kinds.includes(record.kind) ||
    typeof record.ref !== "string" ||
    !Array.isArray(record.body) ||
    record.body.length !== fieldCount ||
    !record.body.every((v: unknown) => typeof v === "string") ||
    (record.hasFiles !== undefined && typeof record.hasFiles !== "boolean")
  ) {
    return null;
  }
  return {
    kind: record.kind,
    ref: record.ref,
    body: record.body as string[],
    hasFiles: Boolean(record.hasFiles),
  };
}

export type DraftDefaults = {
  kind?: string;
  ref?: string;
};

function defaultKindValue(control: HTMLSelectElement): string {
  const options = [...control.options];
  const selected = options.find((o) => o.defaultSelected) ?? options[0];
  return selected?.value ?? "";
}

export function bindDraft(
  form: HTMLFormElement,
  changed: () => void,
  defaults?: DraftDefaults,
) {
  const host = document.getElementById("draft-option")!;
  const enable = host.querySelector("input")!;
  const note = host.querySelector("[role=status]")!;
  const control = form.querySelector<HTMLSelectElement>('[name="kind"]')!;
  const ref = form.querySelector<HTMLInputElement>('[name="ref"]')!;
  const fields = [
    ...form.querySelectorAll<HTMLTextAreaElement>("textarea[name]"),
  ];
  const initialKind = defaults?.kind ?? defaultKindValue(control);
  const initialRef = defaults?.ref ?? ref.defaultValue ?? "";
  const key =
    "pb:tab-draft:v1:" +
    JSON.stringify([location.pathname, initialKind, initialRef]);
  function values() {
    return fields.map((field) => field.value);
  }
  function unavailable() {
    enable.checked = false;
    enable.disabled = true;
    note.textContent = "当前浏览器无法暂存，请在离开前自行保存正文。";
  }
  let hasFiles = false,
    restoreFiles = false;
  function save() {
    if (!enable.checked) return;
    const storage = getSessionStorage();
    if (!storage) {
      unavailable();
      return;
    }
    try {
      const previousFiles = hasFiles;
      hasFiles =
        restoreFiles ||
        !!form.querySelector("#pasteArea li") ||
        !!form.querySelector<HTMLInputElement>("#proof")?.files?.length;
      storage.setItem(
        key,
        JSON.stringify({
          kind: control.value,
          ref: ref.value,
          body: values(),
          hasFiles,
        }),
      );
      note.textContent = restoreFiles
        ? "正文已暂存。请核对之前的配图和附件是否已重新添加。"
        : hasFiles || previousFiles
          ? "正文已暂存。刷新后请重新添加配图和附件并恢复框选。"
          : "正文已暂存，关闭标签页后清除。";
    } catch {
      unavailable();
    }
  }
  enable.addEventListener("change", () => {
    if (enable.checked) {
      save();
      return;
    }
    const storage = getSessionStorage();
    if (!storage) {
      unavailable();
      return;
    }
    try {
      storage.removeItem(key);
      restoreFiles = false;
      note.textContent = "已关闭暂存，当前填写内容不变。";
    } catch {
      unavailable();
    }
  });
  enable.checked = false;
  const storage = getSessionStorage();
  if (!storage) {
    unavailable();
  } else {
    let raw: string | null = null;
    let readOk = false;
    try {
      raw = storage.getItem(key);
      readOk = true;
    } catch {
      unavailable();
    }
    if (readOk && raw !== null && raw !== undefined) {
      const kinds = [...control.options].map((o) => o.value);
      let draft = parseSavedDraft(raw, kinds, fields.length);
      // Older drafts predate the ninth field. Keep the original text intact.
      if (!draft && fields.at(-1)?.name === "证据摘抄") {
        draft = parseSavedDraft(raw, kinds, fields.length - 1);
        draft?.body.push("");
      }
      if (!draft) {
        try {
          storage.removeItem(key);
        } catch {
          // Ignore cleanup errors on corrupt drafts so drafting stays enabled.
        }
      } else if (
        // Respect history restoration of a newer, unsaved edit.
        values().every((v, i) => !v || v === draft.body[i]) &&
        [initialKind, draft.kind].includes(control.value) &&
        [initialRef, draft.ref].includes(ref.value)
      ) {
        enable.checked = true;
        control.value = draft.kind;
        ref.value = draft.ref;
        fields.forEach((field, i) => (field.value = draft.body[i]));
        hasFiles = restoreFiles = draft.hasFiles;
        note.textContent = hasFiles
          ? "正文已恢复。请重新添加配图和附件并恢复框选。"
          : "已恢复此标签页暂存的正文。";
        changed();
      }
    }
  }
  const onEdit = (e: Event) => {
    if (
      (e.target as Element | null)?.closest?.(
        "textarea[name],[name=kind],[name=ref]",
      )
    ) {
      save();
    }
  };
  form.addEventListener("input", onEdit);
  form.addEventListener("change", onEdit);
  form.querySelector("#proof")?.addEventListener("change", save);
  const list = form.querySelector("#pasteArea ul");
  if (list && typeof MutationObserver === "function") {
    new MutationObserver(save).observe(list, { childList: true });
  }
  host.hidden = false;
}
