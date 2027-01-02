import { excerptBlock, markRange, region } from "./excerpts.mjs";

function clone(id: string) {
  return document.querySelector<HTMLTemplateElement>(id)!.content.cloneNode(true);
}
function meta(parent: HTMLElement) {
  const el = parent.querySelector<HTMLElement>("[data-meta]")!;
  el.append(clone("#clipMeta"));
  const value = (key: string) => el.querySelector<HTMLInputElement>("[data-" + key + "]")!.value.trim();
  return () => ({ role:value("role"), source:value("source"), location:value("location"), note:value("note") });
}

export function excerptInput(form: HTMLFormElement) {
  const builder = form.querySelector<HTMLDetailsElement>("#excerptBuilder")!;
  const list = form.querySelector<HTMLDetailsElement>("#excerptList")!;
  const target = list.querySelector("textarea")!;
  const read = meta(builder);
  const quote = builder.querySelector("textarea")!;
  const status = builder.querySelector<HTMLElement>("[role=status]")!;
  const clear = () => {
    for (const field of builder.querySelectorAll<HTMLInputElement>("input,textarea")) field.value = "";
    status.textContent = "";
  };
  builder.querySelector<HTMLButtonElement>("#clearExcerpt")!.onclick = clear;
  builder.querySelector<HTMLButtonElement>("#highlight")!.onclick = () => {
    try {
      quote.value = markRange(quote.value,quote.selectionStart,quote.selectionEnd);
      status.textContent = "已标出重点，请核对前后文。";
    } catch(e) {status.textContent = (e as Error).message;}
  };
  builder.querySelector<HTMLButtonElement>("#addExcerpt")!.onclick = () => {
    try {
      const block = excerptBlock({
        kind: builder.querySelector<HTMLSelectElement>("[data-kind]")!.value,
        ...read(), text: quote.value,
      });
      target.value = [target.value.trim(),block].filter(Boolean).join("\n\n");
      target.dispatchEvent(new Event("input",{bubbles:true}));
      list.open = true;
      clear();
      status.textContent = "已加入下方草稿，可以继续添加。";
    } catch(e) {status.textContent = (e as Error).message;}
  };
  return () => {
    if ([...builder.querySelectorAll<HTMLInputElement>("input,textarea")].some(field=>field.value.trim())) {
      builder.open = true;
      throw Error("还有编辑中的内容，请点击「加入摘抄」或清空编辑区");
    }
    return target.value.trim();
  };
}

export function imageRegion(li: HTMLElement, src: string, changed: () => void) {
  li.append(clone("#regionEditor"));
  const enabled = li.querySelector<HTMLInputElement>("[data-enable]")!;
  const panel = li.querySelector("fieldset")!;
  const read = meta(panel);
  const frame = panel.querySelector<HTMLElement>(".regionPic")!;
  frame.querySelector("img")!.src = src;
  const overlay = frame.querySelector("span")!;
  const inputs = [...panel.querySelectorAll<HTMLInputElement>("[data-coord]")];
  const stage = li.querySelector("select")!;
  let previousStage = stage.value;
  enabled.onchange = () => {
    panel.disabled = panel.hidden = !enabled.checked;
    if (enabled.checked) {
      previousStage = stage.value;
      stage.value = "全程显示";
    } else {
      stage.value = previousStage;
    }
    stage.disabled = enabled.checked;
  };
  function render() {
    try {
      const [x,y,w,h] = region(inputs.map(el=>el.value));
      Object.assign(overlay.style,{left:x+"%",top:y+"%",width:w+"%",height:h+"%"});
      overlay.hidden = false;
    } catch {overlay.hidden = true;}
  }
  for (const input of inputs) input.oninput = render;
  function position(e: PointerEvent) {
    const r = frame.getBoundingClientRect();
    const pct = (value:number) => Math.round(10000 * Math.max(0,Math.min(1,value)))/100;
    return [pct((e.clientX-r.left)/r.width),pct((e.clientY-r.top)/r.height)];
  }
  let start: number[] | undefined;
  frame.onpointerdown = e => {
    if(!e.isPrimary || e.button!==0) return;
    frame.setPointerCapture(e.pointerId);
    start = position(e);
    changed();
  };
  function drag(e:PointerEvent) {
    if (!start || !frame.hasPointerCapture(e.pointerId)) return;
    const [x,y] = position(e);
    const [a,b] = start;
    [Math.min(a,x),Math.min(b,y),Math.abs(x-a),Math.abs(y-b)].forEach((n,i)=>inputs[i].value=n.toFixed(2));
    render();
  }
  frame.onpointermove = drag;
  frame.onpointerup = e => {drag(e);start=undefined;};
  frame.onlostpointercapture = () => {start=undefined;};
  return (path:string) => enabled.checked ? excerptBlock({
    kind:"图片", ...read(), path, box:inputs.map(el=>el.value),
  }) : "";
}
