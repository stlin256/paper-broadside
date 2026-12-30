// Lay out the same text the reader sees. No screenshots or third-party assets.
export function savePoster(card: HTMLElement, url: URL) {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d")!;
  const id = url.pathname.split("/").filter(Boolean).at(-1)!;
  const text = (selector: string) =>
    card.querySelector<HTMLElement>(selector)?.innerText.trim() || "";
  function draw() {
    let y = 75;
    ctx.fillStyle = "#f8f7f4";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#d6a342";
    ctx.fillRect(64, 38, 84, 8);
    ctx.textBaseline = "top";
    function block(
      value: string,
      size: number,
      bold = false,
      color = "#242420",
    ) {
      ctx.font =
        (bold ? "700 " : "400 ") +
        size +
        'px "PingFang SC",system-ui,sans-serif';
      ctx.fillStyle = color;
      let line = "";
      for (const char of value) {
        if (char === "\n" || ctx.measureText(line + char).width > 952) {
          ctx.fillText(line, 64, y);
          y += size * 1.48;
          line = "";
        }
        if (char !== "\n") line += char;
      }
      ctx.fillText(line, 64, y);
      y += size * 1.48 + 26;
    }
    block(
      "岸舰导弹    /    Paper Broadside    ·    " + id,
      29,
      true,
      "#505b3f",
    );
    block(text("h1"), 56, true);
    block(text("p"), 36);
    if (card.dataset.demo) {
      block(text("label") + "  ·  " + text("[data-note]"), 30);
      block(
        Array.from(
          card.querySelectorAll("output b"),
          (e) => e.textContent,
        ).join("    /    "),
        36,
        true,
        "#505b3f",
      );
    }
    block(text("aside"), 32, false, "#4c4b46");
    block(url.href, 23);
    return Math.ceil(y + 32);
  }
  canvas.width = 1080;
  canvas.height = draw();
  draw();
  const a = document.createElement("a");
  a.download = id + ".png";
  a.href = canvas.toDataURL("image/png");
  a.click();
}
