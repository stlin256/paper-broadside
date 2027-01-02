import sharp from "sharp";
import { navIcons, sectionIcons } from "../../ui-assets";
import { trials } from "../../revisions.mjs";

// Only resize site artwork. Evidence figures and original public URLs stay intact.
const widths = new Map<string, number>([
  ...sectionIcons.map((name): [string, number] => ["icons/" + name, 72]),
  ...trials.map(([name]): [string, number] => ["checks/" + name, 148]),
  ["doi", 150], ["lookout", 144], ["captain", 220], ["star-penguin", 392],
  ["aihubmix-480", 480], ["aihubmix-960", 960],
]);

export function getStaticPaths() {
  return ["nav", ...widths.keys()].map((asset) => ({ params: { asset } }));
}

async function navigation() {
  const size = 48;
  const background = { r: 0, g: 0, b: 0, alpha: 0 };
  const tiles = await Promise.all(navIcons.map(async (name, i) => ({
    input: await sharp("public/icons/" + name + ".webp")
      .resize(size, size, { fit: "contain", background }).png().toBuffer(),
    left: i * size, top: 0,
  })));
  return sharp({ create: { width: size * tiles.length, height: size, channels: 4, background } })
    .composite(tiles);
}

export async function GET({ params: { asset } }: { params: { asset: string } }) {
  const source = asset.replace(/-\d+$/, "");
  const image = asset === "nav" ? await navigation()
    : sharp("public/" + source + ".webp").resize({ width: widths.get(asset), withoutEnlargement: true });
  const bytes = await image.webp({ quality: 86, effort: 5 }).toBuffer();
  return new Response(new Uint8Array(bytes), { headers: { "Content-Type": "image/webp" } });
}
