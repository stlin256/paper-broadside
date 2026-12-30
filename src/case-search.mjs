export function caseMatcher(input) {
  const q = input
    .trim()
    .toLowerCase()
    .replace(/^https?:\/\/(dx\.)?doi\.org\//, "");
  if (/^10\.\d+\//.test(q)) return ({ doi }) => doi === q;

  const link = q.match(
    /^https?:\/\/(?:www\.|export\.)?arxiv\.org\/(?:abs|pdf|html)\/([^/?#]+)\/?(?:[?#].*)?$/,
  );
  const id = link ? link[1].replace(/\.pdf$/, "") : q.replace(/^arxiv:\s*/, "");
  const arxiv = id.match(/^(\d{4})\.(\d{4,5})(v\d+)?$/);
  if (arxiv) {
    const [, date, number, version] = arxiv;
    // An unversioned link covers all revisions, but v1 must not match v10.
    const pattern = new RegExp(
      `\\b${date}\\.${number}${version ?? "(?:v\\d+)?"}\\b`,
    );
    return ({ search }) => pattern.test(search);
  }
  return ({ search }) => search.includes(q);
}
