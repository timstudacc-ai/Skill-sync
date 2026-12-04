import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CategoryDiscoveryError } from '../index.mjs';
import { doc, runConvert, readFixture } from './helpers.mjs';

const LEAF = 'https://nav2.org/jazzy/tutorials/general_tutorials/integrating_vio/integrating_vio/';
const CONTENT = '<p>Body text with enough substance for extraction to produce real markdown output rather than nothing.</p>';

async function readLogLines(logFile) {
  const { readFile } = await import('node:fs/promises');
  return (await readFile(logFile, 'utf8'))
    .trim()
    .split('\n')
    .map((line) => JSON.parse(line));
}

test('transient failures retry up to the configured budget and succeed', async () => {
  const body = doc({ title: 'VIO', content: CONTENT });
  const routes = {
    [LEAF]: [{ status: 503 }, { status: 429, headers: { 'retry-after': '1' } }, { body }],
  };
  const queue = routes[LEAF];
  const fetchFn = async (url) => {
    const step = queue.shift() ?? { body };
    if (step.status && step.status !== 200) {
      return { status: step.status, ok: false, url, headers: new Headers(step.headers ?? {}) , text: async () => '' };
    }
    return { status: 200, ok: true, url, headers: new Headers(), text: async () => step.body };
  };
  const delays = [];
  const result = await runConvert(LEAF, {}, {
    fetch: fetchFn,
    sleep: async (ms) => { delays.push(ms); },
  });
  assert.equal(result.summary.totalFetchAttempts, 3);
  assert.equal(result.summary.extractedPages, 1);
  assert.equal(result.summary.partial, false);
  assert.equal(delays.length, 2);
  assert.equal(delays[1], 1000);
  const lines = await readLogLines(result.logFile);
  const attempts = lines.filter((l) => l.event === 'fetch_attempt');
  assert.equal(attempts.length, 3);
  assert.deepEqual(attempts.map((a) => a.attempt), [1, 2, 3]);
  assert.ok(typeof attempts[0].retryDelayMs === 'number');
  assert.equal(attempts[1].retryDelayMs, 1000);
  assert.ok(attempts.every((a) => typeof a.durationMs === 'number'));
  assert.ok(attempts.every((a) => a.url === LEAF && a.startedAt));
});

test('permanent HTTP failures are not retried', async () => {
  for (const status of [400, 401, 403, 404, 410]) {
    const fetchFn = async (url) => ({ status, ok: false, url, headers: new Headers(), text: async () => 'nope' });
    await assert.rejects(
      runConvert(LEAF, {}, { fetch: fetchFn, sleep: async () => {} }),
      (error) => {
        assert.ok(error instanceof CategoryDiscoveryError);
        assert.equal(error.code, 'http_error');
        assert.equal(error.stage, 'fetch');
        assert.equal(error.summary.totalFetchAttempts, 1);
        assert.equal(error.summary.failedPages, 1);
        assert.deepEqual(error.summary.failedUrls, [LEAF]);
        return true;
      },
      `status ${status} must fail with exactly one attempt`,
    );
  }
});

test('a challenged root throws without fabricated markdown and without retries', async () => {
  const html = await readFixture('anubis.html');
  const fetchFn = async (url) => ({ status: 200, ok: true, url, headers: new Headers(), text: async () => html });
  let calls = 0;
  const countingFetch = async (...args) => {
    calls += 1;
    return fetchFn(...args);
  };
  await assert.rejects(
    runConvert(LEAF, {}, { fetch: countingFetch, sleep: async () => {} }),
    (error) => {
      assert.ok(error instanceof CategoryDiscoveryError);
      assert.equal(error.code, 'access_challenge');
      assert.equal(error.stage, 'challenge');
      assert.equal(error.summary.failedPages, 1);
      assert.equal(error.summary.totalFetchAttempts, 1);
      assert.ok(error.logFile);
      return true;
    },
  );
  assert.equal(calls, 1);
});

test('transient network errors and timeouts are retried', async () => {
  let calls = 0;
  const fetchFn = async () => {
    calls += 1;
    if (calls === 1) {
      const error = new Error('socket hang up');
      error.name = 'TypeError';
      throw error;
    }
    if (calls === 2) {
      const error = new Error('The operation was aborted due to timeout');
      error.name = 'TimeoutError';
      throw error;
    }
    return {
      status: 200,
      ok: true,
      url: LEAF,
      headers: new Headers(),
      text: async () => doc({ title: 'VIO', content: CONTENT }),
    };
  };
  const result = await runConvert(LEAF, {}, { fetch: fetchFn, sleep: async () => {} });
  assert.equal(result.summary.totalFetchAttempts, 3);
  assert.equal(result.summary.extractedPages, 1);
});

test('root fetch failure throws CategoryDiscoveryError with log file and summary', async () => {
  const fetchFn = async () => {
    throw Object.assign(new Error('dns failure'), { name: 'TypeError' });
  };
  await assert.rejects(
    runConvert(LEAF, {}, { fetch: fetchFn, sleep: async () => {}, retries: 1 }),
    async (error) => {
      assert.ok(error instanceof CategoryDiscoveryError);
      assert.equal(error.code, 'network_error');
      assert.equal(error.stage, 'fetch');
      assert.equal(error.summary.totalFetchAttempts, 2);
      assert.equal(error.summary.failedPages, 1);
      assert.ok(error.logFile);
      const lines = await readLogLines(error.logFile);
      assert.equal(lines.at(-1).event, 'run_summary');
      assert.deepEqual(lines.at(-1).summary, error.summary);
      return true;
    },
  );
});

test('retries default to two retries after the initial attempt', async () => {
  let calls = 0;
  const fetchFn = async (url) => {
    calls += 1;
    return { status: 500, ok: false, url, headers: new Headers(), text: async () => '' };
  };
  await assert.rejects(
    runConvert(LEAF, {}, { fetch: fetchFn, sleep: async () => {} }),
    (error) => error.summary.totalFetchAttempts === 3 && calls === 3,
  );
});
