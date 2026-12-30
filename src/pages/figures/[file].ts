import { readFileSync } from "node:fs";
import { publishedFigures } from "../../../scripts/readers.mjs";

export function getStaticPaths() {
  return Array.from(publishedFigures, ([file, path]) => ({
    params: { file },
    props: { path },
  }));
}
export const GET = ({ props }) => new Response(readFileSync(props.path));
