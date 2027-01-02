import { cases, base } from "../lib";
export function GET({ site }) {
  const paths = [
    "",
    "cases/",
    "authors/",
    "queue/",
    "lab/",
    "progress/",
    "contribute/",
    "methodology/",
    "about/",
    ...cases.map((c) => "cases/" + c.id + "/"),
  ];
  return new Response(
    '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
      paths
        .map(
          (path) =>
            "<url><loc>" + new URL(base + path, site).href + "</loc></url>",
        )
        .join("") +
      "</urlset>",
    { headers: { "Content-Type": "application/xml" } },
  );
}
