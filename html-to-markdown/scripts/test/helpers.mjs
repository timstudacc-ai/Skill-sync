import { mkdtempSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { convertDocumentationCategory } from '../index.mjs';
import { parseHttpUrl } from '../scope.mjs';

export const fixturesDir = path.join(path.dirname(fileURLToPath(import.meta.url)), 'fixtures');

export function fixturePath(name) {
  return path.join(fixturesDir, name);
}

export function readFixture(name) {
  return readFile(fixturePath(name), 'utf8');
}

export function doc({ title, content = '', links = [], generator = null, extraBody = '' }) {
  const anchors = links
    .map(([href, label]) => `<a href="${href}">${label}</a>`)
    .join('\n');
  const meta = generator ? `<meta name="generator" content="${generator}">` : '';
  return [
    '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
    `<title>${title}</title>${meta}</head><body>`,
    `<nav>${anchors}</nav>`,
    `<main>${content}</main>`,
    '</body></html>',
  ].join('\n');
}

export function makeFakeFetch(routes) {
  const requests = [];
  const fetchFn = async (url) => {
    requests.push(url);
    const route = routes[url];
    if (!route) {
      return { status: 404, ok: false, url, headers: new Headers(), text: async () => '' };
    }
    if (route.throw) {
      const error = new Error(route.throw.message ?? 'fake network error');
      error.name = route.throw.name ?? 'TypeError';
      throw error;
    }
    const status = route.status ?? 200;
    const headers = new Headers(route.headers ?? {});
    return {
      status,
      ok: status >= 200 && status < 400,
      url: route.finalUrl ?? url,
      headers,
      text: async () => {
        if (route.latency) await new Promise((resolve) => setTimeout(resolve, route.latency));
        return typeof route.body === 'function' ? route.body() : route.body;
      },
    };
  };
  return { fetchFn, requests };
}

export function tempDir() {
  return mkdtempSync(path.join(os.tmpdir(), 'doc-category-test-'));
}

export async function runConvert(categoryUrl, routes, overrides = {}) {
  const cwd = tempDir();
  const { fetchFn, requests } = makeFakeFetch(routes);
  const result = await convertDocumentationCategory(categoryUrl, {
    cwd,
    fetch: fetchFn,
    sleep: async () => {},
    minDelayMs: 0,
    ...overrides,
  });
  return { ...result, cwd, requests };
}

export function headings(markdown) {
  const lines = markdown.split('\n');
  let fence = null;
  const out = [];
  for (const line of lines) {
    if (fence) {
      if (line.trimStart().startsWith(fence)) fence = null;
      continue;
    }
    const marker = line.match(/^\s{0,3}(`{3,}|~{3,})/);
    if (marker) {
      fence = marker[1][0].repeat(3);
      continue;
    }
    const heading = line.match(/^(#{1,6})\s+\S/);
    if (heading) out.push(line);
  }
  return out;
}

export function normalizeUrl(raw) {
  return parseHttpUrl(raw);
}

export function countFences(markdown) {
  return (markdown.match(/^```/gm) ?? []).length / 2;
}

export function sectionHeadings(markdown) {
  return markdown
    .split('\n---\n')
    .map((section) => section.split('\n').find((line) => /^#{1,6}\s/.test(line)) ?? null)
    .filter((heading) => heading !== null);
}

export async function readLogLines(logFile) {
  const { readFile } = await import('node:fs/promises');
  return (await readFile(logFile, 'utf8'))
    .trim()
    .split('\n')
    .map((line) => JSON.parse(line));
}
