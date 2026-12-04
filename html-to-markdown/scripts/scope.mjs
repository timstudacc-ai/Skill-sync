const DOCUMENT_EXTENSIONS = new Set(['.html', '.htm']);

export function parseHttpUrl(raw, base) {
  let url;
  try {
    url = new URL(raw, base);
  } catch {
    return null;
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
  url.hash = '';
  return url;
}

export function extensionOf(pathname) {
  const segment = pathname.slice(pathname.lastIndexOf('/') + 1);
  const match = segment.match(/\.([A-Za-z0-9]+)$/);
  return match ? `.${match[1].toLowerCase()}` : null;
}

export function descendantPrefix(url) {
  const pathname = url.pathname;
  if (pathname.endsWith('/')) return pathname;
  const ext = extensionOf(pathname);
  if (ext && DOCUMENT_EXTENSIONS.has(ext)) return `${pathname.slice(0, -ext.length)}/`;
  return `${pathname}/`;
}

export function isInScope(url, root) {
  if (url.origin !== root.origin) return false;
  if (url.href === root.href) return true;
  return url.pathname.startsWith(descendantPrefix(root));
}

export function isDocumentCandidate(url) {
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return false;
  if (url.search) return false;
  if (url.pathname.endsWith('/')) return true;
  const ext = extensionOf(url.pathname);
  return ext === null || DOCUMENT_EXTENSIONS.has(ext);
}

export function anchorText(anchor) {
  return (anchor.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 200);
}

export function extractLinks(document, pageUrl) {
  const links = [];
  const seen = new Set();
  for (const anchor of document.querySelectorAll('a[href]')) {
    const raw = anchor.getAttribute('href');
    if (!raw) continue;
    const trimmed = raw.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const resolved = parseHttpUrl(trimmed, pageUrl.href);
    if (!resolved) continue;
    if (resolved.href === pageUrl.href) continue;
    if (!isDocumentCandidate(resolved)) continue;
    if (seen.has(resolved.href)) continue;
    seen.add(resolved.href);
    links.push({ url: resolved, label: anchorText(anchor) });
  }
  return links;
}
