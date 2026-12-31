import { describe, fileType } from "./attachments.mjs";
import {
  loadSyntax,
  parseTable,
  readText,
  renderMarkdown,
} from "./preview.mjs";

type Attachment = {
  name: string;
  kind: string;
  ext: string;
  label: string;
  local?: File;
  url?: string;
  raw?: string;
  evidence?: string;
  snapshot?: string;
};

function sizeLabel(bytes: number) {
  return bytes < 1024 ? bytes + " B" : (bytes / 1024).toFixed(1) + " KB";
}

// Locate the cited lines in the rendered text without breaking multiline tokens.
function markLines(pre: HTMLElement, start: number, end: number) {
  const nodes = document.createTreeWalker(pre, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  let offset = 0;
  for (let node = nodes.nextNode(); node; node = nodes.nextNode()) {
    const next = offset + node.textContent!.length;
    if (offset <= start && start < next) range.setStart(node, start - offset);
    if (end <= next) {
      range.setEnd(node, end - offset);
      const mark = document.createElement("mark");
      mark.append(range.extractContents());
      range.insertNode(mark);
      return;
    }
    offset = next;
  }
}

function sourceView(
  text: string,
  file: Attachment,
  syntax?: typeof import("./highlight.mjs"),
) {
  const pre = document.createElement("pre");
  const display = text.replace(/\r\n?/g, "\n");
  const highlighted = syntax?.highlight(display, file.ext);
  if (highlighted) {
    const code = document.createElement("code");
    code.className = "language-" + file.ext;
    code.innerHTML = highlighted;
    pre.append(code);
  } else pre.textContent = display;
  const lines = display.replace(/\n$/, "").split("\n");
  if (/^(txt|md|markdown|log)$/.test(file.ext)) pre.className = "wrap-text";
  else if (lines.length <= 10000) {
    pre.dataset.lines = lines.map((_, i) => i + 1).join("\n");
    const range = file.url?.match(/#L(\d+)(?:-L(\d+))?$/);
    if (range) {
      const start = Number(range[1]) - 1,
        end = Number(range[2] || range[1]);
      if (start >= 0 && start < lines.length && end > start) {
        const from = start ? lines.slice(0, start).join("\n").length + 1 : 0;
        const to = lines.slice(0, end).join("\n").length;
        if (to > from) markLines(pre, from, to);
      }
    }
  }
  return pre;
}

function tableView(rows: string[][]) {
  const table = document.createElement("table");
  const head = table.createTHead(),
    body = table.createTBody();
  rows.forEach((values, i) => {
    const tr = (i === 0 ? head : body).insertRow();
    for (const value of values) {
      const cell = document.createElement(i === 0 ? "th" : "td");
      cell.textContent = value;
      tr.append(cell);
    }
  });
  return table;
}

export function initReader(root: HTMLElement) {
  const find = <T extends HTMLElement = HTMLElement>(selector: string) =>
    root.querySelector<T>(selector)!;
  const reader = find(".file-reader"),
    list = find(".file-list"),
    body = find(".file-body");
  const picker = find<HTMLSelectElement>(".file-picker");
  picker.onchange = () => select(picker.selectedIndex);
  const dialog = find<HTMLDialogElement>("dialog"),
    expand = find("button[data-expand]");
  const source = find<HTMLAnchorElement>("[data-source]"),
    download = find<HTMLAnchorElement>("[data-download]");
  const raw = find("[data-raw]"),
    copy = find("[data-copy]"),
    foot = find(".file-foot");
  const evidence = find<HTMLAnchorElement>("[data-evidence-link]");
  let files: Attachment[] = [];
  let current: AbortController | undefined;
  let objectURL: string | undefined;

  function reset() {
    current?.abort();
    if (objectURL) URL.revokeObjectURL(objectURL);
    objectURL = undefined;
    body.replaceChildren();
    copy.hidden = raw.hidden = download.hidden = true;
    copy.onclick = raw.onclick = null;
    copy.textContent = "复制";
    download.removeAttribute("href");
  }

  function message(content: string) {
    const p = document.createElement("p");
    p.className = "file-message";
    p.textContent = content;
    body.replaceChildren(p);
  }

  function markdownView(html: string, file: Attachment) {
    const article = document.createElement("div");
    article.className = "file-markdown";
    // The attachment sits under the page heading and its own reader heading.
    article.innerHTML = html.replace(
      /<(\/?)h([1-6])(?=[\s>])/gi,
      (_, end, depth) => "<" + end + "h" + Math.min(6, Number(depth) + 2),
    );
    for (const link of article.querySelectorAll("a")) {
      try {
        const target = new URL(link.getAttribute("href")!, file.url);
        if (!["https:", "http:"].includes(target.protocol)) throw new Error();
        link.href = target.href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        const i = files.findIndex((f) => f.url === link.href);
        if (i >= 0)
          link.onclick = (event) => {
            if (event.ctrlKey || event.metaKey || event.shiftKey) return;
            event.preventDefault();
            select(i);
            body.focus({ preventScroll: true });
          };
      } catch {
        link.replaceWith(...link.childNodes);
      }
    }
    return article;
  }

  function show(node: HTMLElement) {
    body.replaceChildren(node);
    body.scrollTo(0, 0);
    const mark = node.querySelector("mark");
    if (mark)
      body.scrollTop =
        mark.getBoundingClientRect().top -
        body.getBoundingClientRect().top -
        24;
  }

  async function showText(file: Attachment, signal: AbortSignal) {
    const text = await readText(file, signal);
    if (signal.aborted) return;
    const { ext } = file;
    const syntax = /^(md|markdown|txt|log|csv|tsv|bib)$/.test(ext)
      ? undefined
      : await loadSyntax();
    if (signal.aborted) return;
    const original = () => sourceView(text, file, syntax);
    let preview: HTMLElement | undefined;
    let info = text
      ? text.replace(/\n$/, "").split("\n").length + " 行"
      : "空文件";
    const language = syntax?.languageName(ext);
    if (language) info = language + " · " + info;
    if (/^(md|markdown)$/.test(ext)) {
      const html = await renderMarkdown(text);
      if (signal.aborted) return;
      preview = markdownView(html, file);
    } else if (/^(csv|tsv)$/.test(ext)) {
      const rows = await parseTable(text, ext);
      if (signal.aborted) return;
      if (rows?.length) {
        preview = tableView(rows);
        info = rows.length - 1 + " 行数据 · " + rows[0].length + " 列";
      } else info += " · 以原文显示";
    } else if (ext === "json") {
      try {
        preview = sourceView(
          JSON.stringify(JSON.parse(text), null, 2),
          file,
          syntax,
        );
      } catch {
        info += " · 以原文显示";
      }
    }
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    objectURL = URL.createObjectURL(blob);
    download.href = objectURL;
    download.download = file.name;
    download.hidden = !!file.local;
    foot.textContent += " · " + sizeLabel(blob.size) + " · " + info;
    show(preview || original());
    if (preview) {
      raw.hidden = false;
      raw.textContent = "原文";
      raw.onclick = () => {
        const isPreview = body.firstChild === preview;
        show(isPreview ? original() : preview);
        raw.textContent = isPreview ? "预览" : "原文";
      };
    }
    copy.hidden = false;
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(text);
        if (!signal.aborted) copy.textContent = "已复制";
      } catch {
        if (!signal.aborted) {
          show(original());
          window.getSelection()?.selectAllChildren(body);
          copy.textContent = "请手动复制";
          raw.textContent = "预览";
        }
      }
    };
  }

  async function select(index: number) {
    reset();
    const file = files[index];
    picker.selectedIndex = index;
    current = new AbortController();
    const { signal } = current;
    for (const [i, button] of Array.from(list.children).entries())
      button.setAttribute("aria-pressed", String(index === i));
    const active = list.children[index] as HTMLElement;
    // Only scroll the file list, never move the surrounding page on load.
    if (
      active.offsetTop < list.scrollTop ||
      active.offsetTop + active.offsetHeight >
        list.scrollTop + list.clientHeight
    )
      list.scrollTop = active.offsetTop - 8;
    if (
      active.offsetLeft < list.scrollLeft ||
      active.offsetLeft + active.offsetWidth >
        list.scrollLeft + list.clientWidth
    )
      list.scrollLeft = active.offsetLeft - 8;
    const filename = find("[data-filename]");
    filename.textContent =
      file.kind === "link" || file.name.length > 55 ? file.label : file.name;
    filename.title = file.name;
    source.hidden = !file.url;
    if (file.url) source.href = file.url;
    evidence.hidden = !file.evidence;
    evidence.textContent = file.evidence || "";
    evidence.href = "#" + file.evidence;
    foot.textContent = file.local
      ? "本地文件"
      : file.snapshot
        ? "登记版本 · " + file.url!.split("/blob/")[1].slice(0, 8)
        : new URL(file.url!).hostname;
    if (file.kind === "link") {
      message(
        file.local
          ? "此格式暂不支持预览，仍会随投稿包一起下载。"
          : "此附件为外部链接，请打开原件查看。",
      );
      if (file.local) foot.textContent += " · " + sizeLabel(file.local.size);
      return;
    }
    if (file.kind === "text") {
      message("正在读取附件…");
      try {
        await showText(file, signal);
      } catch (error) {
        if (signal.aborted) return;
        message(
          (error instanceof RangeError ? "文本超过 1 MB。" : "无法读取附件。") +
            (file.local ? "仍会随投稿包一起下载。" : "请打开原件查看。"),
        );
      }
      return;
    }
    const pdf = file.kind === "pdf";
    if (file.local) {
      objectURL = URL.createObjectURL(
        file.local.slice(
          0,
          file.local.size,
          pdf ? "application/pdf" : "image/" + file.ext,
        ),
      );
      foot.textContent += " · " + sizeLabel(file.local.size);
    }
    const media = pdf
      ? document.createElement("iframe")
      : document.createElement("img");
    if (media instanceof HTMLImageElement) media.alt = file.label;
    else if (!file.local) foot.textContent += " · 未显示时请打开原件";
    media.title = file.label;
    media.referrerPolicy = "no-referrer";
    media.onerror = () => {
      if (!signal.aborted)
        message(file.local ? "无法预览此文件。" : "无法预览，请打开原件查看。");
    };
    media.src = objectURL || file.raw!;
    show(media);
  }

  // A shared evidence URL should open its own local snapshot. External
  // resources still require an explicit click, including on history changes.
  function followEvidence(initial = false) {
    const target = /^#(?:reader-)?(EVID-\d{6})$/.exec(location.hash)?.[1];
    const matched = target && files.some((file) => file.evidence === target);
    if (
      !initial &&
      (!matched || files[picker.selectedIndex]?.evidence === target)
    )
      return;
    const index = files.findIndex(
      (file) =>
        (!matched || file.evidence === target) && (file.local || file.snapshot),
    );
    if (index >= 0) return void select(index);
    reset();
    picker.selectedIndex = -1;
    for (const button of list.children)
      button.setAttribute("aria-pressed", "false");
    find("[data-filename]").textContent = matched ? target : "附件阅读器";
    evidence.hidden = source.hidden = true;
    foot.textContent = "";
    message("请选择附件，选中后会从原站加载。");
  }

  function populate(items: Attachment[]) {
    reset();
    files = items;
    root.hidden = reader.hidden = !files.length;
    list.replaceChildren();
    picker.replaceChildren();
    find("[data-count]").textContent = String(files.length);
    files.forEach((file, i) => {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.type =
        file.kind === "link" ? "链接" : file.ext.toUpperCase();
      button.textContent = file.label;
      button.title = file.name;
      button.onclick = () => select(i);
      list.append(button);
      picker.add(
        new Option(i + 1 + " / " + files.length + "　" + file.label, String(i)),
      );
    });
    if (!files.length) return;
    followEvidence(true);
  }

  function move(target: HTMLElement) {
    const offsets = [list, body].map((el) => [el.scrollLeft, el.scrollTop]);
    if (target.moveBefore) target.moveBefore(reader, null);
    else target.append(reader);
    [list, body].forEach((el, i) => el.scrollTo(offsets[i][0], offsets[i][1]));
  }
  function collapse() {
    if (!dialog.open) return;
    move(root);
    dialog.close();
    root.style.minHeight = "";
    expand.textContent = "展开阅读";
    expand.focus({ preventScroll: true });
  }
  expand.onclick = () => {
    if (dialog.open) return collapse();
    root.style.minHeight = root.offsetHeight + "px";
    dialog.showModal();
    move(dialog);
    expand.textContent = "收起";
    expand.focus({ preventScroll: true });
  };
  dialog.oncancel = (event) => {
    event.preventDefault();
    collapse();
  };
  evidence.onclick = collapse;

  if (root.dataset.files) {
    populate(
      JSON.parse(root.dataset.files).map((file: Attachment) => ({
        ...file,
        ...describe(file.url!),
      })),
    );
    addEventListener("hashchange", () => followEvidence());
    addEventListener("pageshow", (event) => {
      if (event.persisted) followEvidence();
    });
    for (const link of document.querySelectorAll<HTMLAnchorElement>(
      ".openFiles",
    )) {
      link.onclick = () => {
        const i = files.findIndex(
          (file) => file.evidence === link.dataset.evidence,
        );
        if (
          i >= 0 &&
          files[picker.selectedIndex]?.evidence !== link.dataset.evidence
        )
          select(i);
      };
    }
  } else {
    const input = document.querySelector<HTMLInputElement>("#proof")!;
    input.addEventListener("change", () =>
      populate(
        Array.from(input.files!, (local) => ({
          local,
          name: local.name,
          label: local.name,
          ...fileType(local.name),
        })),
      ),
    );
  }
}
