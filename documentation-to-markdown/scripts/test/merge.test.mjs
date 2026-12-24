import assert from 'node:assert/strict';
import { test } from 'node:test';
import { demoteHeadings, normalizeBlankLines, mergeCategory } from '../merger.mjs';

test('demoteHeadings shifts ATX headings by the section level', () => {
  const md = '# Top\n\ntext\n\n## Second\n';
  assert.equal(demoteHeadings(md, 2), '### Top\n\ntext\n\n#### Second\n');
});

test('demoteHeadings caps at level six and never emits seven hashes', () => {
  const md = '## Deep\n\n###### Deepest\n';
  const out = demoteHeadings(md, 5);
  assert.equal(out, '###### Deep\n\n###### Deepest\n');
  assert.ok(!/^#{7,}/m.test(out));
});

test('demoteHeadings never touches fenced code content', () => {
  const md = '# Title\n\n```python\n# not a heading\n  #indented-comment\n```\n\n## Tail\n';
  const out = demoteHeadings(md, 2);
  assert.ok(out.includes('# not a heading'));
  assert.ok(out.includes('  #indented-comment'));
  assert.match(out, /### Title/);
  assert.match(out, /#### Tail/);
});

test('normalizeBlankLines collapses runs outside fences and preserves fence interiors', () => {
  const md = 'a\n\n\n\nb\n\n```\nx\n\n\ny\n```\n\n\n\n\nc\n';
  const out = normalizeBlankLines(md);
  assert.ok(out.includes('a\n\nb'));
  assert.ok(out.includes('x\n\n\ny'));
  assert.ok(out.includes('```\n\n\nc') === false);
  assert.ok(out.includes('c'));
});

const page = (over) => ({
  url: 'https://x.dev/a/',
  finalUrl: 'https://x.dev/a/',
  depth: 1,
  label: null,
  outcome: 'extracted',
  attempts: 1,
  title: 'A page',
  markdown: '# Inside\n\ncontent',
  ...over,
});

test('merge inserts title, demoted content, absolute Source line, and rules', () => {
  const summary = {
    extractedPages: 2,
    failedPages: 0,
    failedUrls: [],
    skippedPages: 0,
    skippedUrls: [],
    partial: false,
  };
  const md = mergeCategory({
    pages: [
      page({ url: 'https://x.dev/', finalUrl: 'https://x.dev/', depth: 0, title: 'Root', markdown: '# Root h1\n\nintro' }),
      page({}),
    ],
    logFile: '/tmp/run.jsonl',
    summary,
  });
  assert.ok(md.startsWith('# Root\n'));
  assert.match(md, /## A page\n\nSource: https:\/\/x\.dev\/a\/\n\n### Inside\n\ncontent/);
  assert.ok(md.includes('\n\n---\n\n'));
  assert.ok(!md.includes('Conversion summary'));
});

test('failed pages keep their position with warning, source, and log path', () => {
  const summary = {
    extractedPages: 2,
    failedPages: 1,
    failedUrls: ['https://x.dev/bad/'],
    skippedPages: 0,
    skippedUrls: [],
    partial: true,
  };
  const md = mergeCategory({
    pages: [
      page({ url: 'https://x.dev/', finalUrl: 'https://x.dev/', depth: 0, title: 'Root', markdown: 'intro text' }),
      page({ url: 'https://x.dev/bad/', finalUrl: null, label: 'Bad Page', outcome: 'failed', stage: 'fetch', code: 'http_error', status: 404, markdown: null }),
      page({ url: 'https://x.dev/c/', finalUrl: 'https://x.dev/c/', depth: 1, title: 'C', markdown: 'c content' }),
    ],
    logFile: '/tmp/run.jsonl',
    summary,
  });
  assert.match(md, /## Bad Page\n\nSource: https:\/\/x\.dev\/bad\/\n\n> This page could not be included \(fetch failure: http_error HTTP 404\)\..*\/tmp\/run\.jsonl/s);
  assert.match(md, /Failed URLs:\n- https:\/\/x\.dev\/bad\//);
  assert.match(md, /- Extracted pages: 2/);
  assert.match(md, /- Failed pages: 1/);
});

test('duplicate records are never rendered while keeping their log entry', () => {
  const summary = { extractedPages: 1, failedPages: 0, failedUrls: [], skippedPages: 0, skippedUrls: [], partial: false };
  const md = mergeCategory({
    pages: [
      page({ url: 'https://x.dev/', finalUrl: 'https://x.dev/', depth: 0, title: 'Root', markdown: 'intro' }),
      page({ url: 'https://x.dev/dup/', finalUrl: 'https://x.dev/a/', outcome: 'duplicate', markdown: null }),
      page({}),
    ],
    logFile: '/tmp/run.jsonl',
    summary,
  });
  assert.equal(md.split('## A page').length, 2);
});
