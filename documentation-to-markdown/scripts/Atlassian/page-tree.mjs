import { Defuddle } from 'defuddle/node';
import { convertDocumentationCategory } from '../index.mjs';

const IDENT_START = /[A-Za-z_$]/;
const IDENT_PART = /[A-Za-z0-9_$]/;

class LiteralParser {
  constructor(source, position = 0) {
    this.source = source;
    this.position = position;
  }

  skipTrivia() {
    const { source } = this;
    let progressed = true;
    while (progressed) {
      progressed = false;
      while (this.position < source.length && /\s/.test(source[this.position])) {
        this.position += 1;
        progressed = true;
      }
      if (source.startsWith('//', this.position)) {
        const end = source.indexOf('\n', this.position);
        this.position = end === -1 ? source.length : end + 1;
        progressed = true;
        continue;
      }
      if (source.startsWith('/*', this.position)) {
        const end = source.indexOf('*/', this.position + 2);
        if (end === -1) throw new Error('Unterminated block comment in embedded state');
        this.position = end + 2;
        progressed = true;
      }
    }
  }

  expect(char) {
    if (this.source[this.position] !== char) {
      throw new Error(`Expected "${char}" at offset ${this.position}`);
    }
    this.position += 1;
  }

  parseValue() {
    this.skipTrivia();
    const ch = this.source[this.position];
    if (ch === '{') return this.parseObject();
    if (ch === '[') return this.parseArray();
    if (ch === '"' || ch === "'") return this.parseString();
    if (ch === '-' || ch === '+' || (ch >= '0' && ch <= '9')) return this.parseNumber();
    if (this.source.startsWith('true', this.position)) {
      this.position += 4;
      return true;
    }
    if (this.source.startsWith('false', this.position)) {
      this.position += 5;
      return false;
    }
    if (this.source.startsWith('null', this.position)) {
      this.position += 4;
      return null;
    }
    if (this.source.startsWith('undefined', this.position)) {
      this.position += 9;
      return null;
    }
    throw new Error(`Unsupported token in embedded state at offset ${this.position}`);
  }

  parseString() {
    const quote = this.source[this.position];
    this.position += 1;
    let out = '';
    while (this.position < this.source.length) {
      const ch = this.source[this.position];
      this.position += 1;
      if (ch === quote) return out;
      if (ch !== '\\') {
        out += ch;
        continue;
      }
      const esc = this.source[this.position];
      this.position += 1;
      if (esc === 'n') out += '\n';
      else if (esc === 'r') out += '\r';
      else if (esc === 't') out += '\t';
      else if (esc === 'b') out += '\b';
      else if (esc === 'f') out += '\f';
      else if (esc === 'v') out += '\v';
      else if (esc === '0') out += '\0';
      else if (esc === 'u') {
        const hex = this.source.slice(this.position, this.position + 4);
        if (!/^[0-9a-fA-F]{4}$/.test(hex)) throw new Error('Invalid unicode escape in embedded state');
        out += String.fromCharCode(Number.parseInt(hex, 16));
        this.position += 4;
      } else if (esc === 'x') {
        const hex = this.source.slice(this.position, this.position + 2);
        if (!/^[0-9a-fA-F]{2}$/.test(hex)) throw new Error('Invalid hex escape in embedded state');
        out += String.fromCharCode(Number.parseInt(hex, 16));
        this.position += 2;
      } else if (esc === '\n') {
        continue;
      } else if (esc === '\r') {
        if (this.source[this.position] === '\n') this.position += 1;
        continue;
      } else {
        out += esc;
      }
    }
    throw new Error('Unterminated string in embedded state');
  }

  parseNumber() {
    const match = this.source.slice(this.position).match(/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/);
    if (!match) throw new Error(`Invalid number at offset ${this.position}`);
    this.position += match[0].length;
    const value = Number(match[0]);
    if (!Number.isFinite(value)) throw new Error(`Non-finite number at offset ${this.position}`);
    return value;
  }

  parseIdentifier() {
    const start = this.position;
    if (!IDENT_START.test(this.source[this.position] ?? '')) {
      throw new Error(`Expected object key at offset ${this.position}`);
    }
    this.position += 1;
    while (this.position < this.source.length && IDENT_PART.test(this.source[this.position])) {
      this.position += 1;
    }
    return this.source.slice(start, this.position);
  }

  setKey(target, key, value) {
    if (key === '__proto__') return;
    Object.defineProperty(target, key, { value, enumerable: true, writable: true, configurable: true });
  }

  parseObject() {
    this.expect('{');
    const result = {};
    this.skipTrivia();
    if (this.source[this.position] === '}') {
      this.position += 1;
      return result;
    }
    while (this.position < this.source.length) {
      this.skipTrivia();
      const ch = this.source[this.position];
      const key = ch === '"' || ch === "'" ? this.parseString() : this.parseIdentifier();
      this.skipTrivia();
      this.expect(':');
      const value = this.parseValue();
      this.setKey(result, key, value);
      this.skipTrivia();
      const next = this.source[this.position];
      if (next === ',') {
        this.position += 1;
        this.skipTrivia();
        if (this.source[this.position] === '}') {
          this.position += 1;
          return result;
        }
        continue;
      }
      if (next === '}') {
        this.position += 1;
        return result;
      }
      throw new Error(`Expected "," or "}" at offset ${this.position}`);
    }
    throw new Error('Unterminated object in embedded state');
  }

