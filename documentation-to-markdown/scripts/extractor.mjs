import { parseHTML } from 'linkedom';
import { Defuddle } from 'defuddle/node';

export function detectFormat(document) {
  const generator = document.querySelector('meta[name="generator"]')?.getAttribute('content')?.toLowerCase() ?? '';
  if (generator.includes('mkdocs')) return 'mkdocs';
  if (generator.includes('sphinx')) return 'sphinx';
  if (document.querySelector('article.md-content__inner') || document.querySelector('.md-content')) return 'mkdocs';
  if (
    document.querySelector('div[itemprop="articleBody"]')
    || document.querySelector('.wy-nav-side')
    || document.querySelector('.toctree-l1')
  ) {
    return 'sphinx';
  }
  return 'generic';
}

export const EXTRACTION_PROFILES = {
  mkdocs: { contentSelector: 'article.md-content__inner', removeHiddenElements: false },
  sphinx: { contentSelector: 'div[itemprop="articleBody"]', removeHiddenElements: false },
  generic: {},
};

export function documentTitle(document) {
  return document.querySelector('title')?.textContent?.replace(/\s+/g, ' ').trim() || null;
}

export async function extractPage(detectedDocument, html, finalUrl, { defuddleFn = Defuddle, debug = false } = {}) {
  const format = detectFormat(detectedDocument);
  const fallbackTitle = documentTitle(detectedDocument);
  let result;
  try {
    const { document: freshDocument } = parseHTML(html);
    const options = {
      markdown: true,
      useAsync: false,
      standardize: true,
      ...EXTRACTION_PROFILES[format],
      ...(debug ? { debug: true } : {}),
    };
    result = await defuddleFn(freshDocument, finalUrl, options);
  } catch (error) {
    return { ok: false, format, code: 'extract_error', message: String(error?.message ?? error), title: fallbackTitle };
  }
  const markdown = typeof result?.content === 'string' ? result.content.trim() : '';
  if (!markdown) {
    return { ok: false, format, code: 'extract_empty', message: 'Defuddle returned empty markdown', title: fallbackTitle };
  }
  return {
    ok: true,
    format,
    title: result.title?.trim() || fallbackTitle || null,
    markdown,
  };
}
