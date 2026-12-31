import { matches, queryFor, evidenceTarget } from "./find.mjs";

const section = document.querySelector<HTMLElement>(".browse")!;
const get = <T extends HTMLElement = HTMLElement>(s: string) =>
  section.querySelector<T>(s)!;
const form = get<HTMLFormElement>("#filter-form");
const input = get<HTMLInputElement>("[name=q]");
const order = get<HTMLSelectElement>("[name=order]");
const view = get<HTMLSelectElement>("[name=view]");
const scope = get<HTMLInputElement>("[data-facet]");
const facet = Number(scope.name.slice(1));
const scopes = [...form.querySelectorAll<HTMLButtonElement>("[data-scope]")];
const advanced = [
  ...form.querySelectorAll<HTMLSelectElement>("#options select[name^=f]"),
];
const toggle = get<HTMLButtonElement>("#toggleFilters");
const options = get("#options");
const active = get("#active");
const mobileOrder = get("#mobile-order");
if (mobileOrder) {
  const narrow = matchMedia("(max-width:620px)");
  const place = () => {
    mobileOrder.hidden = !narrow.matches;
    (narrow.matches ? mobileOrder : get(".shortcuts")).append(order);
  };
  place();
  narrow.addEventListener("change", place);
}
const entries = get(".entries");
const count = get("#count");
const pager = get(".pager");
const pageSelect = get<HTMLSelectElement>("#page-number");
const prev = get<HTMLButtonElement>("#prev-page");
const next = get<HTMLButtonElement>("#next-page");
const rows = [...entries.querySelectorAll<HTMLElement>(".row")].map(
  (row, index) => ({
    row,
    index,
    fields: JSON.parse(row.dataset.fields!),
    data: row.dataset,
  }),
);
entries.addEventListener("click", (event) => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>(
    "button.peek",
  );
  if (!button) return;
  const row = button.closest<HTMLElement>(".row")!;
  const reveal = row.toggleAttribute("data-peek");
  button.setAttribute("aria-expanded", String(reveal));
  button.querySelector("span")!.textContent = reveal ? "收起" : "展开";
});
const pageSize = 12;
let page = 1;
function hydrate() {
  const params = new URLSearchParams(location.search);
  for (const field of [input, scope, view, order, ...advanced]) {
    if (!field) continue;
    field.value = params.get(field.name) || "";
    if (field instanceof HTMLSelectElement && field.selectedIndex < 0)
      field.selectedIndex = 0;
  }
  if (!scopes.some((b) => b.dataset.scope === scope.value)) scope.value = "";
  page = Math.max(1, Number.parseInt(params.get("page") || "1", 10) || 1);
  draw(true);
}
function expand(open: boolean) {
  options.hidden = !open;
  get("#filter-actions").hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
  chips();
}
function chips() {
  const selected = (view ? [view, ...advanced] : advanced).filter(
    (f) => f.value,
  );
  toggle.querySelector("span")!.textContent = selected.length
    ? "筛选 " + selected.length
    : "筛选";
  active.hidden = !selected.length || !options.hidden;
  active.replaceChildren();
  for (const f of selected) {
    const b = document.createElement("button");
    b.type = "button";
    const distinguishYear = ["f5", "f6"].includes(f.name);
    b.textContent =
      (distinguishYear ? (f.name === "f5" ? "发表 " : "登记 ") : "") +
      f.selectedOptions[0].text +
      " ×";
    b.setAttribute("aria-label", "移除筛选 " + b.textContent.slice(0, -2));
    b.onclick = () => {
      f.value = "";
      apply();
      toggle.focus();
    };
    active.append(b);
  }
}
function draw(restore = false) {
  const q = queryFor(input.value);
  entries.toggleAttribute("data-query", !!input.value.trim());
  const mode = view?.value || "";
  const responseOnly = advanced.some(
    (f) => f.name === "f3" && f.value === "有回应",
  );
  entries.dataset.view = mode || (view && responseOnly ? "response" : "");
  const hits = rows.filter(({ data }) => matches(q, data.ids, data.search));
  const eligible = hits.filter(
    ({ data, fields }) =>
      advanced.every(
        (f) => !f.value || fields[Number(f.name.slice(1))] === f.value,
      ) &&
      (!mode ||
        (mode === "evidence" ? Number(data.evidenceCount) > 0 : data[mode])),
  );
  const filtered = eligible.filter(
    ({ fields }) => !scope.value || fields[facet] === scope.value,
  );
  for (const option of scopes) {
    const n = option.dataset.scope
      ? eligible.filter(({ fields }) => fields[facet] === option.dataset.scope)
          .length
      : eligible.length;
    option.querySelector("span")!.textContent = String(n);
  }
  const relaxation = !!hits.length && !!input.value.trim() && !filtered.length;
  const keep = get<HTMLButtonElement>("#keepQuery");
  keep.hidden = !relaxation;
  get("#empty button[type=reset]").hidden = relaxation;
  get("#empty p").textContent = relaxation
    ? "有 " +
      hits.length +
      " " +
      section.dataset.unit +
      "匹配搜索词，但不符合当前筛选条件。"
    : "换一个关键词，或清除搜索和筛选后再查。";
  if (order.value) {
    const d = order.value === "old" ? 1 : -1;
    filtered.sort(
      (a, b) =>
        d *
          (a.data.added!.localeCompare(b.data.added!) ||
            a.data.case!.localeCompare(b.data.case!)) || a.index - b.index,
    );
  }
  const hash = restore ? location.hash.slice(1) : "";
  const at = hash ? filtered.findIndex((x) => x.row.id === hash) : -1;
  const pages = Math.ceil(filtered.length / pageSize);
  page =
    at >= 0
      ? Math.floor(at / pageSize) + 1
      : Math.max(1, Math.min(page, pages));
  const start = (page - 1) * pageSize;
  const visible = filtered.slice(start, start + pageSize);
  for (const { row, data } of visible) {
    // A search for one evidence identifier should lead to that source even
    // when the paper has multiple entries. A task always opens its question.
    if (!view) continue;
    const target = evidenceTarget(q, data.ids);
    const title = row.querySelector<HTMLAnchorElement>("h2 a")!;
    title.hash = target;
    for (const link of row.querySelectorAll<HTMLAnchorElement>(
      ".proofs > a[data-kind]",
    )) {
      link.classList.toggle("matched", !!target && link.hash === "#" + target);
    }
    row.toggleAttribute("data-exact", !!target && !mode && !responseOnly);
  }
  if (
    entries.childElementCount !== visible.length ||
    visible.some((v, i) => entries.children[i] !== v.row)
  )
    entries.replaceChildren(...visible.map((x) => x.row));
  get("#top").toggleAttribute(
    "data-quiet",
    !input.value.trim() &&
      !mode &&
      !order.value &&
      !advanced.some((f) => f.value) &&
      page === 1,
  );
  const columns = get("#column-labels");
  columns.hidden = !filtered.length;
  const archive = view && scope.value === "跨领域";
  columns.children[0].textContent = archive ? "公告日期" : "主题";
  columns.children[1].textContent = view
    ? archive
      ? "论文主题"
      : "核查问题"
    : "待查问题";
  entries.hidden = !filtered.length;
  get("#empty").hidden = !!filtered.length;
  const create = get<HTMLAnchorElement>("#new-check");
  const dest = new URL(create.href);
  if (input.value.trim())
    dest.searchParams.set("paper", input.value.trim().slice(0, 500));
  else dest.search = "";
  create.href = dest.href;
  let total = "共 " + filtered.length + " " + section.dataset.unit;
  if (mode === "answered" || mode === "evidence") {
    const key = mode === "answered" ? "answered" : "evidenceCount";
    const items = filtered.reduce((sum, row) => sum + Number(row.data[key]), 0);
    total += " · " + items + (mode === "answered" ? " 项解答" : " 条证据");
  }
  count.textContent = total;
  if (pages > 1) {
    const paging = document.createElement("span");
    paging.textContent = "第 " + page + " / " + pages + " 页";
    count.append(" ", paging);
  }
  pager.hidden = pages <= 1;
  if (pages !== pageSelect.options.length) {
    pageSelect.replaceChildren(
      ...Array.from(
        { length: pages },
        (_, i) => new Option("第 " + (i + 1) + " 页", String(i + 1)),
      ),
    );
  }
  pageSelect.value = String(page);
  get(".pager label span").textContent = "共 " + pages + " 页";
  prev.disabled = page <= 1;
  next.disabled = page >= pages;
  scopes.forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.scope === scope.value)),
  );
  get("#archive").hidden =
    get<HTMLInputElement | HTMLSelectElement>("[name=f8]").value !== "跨领域";
  chips();
  const params = new URLSearchParams();
  for (const field of [input, scope, view, order, ...advanced])
    if (field?.value.trim()) params.set(field.name, field.value.trim());
  if (page > 1) params.set("page", String(page));
  const url =
    location.pathname +
    (params.size ? "?" + params.toString() : "") +
    (at >= 0 ? "#" + hash : "");
  if (url !== location.pathname + location.search + location.hash)
    history.replaceState(history.state, "", url);
  if (at >= 0) filtered[at].row.scrollIntoView({ block: "center" });
}
function apply() {
  page = 1;
  draw();
}
function go(n: number) {
  page = n;
  draw();
  count.focus({ preventScroll: true });
  get(".shortcuts").scrollIntoView({ block: "start" });
}
toggle.onclick = () => {
  expand(options.hidden);
  if (!options.hidden && toggle.matches(":focus-visible"))
    options.querySelector("select")?.focus({ preventScroll: true });
};
get("#finish-filter").onclick = () => {
  expand(false);
  toggle.focus({ preventScroll: true });
  get(".query-line").scrollIntoView({ block: "nearest" });
};
get("#keepQuery").onclick = () => {
  for (const field of [scope, view, ...advanced]) if (field) field.value = "";
  expand(false);
  apply();
  count.focus({ preventScroll: true });
  get("#top").scrollIntoView({ block: "start" });
};
form.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !options.hidden && !event.isComposing) {
    event.preventDefault();
    expand(false);
    toggle.focus();
  }
});
scopes.forEach(
  (b) =>
    (b.onclick = () => {
      scope.value = b.dataset.scope!;
      apply();
    }),
);
input.oninput = apply;
for (const f of [view, order, ...advanced]) if (f) f.onchange = apply;
form.onsubmit = (e) => {
  e.preventDefault();
  apply();
};
form.onreset = () => {
  requestAnimationFrame(() => {
    scope.value = "";
    expand(false);
    apply();
    input.focus();
  });
};
prev.onclick = () => go(page - 1);
next.onclick = () => go(page + 1);
pageSelect.onchange = () => go(Number(pageSelect.value));
window.addEventListener("popstate", hydrate);
window.addEventListener("pageshow", (e) => {
  if (e.persisted) hydrate();
});
const narrow = matchMedia("(max-width:630px)");
function hint() {
  input.placeholder = narrow.matches
    ? view
      ? "关键词或编号"
      : "任务或编号"
    : input.getAttribute("aria-label")!;
}
narrow.addEventListener("change", hint);
hint();
hydrate();
