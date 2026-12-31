// Draw from the same record and calculation state that are on screen.
export function savePoster(card: HTMLElement, url: URL) {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d")!;
  const id = card.dataset.case!;
  const text = (selector: string) =>
    card.querySelector<HTMLElement>(selector)?.textContent?.trim() || "";
  const canonical = document.querySelector<HTMLLinkElement>(
    'link[rel="canonical"]',
  );
  const record = new URL(canonical?.href || url.href);
  record.search = url.search;
  record.hash = url.hash;

  function draw() {
    let y = 58;
    ctx.fillStyle = "#f8f7f4";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.textBaseline = "top";
    const olive = "#505b3f";
    const muted = "#56564f";
    function block(
      value: string,
      size: number,
      bold = false,
      color = "#242420",
      gap = 26,
      balance = false,
    ) {
      if (!value) return;
      ctx.font =
        (bold ? "700 " : "400 ") +
        size +
        'px "PingFang SC",system-ui,sans-serif';
      ctx.fillStyle = color;
      const measure = (s: string) => ctx.measureText(s).width;
      const width = 952;
      const chars = value.replace(/\s+/g, " ").trim();
      const length = measure(chars);
      const preferred = balance
        ? Math.min(width, length / Math.ceil(length / width) + size * 0.75)
        : width;
      // Keep numbers and identifiers together, including their punctuation.
      const tokens =
        chars.match(/[A-Za-z0-9]+(?:[.\-_/][A-Za-z0-9]+)*%?|./gu) || [];
      let line = "";
      function flush() {
        ctx.fillText(line.trimEnd(), 64, y, width);
        y += Math.round(size * 1.48);
        line = "";
      }
      for (const token of tokens) {
        if (
          line &&
          measure(line + token) > preferred &&
          !/^[。，、；：？！）》”]/.test(token)
        )
          flush();
        if (token === " " && !line) continue;
        if (measure(token) > width) {
          for (const char of token) {
            if (measure(line + char) > width) flush();
            line += char;
          }
        } else line += token;
      }
      if (line) flush();
      y += gap;
    }
    block(
      "Paper Broadside    /    论文核查    ·    " + id,
      29,
      true,
      olive,
      34,
    );
    block(card.dataset.heading || text("h1"), 54, true, "#242420", 24, true);
    block(text(".verdict") || text("[data-intro]"), 35);
    if (card.dataset.demo) {
      block(
        text(".lab label") + "　·　" + text("[data-note]"),
        30,
        false,
        muted,
        14,
      );
      block(
        Array.from(
          card.querySelectorAll("output b"),
          (e) => e.textContent,
        ).join("   /   "),
        36,
        true,
        olive,
        10,
      );
      block(text("output small"), 28, false, muted);
    }
    ctx.fillStyle = "#d6a342";
    ctx.fillRect(64, y, 72, 7);
    y += 30;
    block(text("[data-limit] strong"), 32, true, olive, 6);
    block(text("[data-limit] p"), 32, false, muted, 34);
    ctx.fillStyle = "#dad9d2";
    ctx.fillRect(64, y, 952, 2);
    y += 24;
    block(text(".paper-ref").replace(/\s*↗$/, ""), 26, true, muted, 12);
    for (const node of card.querySelectorAll<HTMLElement>("[data-citation]")) {
      block(
        node.querySelector("span")?.innerText + " · " + node.dataset.citation,
        24,
        true,
        olive,
        4,
      );
    }
    y += 10;
    block(record.href, 22, false, muted, 8);
    return Math.ceil(y + 40);
  }
  canvas.width = 1080;
  canvas.height = draw();
  draw();
  const a = document.createElement("a");
  a.download = id + ".png";
  a.href = canvas.toDataURL("image/png");
  a.click();
}
