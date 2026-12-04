import assert from 'node:assert/strict';
import { test } from 'node:test';
import { descendantPrefix, extractLinks, extensionOf, isInScope, isDocumentCandidate, parseHttpUrl } from '../scope.mjs';

const ROS_ROOT = 'https://docs.ros.org/en/humble/Tutorials.html';
const NAV2_ROOT = 'https://nav2.org/jazzy/tutorials/general_tutorials/';

function url(href) {
  return parseHttpUrl(href);
}

test('ROS .html category page maps to stem-with-trailing-slash prefix', () => {
  const root = url(ROS_ROOT);
  assert.equal(descendantPrefix(root), '/en/humble/Tutorials/');
});

test('ROS nested .html page maps to its own nested prefix', () => {
  const root = url('https://docs.ros.org/en/humble/Tutorials/Intermediate.html');
  assert.equal(descendantPrefix(root), '/en/humble/Tutorials/Intermediate/');
});

test('Nav2 trailing-slash category keeps its prefix', () => {
  const root = url(NAV2_ROOT);
  assert.equal(descendantPrefix(root), '/jazzy/tutorials/general_tutorials/');
});

test('Nav2 nested trailing-slash page keeps its exact prefix', () => {
  const root = url('https://nav2.org/jazzy/tutorials/general_tutorials/integrating_vio/integrating_vio/');
  assert.equal(descendantPrefix(root), '/jazzy/tutorials/general_tutorials/integrating_vio/integrating_vio/');
});

test('extensionless category gets a trailing slash appended', () => {
  const root = url('https://nav2.org/jazzy/tutorials/general_tutorials');
  assert.equal(descendantPrefix(root), '/jazzy/tutorials/general_tutorials/');
});

test('fragment is stripped from normalized identity', () => {
  assert.equal(url(`${ROS_ROOT}#next-steps`).href, ROS_ROOT);
});

test('non-http schemes are rejected', () => {
  assert.equal(parseHttpUrl('mailto:someone@example.com'), null);
  assert.equal(parseHttpUrl('ftp://files.example.com/doc.html'), null);
});

test('child pages and child category landings are in scope', () => {
  const root = url(ROS_ROOT);
  assert.ok(isInScope(url('https://docs.ros.org/en/humble/Tutorials/Beginner-CLI-Tools.html'), root));
  assert.ok(isInScope(url('https://docs.ros.org/en/humble/Tutorials/Beginner-CLI-Tools/'), root));
  assert.ok(isInScope(root, root));
});

test('First-Steps.html sibling is deliberately excluded from Tutorials prefix', () => {
  const root = url(ROS_ROOT);
  assert.equal(isInScope(url('https://docs.ros.org/en/humble/First-Steps.html'), root), false);
});

test('sibling categories and parents are excluded', () => {
  const root = url(NAV2_ROOT);
  assert.equal(isInScope(url('https://nav2.org/jazzy/tutorials/migration_guide/'), root), false);
  assert.equal(isInScope(url('https://nav2.org/jazzy/tutorials/'), root), false);
});

test('external origins are excluded', () => {
  const root = url(NAV2_ROOT);
  assert.equal(isInScope(url('https://github.com/ros-navigation/navigation2'), root), false);
});

test('port and scheme differences break same-origin scope', () => {
  const root = url('http://nav2.org/jazzy/tutorials/general_tutorials/');
  assert.equal(isInScope(url('https://nav2.org/jazzy/tutorials/general_tutorials/intro/'), root), false);
  assert.equal(isInScope(url('http://nav2.org:8443/jazzy/tutorials/general_tutorials/intro/'), root), false);
});

test('document candidate forms are accepted', () => {
  assert.ok(isDocumentCandidate(url('https://x.dev/a/b.html')));
  assert.ok(isDocumentCandidate(url('https://x.dev/a/b.htm')));
  assert.ok(isDocumentCandidate(url('https://x.dev/a/b/')));
  assert.ok(isDocumentCandidate(url('https://x.dev/a/b')));
});

test('assets, queries, and non-document extensions are rejected', () => {
  assert.equal(isDocumentCandidate(url('https://x.dev/a/logo.png')), false);
  assert.equal(isDocumentCandidate(url('https://x.dev/manual.pdf')), false);
  assert.equal(isDocumentCandidate(url('https://x.dev/app.js')), false);
  assert.equal(isDocumentCandidate(url('https://x.dev/a/b.html?raw=1')), false);
  assert.equal(isDocumentCandidate(url('https://x.dev/feed.xml')), false);
});

test('extensionOf only treats the final segment', () => {
  assert.equal(extensionOf('/v1.2.3/guide.html'), '.html');
  assert.equal(extensionOf('/v1.2.3/guide'), null);
  assert.equal(extensionOf('/v1.2.3/'), null);
});

test('extractLinks resolves relatives against the page URL and keeps first-anchor order', async () => {
  const { parseHTML } = await import('linkedom');
  const page = url('https://docs.ros.org/en/humble/Tutorials.html');
  const { document } = parseHTML(`
    <html><body>
      <a href="Tutorials/First.html">First</a>
      <a href="Tutorials/Second.html">Second</a>
      <a href="Tutorials/First.html">First again</a>
      <a href="#anchor-only">Anchor</a>
      <a href="https://elsewhere.example/page.html">External</a>
      <a href="assets/diagram.svg">Image</a>
      <a href="Tutorials/Query.html?x=1">Query</a>
      <a href="Tutorials/Trimmed.html   ">Trailing space</a>
    </body></html>
  `);
  const links = extractLinks(document, page);
  const hrefs = links.map((l) => l.url.href);
  assert.deepEqual(hrefs, [
    'https://docs.ros.org/en/humble/Tutorials/First.html',
    'https://docs.ros.org/en/humble/Tutorials/Second.html',
    'https://docs.ros.org/en/humble/Tutorials/Trimmed.html',
  ]);
  assert.equal(links[0].label, 'First');
});

test('extractLinks drops fragments-only and self links', async () => {
  const { parseHTML } = await import('linkedom');
  const page = url('https://x.dev/a/b.html');
  const { document } = parseHTML(`
    <html><body>
      <a href="#top">Top</a>
      <a href="b.html#other">Other fragment on same page</a>
      <a href="c.html">Next</a>
    </body></html>
  `);
  const hrefs = extractLinks(document, page).map((l) => l.url.href);
  assert.deepEqual(hrefs, ['https://x.dev/a/c.html']);
});
