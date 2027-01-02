import { stages, imageExtension } from "./figures.mjs";
import { imageRegion } from "./excerpt-input";
export function figureInput(form: HTMLFormElement, reset: () => void) {
  const zone = form.querySelector<HTMLElement>("#pasteArea")!;
  const picker = zone.querySelector("input")!;
  const list = zone.querySelector("ul")!;
  const notice = zone.querySelector<HTMLElement>("[role=status]")!;
  const rows = new Map<HTMLElement, { file: File; src: string; path: string; region: ReturnType<typeof imageRegion> }>();
  // Keep paths stable: removing an earlier image must not retarget a
  // hand-written excerpt or investigation-record link to a different file.
  let nextId = 1;
  let pending = 0;
  async function add(files: File[], stage = stages[0]) {
    reset();
    pending++;
    const errors = [];
    for (const file of files) {
      let src = "";
      try {
        const ext = imageExtension(
          new Uint8Array(await file.slice(0, 12).arrayBuffer()),
        );
        src = URL.createObjectURL(file);
        const img = new Image();
        img.src = src;
        img.alt = file.name;
        await img.decode();
        const li = document.createElement("li");
        const select = document.createElement("select");
        select.setAttribute("aria-label", "配图显示步骤");
        stages.forEach((s) => select.add(new Option(s, s, false, s === stage)));
        const caption = document.createElement("input");
        caption.placeholder = "图注、来源与可公开范围（必填）";
        caption.required = true;
        caption.setAttribute("aria-label", "配图说明");
        caption.maxLength = 180;
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = "移除";
        remove.onclick = () => {
          URL.revokeObjectURL(src);
          li.remove();
          rows.delete(li);
          reset();
          notice.textContent = "已移除配图";
        };
        li.append(img, select, caption, remove);
        const path = "evidence/figure-" + nextId++ + "." + ext;
        rows.set(li, { file, src, path, region: imageRegion(li, src, reset) });
        list.append(li);
      } catch {
        if (src) URL.revokeObjectURL(src);
        errors.push(file.name);
      }
    }
    pending--;
    notice.textContent = errors.length
      ? "未添加 " +
        errors.join("、") +
        "。请选择有效的 PNG、JPEG 或 WebP 图片。"
      : "已添加，共 " + rows.size + " 张配图";
  }
  picker.onchange = () => {
    void add(Array.from(picker.files!));
    picker.value = "";
  };
  zone.ondragover = (e) => e.preventDefault();
  zone.ondrop = (e) => {
    e.preventDefault();
    if (e.dataTransfer?.files.length)
      void add(Array.from(e.dataTransfer.files));
  };
  form.addEventListener("paste", (e) => {
    const files = Array.from(e.clipboardData?.files ?? []).filter((f) =>
      f.type.startsWith("image/"),
    );
    if (!files.length) return;
    e.preventDefault();
    const name = (e.target as HTMLTextAreaElement).name;
    void add(files, stages.includes(name) ? name : stages[0]);
  });
  return () => {
    if (pending) throw Error("配图还在加载，请稍后再生成草稿");
    return Array.from(rows, ([li, { region, ...row }]) => {
      const stage = li.querySelector("select")!.value;
      return {
        ...row,
        stage,
        caption: li.querySelector("input")!.value.trim(),
        excerpt: region(row.path),
      };
    });
  };
}