  parseArray() {
    this.expect('[');
    const result = [];
    this.skipTrivia();
    if (this.source[this.position] === ']') {
      this.position += 1;
      return result;
    }
    while (this.position < this.source.length) {
      this.skipTrivia();
      result.push(this.parseValue());
      this.skipTrivia();
      const next = this.source[this.position];
      if (next === ',') {
        this.position += 1;
        this.skipTrivia();
        if (this.source[this.position] === ']') {
          this.position += 1;
          return result;
        }
        continue;
      }
      if (next === ']') {
        this.position += 1;
        return result;
      }
      throw new Error(`Expected "," or "]" at offset ${this.position}`);
    }
    throw new Error('Unterminated array in embedded state');
  }
}

export function extractInitialState(html) {
  const marker = 'window.__APP_INITIAL_STATE__';
  const markerIndex = String(html).indexOf(marker);
  if (markerIndex === -1) return null;
  const parser = new LiteralParser(String(html), markerIndex + marker.length);
  parser.skipTrivia();
  parser.expect('=');
  const state = parser.parseValue();
  return state && typeof state === 'object' ? state : null;
}

export function extractPageTree(html) {
  const state = extractInitialState(html);
  return Array.isArray(state?.pageTree) ? state.pageTree : null;
}

function normalizePathname(pathname) {
  const collapsed = String(pathname || '/').replace(/\/+$/, '');
  return collapsed === '' ? '/' : collapsed;
}

export function findPageTreeNode(pageTree, url) {
  const parsed = url instanceof URL ? url : new URL(String(url));
  const wanted = normalizePathname(parsed.pathname);
  const stack = Array.isArray(pageTree) ? [...pageTree].reverse() : [];
  while (stack.length > 0) {
    const node = stack.pop();
    if (!node || typeof node !== 'object') continue;
    if (typeof node.slug === 'string' && normalizePathname(node.slug) === wanted) return node;
    const children = Array.isArray(node.childList) ? node.childList : [];
    for (let index = children.length - 1; index >= 0; index -= 1) stack.push(children[index]);
  }
  return null;
}

export function flattenTopicEntries(node, origin) {
  const base = origin instanceof URL ? origin.origin : new URL(String(origin)).origin;
  const entries = [];
  const visit = (current, depth) => {
    if (!current || typeof current.slug !== 'string') return;
    const url = new URL(current.slug, base);
    if (url.origin !== base) return;
    const title = typeof current.title === 'string' ? current.title.replace(/\s+/g, ' ').trim() : null;
    entries.push({ url: url.href, depth, label: title, title });
    const children = Array.isArray(current.childList) ? current.childList : [];
    for (const child of children) visit(child, depth + 1);
  };
  visit(node, 0);
  return entries;
}

export function listChildTopics(pageTree, categoryUrl) {
  const parsed = new URL(String(categoryUrl));
  const node = findPageTreeNode(pageTree, parsed);
  if (!node) return [];
  const children = Array.isArray(node.childList) ? node.childList : [];
  return children
    .filter((child) => typeof child?.slug === 'string')
    .map((child) => ({
      title: typeof child.title === 'string' ? child.title.replace(/\s+/g, ' ').trim() : null,
      url: new URL(child.slug, parsed.origin).href,
    }));
}

export async function fetchPageTreeFromUrl(pageUrl, {
  fetch: fetchFn = globalThis.fetch,
  timeoutMs = 20000,
  headers = {},
} = {}) {
  const parsed = new URL(String(pageUrl));
  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
    throw new Error(`Expected an absolute HTTP(S) URL, received: ${pageUrl}`);
  }
  const response = await fetchFn(parsed.href, {
    redirect: 'follow',
    signal: AbortSignal.timeout(timeoutMs),
    headers: {
      'user-agent': 'documentation-category-markdown/1.0 (node fetch)',
      accept: 'text/html,application/xhtml+xml;q=0.9,*/*;q=0.8',
      ...headers,
    },
  });
  if (!response.ok) {
    throw new Error(`Could not fetch ${parsed.href}: HTTP ${response.status}`);
  }
  const html = await response.text();
  const pageTree = extractPageTree(html);
  if (!pageTree) {
    throw new Error(`No window.__APP_INITIAL_STATE__.pageTree found on ${response.url || parsed.href}`);
  }
  return { pageTree, html, finalUrl: response.url || parsed.href };
}

function normalizeCodeBlocks(document) {
  for (const code of document.querySelectorAll('[data-testid="renderer-code-block"] code')) {
    const language = code.closest('[data-code-lang]')?.getAttribute('data-code-lang') || '';
    code.textContent = code.textContent.replace(/\n+$/, '');
    if (language) code.setAttribute('class', `language-${language}`);
  }
}

export async function atlassianDefuddle(document, url, options = {}) {
  normalizeCodeBlocks(document);
  let contentSelector;
  if (document.querySelector('main .ak-renderer-wrapper')) contentSelector = 'main .ak-renderer-wrapper';
  else if (document.querySelector('[data-testid="topic_set_body"] .cards')) contentSelector = '[data-testid="topic_set_body"] .cards';
  else contentSelector = options.contentSelector;
  return Defuddle(document, url, {
    ...options,
    ...(contentSelector ? { contentSelector } : {}),
    removeHiddenElements: false,
  });
}

export async function convertDocumentationTopic(topicUrl, options = {}) {
  const { pageTree, ...convertOptions } = options;
  if (!Array.isArray(pageTree)) {
    throw new Error('convertDocumentationTopic requires the parsed pageTree from the product documentation page');
  }
  const parsed = new URL(String(topicUrl));
  const node = findPageTreeNode(pageTree, parsed);
  if (!node) {
    throw new Error(`Topic URL is not present in the pageTree: ${parsed.href}`);
  }
  const pageEntries = flattenTopicEntries(node, parsed.origin);
  const result = await convertDocumentationCategory(parsed.href, {
    defuddle: atlassianDefuddle,
    ...convertOptions,
    pageEntries,
  });
  return { ...result, topic: { title: node.title ?? null, url: parsed.href, pages: pageEntries.length } };
}
