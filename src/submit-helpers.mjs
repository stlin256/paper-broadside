import { formatExcerpt } from "./excerpts.mjs";
// Shared pure helpers for Submit.astro and Evidence.jsx so core UI state
// transitions can be unit-tested cleanly across Node 22 and Node 26.

const CASE_ID_PATTERN = /^PIR-\d{4}-\d{6}$/;

export function applySubmitPresets(form, search) {
  const params = new URLSearchParams(search);
  const sel = form.querySelector('select[name="kind"]');
  const refInput = form.querySelector('input[name="ref"]');
  const preset = params.get("type");
  if (sel && preset && [...sel.options].some((o) => o.value === preset)) {
    sel.value = preset;
  }
  if (refInput) {
    const paper = params.get("paper");
    if (paper) refInput.value = paper;
    const ref = params.get("case");
    if (ref && CASE_ID_PATTERN.test(ref)) refInput.value = ref;
  }
  return { sel, refInput };
}

export function shouldInvalidatePreview(target) {
  if (!target || typeof target.closest !== "function") return false;
  return !target.closest("#attachments, #draft-option");
}

export function createPrivacyGate({
  zip,
  copyBtn,
  createLink,
  privacyConfirm,
  privacyOk,
}) {
  let draftUrl = "";
  let requiresConfirm = false;
  let version = 0;
  let packSeq = 0;
  let activePack = 0;

  function isLocked() {
    return requiresConfirm && !privacyOk.checked;
  }

  function sync() {
    const locked = isLocked();
    zip.disabled = locked || activePack !== 0;
    // 复制草稿同样会把原文带出去，不能绕过闸门。
    copyBtn.disabled = locked;
    if (locked) {
      createLink.removeAttribute("href");
      createLink.setAttribute("aria-disabled", "true");
    } else {
      createLink.href = draftUrl;
      createLink.removeAttribute("aria-disabled");
    }
    return locked;
  }

  function applyGate(gate, nextDraftUrl = draftUrl) {
    draftUrl = nextDraftUrl;
    requiresConfirm = Boolean(gate.locked);
    privacyOk.checked = false;
    privacyConfirm.hidden = !requiresConfirm;
    return sync();
  }

  function invalidate() {
    version += 1;
    activePack = 0;
    return version;
  }

  function currentVersion() {
    return version;
  }

  async function runPack(task, onPacked, onError) {
    if (isLocked() || activePack !== 0) return false;
    const token = version;
    const packId = ++packSeq;
    activePack = packId;
    sync();
    try {
      const bytes = await task();
      if (token !== version || isLocked()) return false;
      onPacked(bytes);
      return true;
    } catch (error) {
      if (token === version && !isLocked() && onError) onError(error);
      return false;
    } finally {
      if (activePack === packId) activePack = 0;
      sync();
    }
  }

  return {
    isLocked,
    sync,
    applyGate,
    invalidate,
    currentVersion,
    runPack,
  };
}

export function formatEvidenceCopy(props, labels, anchor, loc) {
  return [
    props.attribution,
    props.一句话标题,
    props.一分钟读懂,
    ...[...labels, "证据边界", "来源定位"].map((k) => k + " · " + props[k]),
    ...(props.excerpts ?? []).map(item => formatExcerpt(item, props.images)),
    ...props.images.map(
      (img) =>
        img.stage +
        " · " +
        img.caption +
        (anchor ? " " + new URL(img.src, loc.href).href : ""),
    ),
    anchor ? loc.origin + loc.pathname + "#" + anchor : "",
  ]
    .join("\n")
    .trim();
}

export async function copyWithFallback(text, writeText) {
  const trimmed = String(text).trim();
  try {
    await writeText(trimmed);
    return { ok: true, copy: "" };
  } catch {
    return { ok: false, copy: trimmed };
  }
}
