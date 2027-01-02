// A case can be opened from a filtered swarm, a search, or another case.
// Skip evidence anchors within this case, but never follow history off-site.
export function caseOrigin(library, current, navigation, referrer) {
  const base = new URL("../", library);
  const entries = navigation?.entries() ?? [{ url: referrer }];
  const end = navigation?.currentEntry?.index ?? entries.length;
  for (let i = end - 1; i >= 0; i--) {
    const href = entries[i]?.url;
    if (!href) return;
    const url = new URL(href);
    if (url.origin !== base.origin || !url.pathname.startsWith(base.pathname)) return;
    if (url.pathname === current.pathname && url.search === current.search) continue;
    const list = url.pathname === library.pathname && /\/list(?:\?|$)/.test(url.hash);
    return { href: url.href, index: navigation ? i : undefined, list };
  }
}
