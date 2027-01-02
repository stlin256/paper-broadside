// The page already owns the records and their order. Attach text by ID so
// groups created before the first search also see it. Never publish a partial
// index if the page and a cached response come from different deployments.
type Entry = { id: string; text: string };
export type LoadText = () => Promise<void> | undefined;

export function textIndex(url: string, records: Entry[]): LoadText {
  let pending: Promise<void> | undefined;
  let ready = false;
  async function load() {
    const response = await fetch(url, { cache: "no-cache" });
    if (!response.ok) throw new Error(response.statusText);
    const items: Entry[] = await response.json();
    const byId = new Map(items.map(({ id, text }) => [id, text]));
    const texts = records.map(({ id }) => {
      const value = byId.get(id);
      if (!value) throw new Error("Incomplete search index");
      return value;
    });
    records.forEach((item, i) => { item.text = texts[i]; });
    ready = true;
  }
  return () => {
    if (ready) return;
    return pending ??= load().finally(() => { pending = undefined; });
  };
}
