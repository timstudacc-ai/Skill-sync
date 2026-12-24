import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CategoryDiscoveryError } from '../index.mjs';
import { doc, makeFakeFetch, readFixture, readLogLines, runConvert, sectionHeadings, tempDir } from './helpers.mjs';

const ORIGIN = 'https://docs.ros.org';
const ROOT = `${ORIGIN}/en/humble/Tutorials.html`;
const CLI = `${ORIGIN}/en/humble/Tutorials/Beginner-CLI-Tools.html`;
const NETWORKING = `${ORIGIN}/en/humble/Tutorials/Beginner-CLI-Tools/Configuring-Networking-Setup.html`;
const CONCEPTS = `${ORIGIN}/en/humble/Tutorials/Concepts-101.html`;
const BROKEN = `${ORIGIN}/en/humble/Tutorials/Broken.html`;
const CHALLENGED = `${ORIGIN}/en/humble/Tutorials/Challenged.html`;
const REDIRECT_OUT = `${ORIGIN}/en/humble/Tutorials/RedirectOut.html`;
const OUT_OF_PREFIX = `${ORIGIN}/en/humble/Elsewhere.html`;
const VARIANT = `${ORIGIN}/en/humble/Tutorials/Variant.html`;
const OLD = `${ORIGIN}/en/humble/Tutorials/Old.htm`;
const TWIN_A = `${ORIGIN}/en/humble/Tutorials/Twin-A.html`;
const TWIN_B = `${ORIGIN}/en/humble/Tutorials/Twin-B.html`;

function para(marker) {
  return `<p>${marker} body text with several words so that content auto-detection keeps this paragraph as the main text of the page.</p>`;
}

async function buildRoutes() {
  const anubis = await readFixture('anubis.html');
  return {
    [ROOT]: {
      body: doc({
        title: 'Tutorials',
        content: para('root-intro-marker'),
        links: [
          ['Tutorials/Beginner-CLI-Tools.html', 'CLI Tools'],
          ['Tutorials/Concepts-101.html', 'Concepts 101'],
          ['Tutorials.html', 'Back to top of this page'],
          ['Tutorials/Variant.html', 'Variant'],
          ['Tutorials/Old.htm', 'Old Page'],
          ['Tutorials/Twin-A.html', 'Twin A'],
          ['Tutorials/Broken.html', 'Broken'],
          ['Tutorials/Challenged.html', 'Challenged'],
          ['Tutorials/RedirectOut.html', 'Outward'],
          ['Tutorials/Twin-B.html', 'Twin B'],
          ['First-Steps.html', 'First Steps'],
          ['../Concepts.html', 'Concepts'],
          ['https://github.com/ros2/ros2', 'GitHub'],
          ['assets/diagram.png', 'Diagram'],
          ['Tutorials/Broken.html?raw=1', 'Raw'],
          ['mailto:someone@example.com', 'Email'],
          ['#next', 'Anchor only'],
        ],
      }),
    },
    [CLI]: {
      body: doc({
        title: 'CLI Tools',
        content: para('cli-marker'),
        links: [
          ['Beginner-CLI-Tools/Configuring-Networking-Setup.html', 'Networking'],
          ['../Beginner-CLI-Tools.html', 'Self reference'],
        ],
        latency: 30,
      }),
    },
    [NETWORKING]: { body: doc({ title: 'Networking', content: para('networking-marker') }) },
    [CONCEPTS]: { body: doc({ title: 'Concepts 101', content: para('concepts-marker') }) },
    [VARIANT]: { body: doc({ title: 'Networking', content: para('variant-marker') }), finalUrl: NETWORKING },
    [OLD]: { body: doc({ title: 'Old Page', content: para('old-htm-marker') }) },
    [TWIN_A]: { body: doc({ title: 'Same Title', content: para('twin-a-marker') }) },
    [TWIN_B]: { body: doc({ title: 'Same Title', content: para('twin-b-marker') }) },
    [BROKEN]: { status: 404 },
    [CHALLENGED]: { body: anubis },
    [REDIRECT_OUT]: { body: doc({ title: 'Elsewhere', content: para('elsewhere-marker') }), finalUrl: OUT_OF_PREFIX },
  };
}

