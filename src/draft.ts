// Optional per-tab draft. Never serialize file inputs, object URLs or previews.
export function bindDraft(
  form: HTMLFormElement,
  changed: () => void,
  from = "",
) {
  const host = document.getElementById("draft-option")!;
  const enable = host.querySelector("input")!;
  const note = host.querySelector("[role=status]")!;
  const control = form.querySelector<HTMLSelectElement>('[name="kind"]')!;
  const ref = form.querySelector<HTMLInputElement>('[name="ref"]')!;
  const fields = [
    ...form.querySelectorAll<HTMLTextAreaElement>(".writing textarea"),
  ];
  const key =
    "pb:tab-draft:v1:" +
    JSON.stringify([location.pathname, control.value, ref.value]) +
    from;
  const initialKind = control.value,
    initialRef = ref.value;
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
    try {
      const previousFiles = hasFiles;
      hasFiles =
        restoreFiles ||
        !!form.querySelector("#pasteArea li") ||
        !!form.querySelector<HTMLInputElement>("#proof")?.files?.length;
      sessionStorage.setItem(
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
          ? "正文已暂存。刷新后需要重新添加配图和附件。"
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
    try {
      sessionStorage.removeItem(key);
      restoreFiles = false;
      note.textContent = "已关闭暂存，当前填写内容不变。";
    } catch {
      unavailable();
    }
  });
  try {
    const raw = sessionStorage.getItem(key);
    if (raw) {
      const draft = JSON.parse(raw);
      if (
        typeof draft.ref === "string" &&
        [...control.options].some((o) => o.value === draft.kind) &&
        draft.body?.length === fields.length &&
        draft.body.every((v: unknown) => typeof v === "string")
      ) {
        // Respect history restoration of a newer, unsaved edit.
        if (
          values().every((v, i) => from || !v || v === draft.body[i]) &&
          [initialKind, draft.kind].includes(control.value) &&
          [initialRef, draft.ref].includes(ref.value)
        ) {
          enable.checked = true;
          control.value = draft.kind;
          ref.value = draft.ref;
          fields.forEach((field, i) => (field.value = draft.body[i]));
          hasFiles = restoreFiles = Boolean(draft.hasFiles);
          note.textContent = hasFiles
            ? "正文已恢复。请重新添加配图和附件。"
            : "已恢复此标签页暂存的正文。";
          changed();
        }
      }
    }
  } catch {
    unavailable();
  }
  form.addEventListener("input", (e) => {
    if ((e.target as Element).closest(".writing,.paper-fields")) save();
  });
  form.querySelector("#proof")?.addEventListener("change", save);
  const list = form.querySelector("#pasteArea ul");
  if (list) new MutationObserver(save).observe(list, { childList: true });
  host.hidden = false;
}
