import { zipSync, strToU8 } from "fflate";
export function manifest(files) {
  // Keep sibling imports and relative links working, even when a fallback name
  // would otherwise take the name of a later attachment.
  const names = files.map((file) => file.name.normalize("NFC"));
  const originals = new Set(names.map((name) => name.toLowerCase()));
  const seen = new Set();
  const device = /^(?:con|prn|aux|nul|(?:com|lpt)[1-9¹²³]) *(?:\.|$)/i;
  let next = 1;
  return files.map((file, i) => {
    const name = names[i]
      .replace(/[\x00-\x1f<>:"/\\|?*#%\[\]()`]/g, "_")
      .replace(/[. ]+$/g, "");
    let safe = name;
    if (
      !name ||
      name !== names[i] ||
      name.startsWith(".") ||
      device.test(name) ||
      seen.has(name.toLowerCase())
    ) {
      do {
        safe = next++ + "-" + (name || "file");
      } while (originals.has(safe.toLowerCase()));
    }
    seen.add(safe.toLowerCase());
    return { file, path: "evidence/" + safe };
  });
}
export function markdown(text, items) {
  return items.length
    ? text +
        "\n\n## 证据附件\n\n" +
        items
          .map(
            ({ file, path }) =>
              "- [" +
              path.slice(9) +
              "](" +
              path.split("/").map(encodeURIComponent).join("/") +
              ") · " +
              file.size +
              " bytes",
          )
          .join("\n")
    : text;
}
export async function pack(folder, text, items) {
  const root = "submissions/" + folder + "/";
  const files = { [root + "README.md"]: strToU8(text) };
  for (const { file, path } of items)
    files[root + path] = new Uint8Array(await file.arrayBuffer());
  return zipSync(files, { level: 0 });
}
