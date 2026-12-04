import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parseHTML } from 'linkedom';
import { detectFormat, extractPage, EXTRACTION_PROFILES } from '../extractor.mjs';
import { countFences, readFixture } from './helpers.mjs';

const ROS_URL = 'https://docs.ros.org/en/humble/Tutorials/Intermediate/Launch/Using-Substitutions.html';
const NAV2_URL = 'https://nav2.org/jazzy/tutorials/general_tutorials/integrating_vio/integrating_vio/';

test('profiles match the plan contract', () => {
  assert.equal(EXTRACTION_PROFILES.sphinx.contentSelector, 'div[itemprop="articleBody"]');
  assert.equal(EXTRACTION_PROFILES.sphinx.removeHiddenElements, false);
  assert.equal(EXTRACTION_PROFILES.mkdocs.contentSelector, 'article.md-content__inner');
  assert.equal(EXTRACTION_PROFILES.mkdocs.removeHiddenElements, false);
  assert.deepEqual(EXTRACTION_PROFILES.generic, {});
});

test('Sphinx detected from structural markers without generator meta', async () => {
  const html = await readFixture('ros-sphinx-substitutions.html');
  const { document } = parseHTML(html);
  assert.equal(detectFormat(document), 'sphinx');
});

test('MkDocs detected from generator meta', async () => {
  const html = await readFixture('mkdocs-material.html');
  const { document } = parseHTML(html);
  assert.equal(detectFormat(document), 'mkdocs');
});

test('generic page falls back to auto-detection', async () => {
  const html = await readFixture('generic.html');
  const { document } = parseHTML(html);
  assert.equal(detectFormat(document), 'generic');
});

test('Sphinx profile keeps every hidden-tab code block from the real ROS page', async () => {
  const html = await readFixture('ros-sphinx-substitutions.html');
  const { document } = parseHTML(html);
  const extraction = await extractPage(document, html, ROS_URL);
  assert.equal(extraction.ok, true);
  assert.equal(extraction.format, 'sphinx');
  assert.equal(countFences(extraction.markdown), 42);
  assert.match(extraction.markdown, /PythonExpression/);
  assert.match(extraction.markdown, /```yaml/);
  assert.match(extraction.markdown, /```xml/);
  assert.match(extraction.markdown, /```python/);
  assert.match(extraction.markdown, /```cmake/);
  assert.match(extraction.markdown, /^    \S/m);
});

test('MkDocs profile selects the article and keeps hidden tab variants', async () => {
  const html = await readFixture('mkdocs-material.html');
  const { document } = parseHTML(html);
  const extraction = await extractPage(document, html, NAV2_URL);
  assert.equal(extraction.ok, true);
  assert.equal(extraction.format, 'mkdocs');
  assert.match(extraction.title, /Integrating VIO/);
  assert.match(extraction.markdown, /zz_yaml_tab_marker/);
  assert.match(extraction.markdown, /zz_hidden_tab_marker/);
  assert.match(extraction.markdown, /```yaml/);
  assert.match(extraction.markdown, /```bash/);
  assert.match(extraction.markdown, /zz-note-kept/);
  assert.doesNotMatch(extraction.markdown, /zz-sidebar-junk/);
  assert.doesNotMatch(extraction.markdown, /zz-footer-prev-junk/);
  assert.doesNotMatch(extraction.markdown, /zz-footer-meta-junk/);
});

test('generic profile extracts main content without profile overrides', async () => {
  const html = await readFixture('generic.html');
  const { document } = parseHTML(html);
  const extraction = await extractPage(document, html, 'https://plain.example.com/docs/intro.html');
  assert.equal(extraction.ok, true);
  assert.equal(extraction.format, 'generic');
  assert.match(extraction.markdown, /zz_generic_code_marker/);
  assert.match(extraction.markdown, /```js/);
});

test('empty extraction is a failure, not empty success', async () => {
  const html = '<!DOCTYPE html><html><head><title>Nothing</title></head><body></body></html>';
  const { document } = parseHTML(html);
  const extraction = await extractPage(document, html, 'https://plain.example.com/empty.html');
  assert.equal(extraction.ok, false);
  assert.equal(extraction.code, 'extract_empty');
});

test('parser exceptions become extract_error failures with the html title fallback', async () => {
  const html = '<!DOCTYPE html><html><head><title>Fallback Title</title></head><body><p>content</p></body></html>';
  const { document } = parseHTML(html);
  const extraction = await extractPage(document, html, 'https://plain.example.com/page.html', {
    defuddleFn: async () => {
      throw new Error('boom');
    },
  });
  assert.equal(extraction.ok, false);
  assert.equal(extraction.code, 'extract_error');
  assert.equal(extraction.title, 'Fallback Title');
});