test('depth-first preorder, deduplication, deliberate exclusions, and failure accounting', async () => {
  const routes = await buildRoutes();
  const { fetchFn, requests } = makeFakeFetch(routes);
  const result = await runConvert(ROOT, {}, { fetch: fetchFn, sleep: async () => {} });

  assert.deepEqual(sectionHeadings(result.markdown), [
    '# Tutorials',
    '## CLI Tools',
    '### Networking',
    '## Concepts 101',
    '## Old Page',
    '## Same Title',
    '## Broken',
    '## Challenged',
    '## Outward',
    '## Same Title',
    '## Conversion summary',
  ]);

  assert.equal(result.summary.discoveredPages, 11);
  assert.equal(result.summary.attemptedPages, 11);
  assert.equal(result.summary.extractedPages, 7);
  assert.equal(result.summary.failedPages, 3);
  assert.deepEqual(result.summary.failedUrls, [BROKEN, CHALLENGED, REDIRECT_OUT]);
  assert.equal(result.summary.skippedPages, 0);
  assert.equal(result.summary.partial, true);

  const seen = new Set(requests);
  assert.equal(seen.has(`${ORIGIN}/en/humble/First-Steps.html`), false);
  assert.equal(seen.has(`${ORIGIN}/en/humble/Concepts.html`), false);
  assert.equal(seen.has('https://github.com/ros2/ros2'), false);
  assert.equal(seen.has(`${ORIGIN}/en/humble/Tutorials/assets/diagram.png`), false);
  assert.equal(seen.has(`${BROKEN}?raw=1`), false);
  assert.equal(requests.filter((r) => r === ROOT).length, 1);
  assert.ok(seen.has(VARIANT));
  assert.equal(seen.has(OUT_OF_PREFIX), false);

  assert.match(result.markdown, /Source: https:\/\/docs\.ros\.org\/en\/humble\/Tutorials\/Old\.htm/);
  assert.match(result.markdown, /could not be included \(fetch failure: http_error HTTP 404\)/);
  assert.match(result.markdown, /challenge failure: access_challenge/);
  assert.match(result.markdown, /scope failure: redirect_out_of_scope/);
  assert.ok(result.markdown.includes(result.logFile));

  const twinCount = result.markdown.split('\n').filter((line) => line === '## Same Title').length;
  assert.equal(twinCount, 2);
  assert.match(result.markdown, /twin-a-marker/);
  assert.match(result.markdown, /twin-b-marker/);
  assert.ok(!result.markdown.includes('variant-marker'));
});

test('every fetch lands in exactly one attempt record and log totals reconcile', async () => {
  const routes = await buildRoutes();
  const { fetchFn } = makeFakeFetch(routes);
  const result = await runConvert(ROOT, {}, { fetch: fetchFn, sleep: async () => {} });
  const lines = await readLogLines(result.logFile);

  assert.equal(lines[0].event, 'run_started');
  assert.equal(lines[0].url, ROOT);
  assert.equal(lines.at(-1).event, 'run_summary');
  assert.deepEqual(lines.at(-1).summary, result.summary);

  const runId = lines[0].runId;
  assert.ok(lines.every((line) => line.runId === runId));

  const attempts = lines.filter((l) => l.event === 'fetch_attempt');
  assert.equal(attempts.length, result.summary.totalFetchAttempts);
  assert.ok(attempts.every((a) => [a.event, a.runId, a.url, a.attempt, a.startedAt, a.durationMs].every((v) => v !== undefined)));

  const results = lines.filter((l) => l.event === 'page_result');
  assert.equal(results.length, result.summary.attemptedPages);
  assert.equal(results.filter((r) => r.outcome === 'extracted').length, result.summary.extractedPages);
  const failedResults = results.filter((r) => r.outcome === 'failed');
  assert.equal(failedResults.length, result.summary.failedPages);
  assert.deepEqual(failedResults.map((r) => r.url), result.summary.failedUrls);
  assert.ok(failedResults.every((r) => r.failureStage && r.errorCode));

  const broken = results.find((r) => r.url === BROKEN);
  assert.equal(broken.status, 404);
  assert.equal(broken.attempts, 1);
  const variant = results.find((r) => r.url === VARIANT);
  assert.equal(variant.outcome, 'duplicate');
  assert.equal(variant.finalUrl, NETWORKING);
});

