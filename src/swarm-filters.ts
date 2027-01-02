import catalog from "./disciplines.json";
import { facets, searchCases } from "./case-search.mjs";
import { subjects, subfields } from "./field-shapes";
import { reduced } from "./particle-motion";
import {
  createPendingSearch,
  handleFilterEscape,
} from "./swarm-interaction.mjs";
import type { LoadText } from "./swarm-index";
import type { Item } from "./swarm-layout";

type Counts = Map<string, number>;

function fillFields(select: HTMLSelectElement, counts: Counts) {
  const fields = Object.entries(catalog.fields).sort(
    ([a], [b]) => (counts.get(b) ?? 0) - (counts.get(a) ?? 0),
  );
  for (const [key, field] of fields) {
    const count = counts.get(key);
    if (!count) continue;
    const group = document.createElement("optgroup");
    group.label = field.name;
    group.append(new Option(field.name + " · " + count, key));
    for (const [id, name] of Object.entries(field.subfields)) {
      if (counts.has(id))
        group.append(new Option(name + " · " + counts.get(id), id));
    }
    select.append(group);
  }
  if (counts.has("pending"))
    select.add(new Option("待分类 · " + counts.get("pending"), "pending"));
}

export function revealResults(results: HTMLElement) {
  if (reduced.matches || results.hidden) return;
  results.animate(
    [
      { opacity: 0.55, translate: "0 6px" },
      { opacity: 1, translate: "0 0" },
    ],
    { duration: 260, easing: "cubic-bezier(.2,.75,.2,1)" },
  );
}

export function filters(
  form: HTMLFormElement,
  loadText: LoadText,
  change: (query: string, animate: boolean) => void,
  submit?: () => void,
) {
  const input = form.querySelector("input")!;
  const toggle = form.querySelector<HTMLButtonElement>(".toggle")!;
  const clear = form.querySelector<HTMLButtonElement>("[type=reset]")!;
  const panel = form.querySelector<HTMLElement>(".drawer[id]")!;
  const chips = form.querySelector<HTMLElement>(".chips")!;
  const applied = form.querySelector<HTMLElement>(".applied")!;
  const output = form.querySelector("output")!;
  const selects = [...panel.querySelectorAll("select")];
  const titles = [
    "学科与方向",
    "会议、期刊等",
    "会议或发表年份",
    ...facets.map(([name]) => name),
  ];
  const within = form.closest(".journey") !== null;
  let options = new Map<string, Counts>();
  let lastFilters = "";
  let total = "";

  function label(name: string, value: string) {
    return name === "field"
      ? (subjects[value]?.[0] ?? subfields[value] ?? value)
      : value;
  }

  function renderApplied(current = search.params) {
    const key = JSON.stringify(selects.map(({ name }) => current.get(name)));
    if (key === lastFilters) return;
    lastFilters = key;
    applied.replaceChildren();
    selects.forEach(({ name }, i) => {
      const value = current.get(name);
      if (!value) return;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.style.setProperty("--order", String(applied.childElementCount));
      const text = titles[i] + " · " + label(name, value);
      remove.textContent = text + " ×";
      remove.setAttribute("aria-label", "移除" + text);
      remove.onclick = () => {
        void search.update(name, "");
        toggle.focus({ preventScroll: true });
      };
      applied.append(remove);
    });
  }

  function syncControls(current: URLSearchParams) {
    const active = selects.filter((el) => current.get(el.name)).length;
    toggle.toggleAttribute("data-active", active > 0);
    clear.hidden = !((current.get("q") ?? "") || active);
    renderApplied(current);
    chips.inert = !panel.inert || !applied.childElementCount;
  }

  function renderOptions() {
    selects.forEach((select, i) => {
      const counts = options.get(select.name) ?? new Map<string, number>();
      const value = search.params.get(select.name) ?? "";
      select.replaceChildren(new Option(titles[i], ""));
      if (select.name === "field") fillFields(select, counts);
      else {
        const keys = [...counts.keys()].sort((a, b) =>
          a.localeCompare(b, "zh-CN"),
        );
        if (["year", "f5", "f6"].includes(select.name)) keys.reverse();
        for (const key of keys)
          select.add(new Option(key + " · " + counts.get(key), key));
      }
      if (value && !counts.has(value))
        select.add(new Option(label(select.name, value) + " · 0", value));
      select.value = value;
      select.title = select.selectedOptions[0]?.text ?? titles[i];
      select.toggleAttribute("data-active", !!value);
    });
  }

  function expand(open: boolean) {
    panel.inert = !open;
    toggle.setAttribute("aria-expanded", String(open));
    renderApplied();
    chips.inert = open || !applied.childElementCount;
    if (open) renderOptions();
  }
  const search = createPendingSearch({
    loadText,
    isHiddenOrInert: () => !!form.closest("[inert], [hidden]"),
    getInputValue: () => input.value,
    setInputValue: (value: string) => {
      input.value = value;
    },
    setOutput: (text: string) => {
      output.textContent = text;
    },
    getTotal: () => total,
    onSyncControls: syncControls,
    onChange: change,
    onSubmit: submit,
  });
  toggle.onclick = () => expand(panel.inert);
  // Start on focus, but keep ordinary browsing and facet filters offline.
  input.addEventListener("focus", () => loadText()?.catch(() => {}));
  selects.forEach((select, i) => {
    select.style.setProperty("--order", String(i));
    select.onchange = () => void search.update(select.name, select.value);
  });
  input.addEventListener("input", (event) => {
    if (!(event as InputEvent).isComposing)
      void search.update("q", input.value);
  });
  input.addEventListener(
    "compositionend",
    () => void search.update("q", input.value),
  );
  form.onreset = (event) => {
    event.preventDefault();
    expand(false);
    void search.reset();
    input.focus({ preventScroll: true });
  };
  form.onsubmit = (event) => {
    event.preventDefault();
    expand(false);
    void search.apply(false, true);
  };
  form.onkeydown = (event) => {
    handleFilterEscape(event, {
      isDrawerOpen: () => !panel.inert,
      isInputTarget: (target: EventTarget | null) => target === input,
      hasQuery: () => !!input.value,
      closeDrawer: () => {
        expand(false);
        toggle.focus();
      },
      clearQuery: () => void search.update("q", ""),
      blurInput: () => input.blur(),
    });
  };

  function apply(
    items: Item[],
    query: string,
    resetPanel = false,
    preservePending = false,
  ): Item[] {
    const { committed, params, keepPending } = search.sync(query, {
      resetPanel,
      preservePending,
    });
    const { selected, counts } = searchCases(items, committed);
    options = counts;
    syncControls(params);
    total = within
      ? selected.length + " / " + items.length
      : selected.length + " 条案件";
    if (!keepPending && total !== output.textContent) {
      if (output.textContent && !resetPanel) revealResults(output);
      output.textContent = total;
    }
    expand(!resetPanel && !panel.inert);
    return selected;
  }

  return Object.assign(apply, {
    cancel() {
      if (search.cancel() && !panel.inert) renderOptions();
    },
  });
}
