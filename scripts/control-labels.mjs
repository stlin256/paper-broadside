import { parse } from "parse5";

const HTML_NS = "http://www.w3.org/1999/xhtml";
const SVG_NS = "http://www.w3.org/2000/svg";
const isHtml = (node) => node?.namespaceURI === HTML_NS;
const svgContainers = new Set(["svg", "g"]);
const svgTextChildren = new Set(["a", "tspan", "textpath"]);
function validSvgTarget(node) {
  let inSvgText = false;
  let closedSvgText = false;
  let seenHtml = isHtml(node);
  for (let p = node?.parentNode; p && p.tagName; p = p.parentNode) {
    if (isHtml(p)) {
      seenHtml = true;
      continue;
    }
    if (p.namespaceURI !== SVG_NS) return null;
    const tag = p.tagName.toLowerCase();
    if (seenHtml) {
      if (tag !== "foreignobject" && tag !== "a" && !svgContainers.has(tag))
        return null;
      continue;
    }
    if (tag === "text") {
      if (!closedSvgText) inSvgText = true;
    } else if (!inSvgText && !closedSvgText && svgTextChildren.has(tag)) {
      continue;
    } else if (tag === "a") {
      continue;
    } else if (svgContainers.has(tag)) {
      closedSvgText = true;
    } else {
      return null;
    }
  }
  return { inSvgText };
}
const asciiSpace = /[\t\n\f\r ]+/;
const tokens = (value) => value?.split(asciiSpace).filter(Boolean) ?? [];
const attr = (node, name) => node?.attrs?.find((a) => a.name === name)?.value;
const check = new Set(["input", "select", "textarea"]);
const labelable = new Set([...check, "button", "meter", "output", "progress"]);
const type = (node) => attr(node, "type")?.toLowerCase();
function* walk(node) {
  for (const child of node.childNodes ?? []) {
    if (!child.tagName) continue;
    yield child;
    yield* walk(child);
  }
}

const hidden = (node) =>
  attr(node, "hidden") !== undefined ||
  attr(node, "aria-hidden")?.toLowerCase() === "true";
const imageAlt = (node) =>
  isHtml(node) &&
  node.tagName === "input" &&
  type(node) === "image" &&
  attr(node, "alt")?.trim();

// A directly referenced button can name another control. Its text must not
// leak into an enclosing label, nor may option text or form values do so.
function hasText(node, reference, allowText = true, inSvgText = false) {
  if (node.nodeName === "#text") return allowText && !!node.value.trim();
  // parse5 uses scripting mode, so noscript fallback text is not displayed.
  if (
    ["style", "script"].includes(node.tagName) ||
    (isHtml(node) && ["datalist", "noscript"].includes(node.tagName))
  )
    return false;
  // A hidden IDREF target can supply text, unlike decorative descendants
  // of an otherwise visible label.
  if (hidden(node) && !(reference && hidden(reference))) return false;
  if (
    node === reference &&
    (attr(node, "aria-label")?.trim() || imageAlt(node))
  )
    return true;
  if (
    isHtml(node) &&
    labelable.has(node.tagName) &&
    !(node === reference && node.tagName === "button")
  )
    return false;
  // Static primary-token heuristic for explicit icon roles (does not resolve
  // unknown fallback role chains such as role="unknown img").
  if (
    tokens(attr(node, "role")?.toLowerCase())[0] === "img" &&
    attr(node, "aria-label")?.trim()
  )
    return true;
  if (isHtml(node) && node.tagName === "img")
    return !!attr(node, "alt")?.trim();
  let childAllowText = true;
  let childInSvgText = false;
  if (!isHtml(node)) {
    if (node.namespaceURI !== SVG_NS) return false;
    const tag = node.tagName.toLowerCase();
    // Only rendered SVG text subtrees, <title>, and <foreignObject> allow
    // text children; <tspan>/<textPath> require an enclosing SVG <text>.
    if (tag === "text") {
      childAllowText = true;
      childInSvgText = true;
    } else if (tag === "tspan" || tag === "textpath") {
      if (!inSvgText) return false;
      childAllowText = true;
      childInSvgText = true;
    } else if (tag === "title" || tag === "foreignobject") {
      childAllowText = true;
    } else if (tag === "a") {
      childAllowText = inSvgText;
      childInSvgText = inSvgText;
    } else if (svgContainers.has(tag)) {
      childAllowText = false;
    } else {
      return false;
    }
  }
  return node.childNodes?.some((child) =>
    hasText(child, reference, childAllowText, childInSvgText),
  );
}

