// Keep registry searches in ?q=…&f8=… so links from other pages still work.
// The home overlay owns only the fragment. A search inside a group belongs
// to that detail entry and must never narrow its parent atlas.
const views = ["shape", "topics", "titles", "list"];
export type JourneyView = { step: number; recordId?: string; within?: string };

export function routes(library: boolean) {
  let pendingLeave: { home: boolean; mode: string } | undefined;

  function onPendingPopState() {
    if (!pendingLeave || steps().length) return;
    applyPendingLeave();
  }

  function clearPendingLeave() {
    if (!pendingLeave) return;
    pendingLeave = undefined;
    if (
      typeof window !== "undefined" &&
      typeof window.removeEventListener === "function"
    ) {
      window.removeEventListener("popstate", onPendingPopState);
    }
  }

  function applyPendingLeave() {
    if (!pendingLeave) return;
    const { home, mode } = pendingLeave;
    clearPendingLeave();
    if (home) {
      history.replaceState(
        {
          ...history.state,
          swarmSteps: [],
          swarmChild: false,
          swarmRecord: undefined,
        },
        "",
        location.pathname + location.search,
      );
    } else {
      replaceView(mode);
    }
  }

  function readRoute() {
    if (pendingLeave && !steps().length) applyPendingLeave();
    const [path, search] = location.hash.split("?");
    const [root, mode, part, view] = path.split("/");
    const fallback = library
      ? {
          mode: root === "#case-rows" ? "list" : "fields",
          key: "",
          step: 0,
          query: location.search.slice(1),
          within: "",
        }
      : undefined;
    if (
      root !== "#swarm" ||
      !["fields", "arxiv", "cases", ...(library ? ["list"] : [])].includes(mode)
    )
      return fallback;
    try {
      const key = part ? decodeURIComponent(part) : "";
      const params = new URLSearchParams(search);
      const within = params.get("within") ?? "";
      params.delete("within");
      return {
        // Older shared links used /fields/cs.RO for the arXiv atlas.
        mode:
          mode === "fields" && part && (part.includes(".") || part === "other")
            ? "arxiv"
            : mode,
        query: library ? location.search.slice(1) : params.toString(),
        key: mode === "cases" && key === "评测口径" ? "评测与结论" : key,
        step: Math.max(0, views.indexOf(view)),
        within,
        recordId: view === "list" ? history.state?.swarmRecord : undefined,
      };
    } catch {
      return fallback;
    }
  }

  function path(
    mode: string,
    key = "",
    step = 0,
    query = readRoute()?.query,
    within = "",
  ) {
    const prefix = library
      ? location.pathname + (query ? "?" + query : "")
      : "";
    if (library && mode === "fields" && !key) return prefix;
    const params = new URLSearchParams(library ? "" : query);
    if (within) params.set("within", within);
    return (
      prefix +
      "#swarm/" +
      mode +
      (key ? "/" + encodeURIComponent(key) + "/" + views[step] : "") +
      (params.size ? "?" + params : "")
    );
  }

  function pushView(mode: string, key = "") {
    clearPendingLeave();
    const depth = history.state?.swarmDepth ?? 0;
    history.pushState(
      {
        ...history.state,
        // Only an overlay opened here can safely rewind to the home page.
        swarmDepth: !library && (depth > 0 || !readRoute()) ? depth + 1 : 0,
        swarmChild: !!key,
        swarmSteps: [],
        swarmRecord: undefined,
      },
      "",
      path(mode, key),
    );
  }

  // Keep destinations, not the animation frames between them. The reader
  // can jump straight from a shape to the list or open a shared deep link.
  const steps = (): number[] => history.state?.swarmSteps ?? [];
  function previousStep() {
    return steps().at(-1) ?? (readRoute()?.step ?? 0) - 1;
  }

  function visitStep(
    mode: string,
    key: string,
    step: number,
    recordId?: string,
    within = "",
  ) {
    clearPendingLeave();
    const current = readRoute()!.step;
    const trail = steps();
    const index = trail.indexOf(step);
    if (index >= 0) {
      history.go(index - trail.length);
      return false; // popstate will move the existing journey.
    }
    if (step === current || (!trail.length && step < current)) {
      replaceView(mode, key, step, recordId, undefined, within);
      return true;
    }
    history.pushState(
      {
        ...history.state,
        swarmSteps: [...trail, current],
        swarmRecord: recordId,
      },
      "",
      path(mode, key, step, undefined, within),
    );
    return true;
  }

  function replaceView(
    mode: string,
    key = "",
    step = 0,
    recordId?: string,
    query?: string,
    within?: string,
  ) {
    const url = path(mode, key, step, query, within);
    if (
      (library
        ? location.pathname + location.search + location.hash
        : location.hash) !== url ||
      history.state?.swarmRecord !== recordId
    )
      history.replaceState(
        {
          ...history.state,
          ...(!key && { swarmSteps: [], swarmChild: false }),
          swarmRecord: recordId,
        },
        "",
        url,
      );
  }

  function leaveView(home: boolean) {
    clearPendingLeave();
    const route = readRoute();
    if (!route) return;
    const depth = history.state?.swarmDepth ?? 0;
    const trail = steps().length;
    if (home && depth) history.go(-(depth + trail));
    else if (!home && history.state?.swarmChild) history.go(-(trail + 1));
    else if (trail) {
      pendingLeave = { home, mode: route.mode };
      if (
        typeof window !== "undefined" &&
        typeof window.addEventListener === "function"
      ) {
        window.addEventListener("popstate", onPendingPopState);
      }
      history.go(-trail);
      // Synchronous history shims update state immediately without firing popstate.
      if (!steps().length) applyPendingLeave();
    } else if (!home) replaceView(route.mode);
    else
      history.replaceState(
        {
          ...history.state,
          swarmSteps: [],
          swarmChild: false,
          swarmRecord: undefined,
        },
        "",
        location.pathname + location.search,
      );
  }

  return {
    readRoute,
    pushView,
    visitStep,
    previousStep,
    replaceView,
    leaveView,
  };
}