test('maxPages truncates discovery order and records skipped URLs', async () => {
  const MINI = `${ORIGIN}/jazzy/tutorials/general_tutorials/`;
  const kids = ['a', 'b', 'c', 'd'].map((k) => ({ url: `${MINI}${k}/`, name: `Kid ${k}` }));
  const routes = {
    [MINI]: { body: doc({ title: 'General Tutorials', content: para('mini-root'), links: kids.map((kid) => [kid.url, kid.name]) }) },
  };
  for (const kid of kids) routes[kid.url] = { body: doc({ title: kid.name, content: para(`${kid.name}-marker`) }) };
  const { fetchFn } = makeFakeFetch(routes);
  const result = await runConvert(MINI, {}, { fetch: fetchFn, sleep: async () => {}, maxPages: 3 });

  assert.equal(result.summary.attemptedPages, 3);
  assert.equal(result.summary.skippedPages, 2);
  assert.deepEqual(result.summary.skippedUrls, [kids[2].url, kids[3].url]);
  assert.equal(result.summary.discoveredPages, 5);
  assert.equal(result.summary.partial, true);
  assert.match(result.markdown, /not fetched: excluded by the maxPages limit/);
  assert.match(result.markdown, /## Kid c/);

  const lines = await readLogLines(result.logFile);
  assert.equal(lines.filter((l) => l.event === 'page_skipped').length, 2);
});

test('root extraction failure keeps discovery and warns in place', async () => {
  const EMPTY_ROOT = `${ORIGIN}/en/humble/EmptyRoot.html`;
  const CHILD = `${ORIGIN}/en/humble/EmptyRoot/Child.html`;
  const routes = {
    [EMPTY_ROOT]: { body: doc({ title: 'Empty Root', content: '', links: [['EmptyRoot/Child.html', 'Child page']] }) },
    [CHILD]: { body: doc({ title: 'Child page', content: para('child-marker') }) },
  };
  const { fetchFn } = makeFakeFetch(routes);
  const result = await runConvert(EMPTY_ROOT, {}, { fetch: fetchFn, sleep: async () => {} });

  assert.equal(result.summary.failedPages, 1);
  assert.deepEqual(result.summary.failedUrls, [EMPTY_ROOT]);
  assert.equal(result.summary.extractedPages, 1);
  assert.ok(result.markdown.startsWith('# Empty Root'));
  assert.match(result.markdown, /## Child page/);
  assert.match(result.markdown, /could not be included/);
});

test('root redirect to another origin throws instead of converting out-of-scope content', async () => {
  const routes = { [ROOT]: { body: doc({ title: 'Elsewhere', content: para('elsewhere') }), finalUrl: 'https://other.example.com/index.html' } };
  const { fetchFn } = makeFakeFetch(routes);
  await assert.rejects(
    runConvert(ROOT, {}, { fetch: fetchFn, sleep: async () => {} }),
    (error) => {
      assert.ok(error instanceof CategoryDiscoveryError);
      assert.equal(error.code, 'root_redirect_out_of_origin');
      assert.equal(error.summary.failedUrls[0], ROOT);
      return true;
    },
  );
});

test('leaf category with no eligible descendants yields a one-page document', async () => {
  const LEAF = `${ORIGIN}/jazzy/tutorials/general_tutorials/integrating_vio/integrating_vio/`;
  const routes = { [LEAF]: { body: doc({ title: 'Integrating VIO', content: para('vio-leaf-marker') }) } };
  const { fetchFn } = makeFakeFetch(routes);
  const result = await runConvert(LEAF, {}, { fetch: fetchFn, sleep: async () => {} });
  assert.equal(result.summary.discoveredPages, 1);
  assert.equal(result.summary.extractedPages, 1);
  assert.equal(result.summary.partial, false);
  assert.ok(!result.markdown.includes('Conversion summary'));
  assert.deepEqual(sectionHeadings(result.markdown), ['# Integrating VIO']);
});
