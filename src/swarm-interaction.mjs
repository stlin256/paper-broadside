// Pure interaction state helpers for the Swarm Case Atlas so gesture,
// keyboard, pending search, and history-navigation transitions can be
// unit-tested directly across Node 22 and Node 26.

export function createStagePointers({
  isClosing,
  atList,
  getProgress,
  inForm,
  isListTouchPull,
  onStart,
  onCapture,
  onHover,
  onDragChange,
  onPinch,
  onSwipe,
  onPan,
  onCancelPull,
}) {
  const fingers = new Map();
  let down;
  let dragged = false;
  let swipe = false;
  let dragging = false;

  function setDragging(active) {
    if (dragging === active) return;
    dragging = active;
    onDragChange(active);
  }

  function clear() {
    fingers.clear();
    down = undefined;
    swipe = false;
    dragging = false;
    onDragChange(false);
  }

  function reset() {
    clear();
    dragged = false;
  }

  function onPointerDown(e) {
    if (
      e.button !== 0 ||
      isClosing() ||
      inForm(e.target) ||
      (atList() && e.pointerType !== "touch")
    )
      return;
    onStart();
    const first =
      fingers.size === 0 || (fingers.size === 1 && fingers.has(e.pointerId));
    if (first) {
      dragged = false;
      swipe = e.pointerType === "touch" && getProgress() < 0.23;
      down = { x: e.clientX, y: e.clientY };
    } else {
      down = undefined;
    }
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (atList()) return;
    onCapture(e);
  }

  function onPointerMove(e) {
    const prev = fingers.get(e.pointerId);
    if (!prev) {
      onHover(e);
      return;
    }
    if (atList() && fingers.size === 1) return;
    if (
      down &&
      Math.hypot(e.clientX - down.x, e.clientY - down.y) < 5 &&
      fingers.size === 1
    )
      return;
    dragged = true;
    setDragging(true);
    fingers.delete(e.pointerId);
    const other = fingers.values().next().value;
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (other) {
      const distance = (x, y) => Math.hypot(x - other.x, y - other.y);
      const amount =
        (distance(e.clientX, e.clientY) - distance(prev.x, prev.y)) / 540;
      onPinch(amount, (e.clientX + other.x) / 2, (e.clientY + other.y) / 2);
    } else if (swipe) {
      onSwipe((prev.y - e.clientY) / 570);
    } else {
      onPan(e.clientX - prev.x, e.clientY - prev.y);
    }
  }

  function onPointerRelease(pointerId) {
    const wasMulti = fingers.size >= 2;
    if (!fingers.delete(pointerId)) return;
    if (fingers.size < 2) down = undefined;
    if (!fingers.size || (atList() && fingers.size < 2)) {
      setDragging(false);
      if (wasMulti && atList() && !isListTouchPull()) onCancelPull();
    }
  }

  return {
    get activeCount() {
      return fingers.size;
    },
    get dragging() {
      return dragging;
    },
    shouldSuppressClick() {
      return dragged;
    },
    onPointerDown,
    onPointerMove,
    onPointerRelease,
    clear,
    reset,
  };
}

export function handleFilterEscape(
  event,
  { isDrawerOpen, isInputTarget, hasQuery, closeDrawer, clearQuery, blurInput },
) {
  if (event.key !== "Escape") return false;
  if (event.isComposing) {
    event.stopPropagation();
    return true;
  }
  if (isDrawerOpen()) {
    event.stopPropagation();
    event.preventDefault();
    closeDrawer();
    return true;
  }
  if (!isInputTarget(event.target)) return false;
  event.stopPropagation();
  event.preventDefault();
  if (hasQuery()) clearQuery();
  else blurInput();
  return true;
}

export function createPendingSearch({
  loadText,
  isHiddenOrInert,
  getInputValue,
  setInputValue,
  setOutput,
  getTotal,
  onSyncControls,
  onChange,
  onSubmit,
}) {
  let params = new URLSearchParams();
  let committed = new URLSearchParams();
  let revision = 0;
  let pendingRevision = 0;

  async function apply(animate, submitting = false) {
    const request = ++revision;
    const pending = params.get("q")?.trim() && loadText();
    if (pending) {
      pendingRevision = request;
      onSyncControls(params);
      setOutput("加载索引…");
      try {
        await pending;
      } catch {
        if (pendingRevision === request) pendingRevision = 0;
        if (revision === request) setOutput("加载失败，回车重试");
        return;
      }
      if (pendingRevision === request) pendingRevision = 0;
      if (revision !== request || isHiddenOrInert()) return;
    } else {
      pendingRevision = 0;
    }
    committed = new URLSearchParams(params);
    onSyncControls(params);
    setOutput(getTotal());
    onChange(params.toString(), animate);
    if (submitting) onSubmit?.();
  }

  function update(key, value) {
    if (value) params.set(key, value);
    else params.delete(key);
    if (key === "q") setInputValue(value);
    return apply(key !== "q");
  }

  function reset() {
    params = new URLSearchParams();
    setInputValue("");
    return apply(true);
  }

  function isPending() {
    return pendingRevision !== 0 && pendingRevision === revision;
  }

  function cancel() {
    const dirty = isPending() || params.toString() !== committed.toString();
    if (!dirty) return false;
    revision++;
    pendingRevision = 0;
    params = new URLSearchParams(committed);
    const value = params.get("q") ?? "";
    if (getInputValue() !== value) setInputValue(value);
    onSyncControls(params);
    setOutput(getTotal());
    return true;
  }

  function sync(query, { resetPanel = false, preservePending = false } = {}) {
    const keepPending = !resetPanel && preservePending && isPending();
    committed = new URLSearchParams(query);
    if (!keepPending) {
      revision++;
      pendingRevision = 0;
      params = new URLSearchParams(committed);
      const value = params.get("q") ?? "";
      if (getInputValue() !== value) setInputValue(value);
    }
    return {
      committed: new URLSearchParams(committed),
      params,
      keepPending,
    };
  }

  return {
    get params() {
      return params;
    },
    get isPending() {
      return isPending();
    },
    apply,
    update,
    reset,
    cancel,
    sync,
  };
}

export function createLibraryNavigator({
  readRoute,
  getHref,
  loadText,
  isReady,
  setReady,
  setLoadingState,
  onCancelPending,
  onFailureReset,
  onRestore,
  onReveal,
}) {
  let navRevision = 0;

  function navigate() {
    const request = ++navRevision;
    onCancelPending?.();
    const route = readRoute();
    const needsText = [route.query, route.within].some((q) =>
      new URLSearchParams(q).get("q")?.trim(),
    );
    const pending = needsText && loadText();
    if (pending) {
      if (!isReady()) setLoadingState("正在载入全文索引…", false);
      const url = getHref();
      pending.then(
        () => {
          if (navRevision === request && getHref() === url) navigate();
        },
        () => {
          if (navRevision !== request || getHref() !== url) return;
          onFailureReset();
          setReady(false);
          setLoadingState("全文索引加载失败。", true);
        },
      );
      return pending;
    }
    if (isReady()) {
      onRestore();
      return;
    }
    setReady(true);
    onReveal(route.mode);
  }

  function retry() {
    setLoadingState("正在载入全文索引…", false);
    return navigate();
  }

  return { navigate, retry };
}