// Inspect static HTML structure, IDs, headings, image alt and control labels
// in one parse5 pass. Does not compute the full browser accessibility tree.
export function inspectPage(html) {
  const doc = parse(html);
  const htmlNode = doc.childNodes?.find(
    (node) => isHtml(node) && node.tagName === "html",
  );
  const lang = attr(htmlNode, "lang")?.trim() || "";
  const nodes = [...walk(doc)];
  const ids = new Map();
  const duplicateIds = new Set();
  const labelled = new Set();
  const headings = [];
  const missingAltImgs = [];
  const hrefs = new Set();
  const canLabel = (node) =>
    isHtml(node) &&
    labelable.has(node.tagName) &&
    !(node.tagName === "input" && type(node) === "hidden");
  for (const node of nodes) {
    const id = attr(node, "id");
    if (id) {
      // Both label[for] and IDREFs resolve to the first element in tree order.
      if (ids.has(id)) duplicateIds.add(id);
      else ids.set(id, node);
    }
    if (isHtml(node)) {
      if (/^h[1-6]$/.test(node.tagName)) headings.push(Number(node.tagName[1]));
      else if (node.tagName === "img" && attr(node, "alt") === undefined)
        missingAltImgs.push(
          attr(node, "src") ? "img[src=" + attr(node, "src") + "]" : "img",
        );
      else if (node.tagName === "a") {
        const href = attr(node, "href");
        if (href !== undefined) hrefs.add(href);
      }
    }
  }
  for (const label of nodes) {
    if (!isHtml(label) || label.tagName !== "label") continue;
    const id = attr(label, "for");
    const children = [...walk(label)];
    const target = id === undefined ? children.find(canLabel) : ids.get(id);
    if (!target || !canLabel(target)) continue;
    // A hidden group may be revealed with its control (e.g. privacy consent).
    if (hidden(label) && !children.includes(target)) continue;
    if (label.childNodes.some((child) => hasText(child))) labelled.add(target);
  }
  const unnamed = nodes
    .filter((node) => {
      if (!isHtml(node) || !check.has(node.tagName) || !canLabel(node))
        return false;
      if (
        node.tagName === "input" &&
        ["button", "submit", "reset"].includes(type(node))
      )
        return false;
      if (
        labelled.has(node) ||
        imageAlt(node) ||
        attr(node, "aria-label")?.trim() ||
        attr(node, "title")?.trim()
      )
        return false;
      const refs = tokens(attr(node, "aria-labelledby"));
      return !refs.some((id) => {
        const target = ids.get(id);
        if (!target) return false;
        const ctx = validSvgTarget(target);
        return ctx && hasText(target, target, true, ctx.inSvgText);
      });
    })
    .map(
      (node) =>
        node.tagName +
        (attr(node, "id")
          ? "#" + attr(node, "id")
          : attr(node, "name")
            ? "[name=" + attr(node, "name") + "]"
            : ""),
    );
  return {
    lang,
    ids: new Set(ids.keys()),
    duplicateIds: [...duplicateIds],
    headings,
    missingAltImgs,
    hrefs,
    unnamed,
  };
}

export function inspectControls(html) {
  const { unnamed, duplicateIds } = inspectPage(html);
  return { unnamed, duplicateIds };
}

export function unnamedControls(html) {
  return inspectPage(html).unnamed;
}
