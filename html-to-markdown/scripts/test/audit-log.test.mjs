import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { test } from 'node:test';
import { CategoryDiscoveryError } from '../index.mjs';
import { doc, makeFakeFetch, readLogLines, runConvert, tempDir } from './helpers.mjs';

const ROOT = 'https://docs.ros.org/en/humble/Tutorials.html';
const CHILD = 'https://docs.ros.org/en/humble/Tutorials/One.html';

function para(marker) {
  return `<p>${marker} paragraph content that gives the auto-detector enough text to treat this as the page body.</p>`;
}

const routes = {
  [ROOT]: { body: doc({ title: 'Tutorials', content: para('audit-root'), links: [['Tutorials/One.html', 'One'], ['Tutorials/Missing.html', 'Missing']] }) },
  [CHILD]: { body: doc({ title: 'One', content: para('audit-child') }) },
};

test('a default log path is a unique absolute JSON Lines file inside the working directory', async () => {
  const cwd = tempDir();
  const { fetchFn } = makeFakeFetch(routes);
  const first = await runConvert(ROOT, {}, { cwd, fetch: fetchFn, sleep: async () => {} });
  const second = await runConvert(ROOT, {}, { cwd, fetch: fetchFn, sleep: async () => {} });
  assert.ok(first.logFile.startsWith(`${cwd}/`));
  assert.match(first.logFile, /\.jsonl$/);
  assert.notEqual(first.logFile, second.logFile);
  assert.ok(existsSync(first.logFile));
});

test('log creation failure is fatal and never returns an unlogged result', async () => {
  const { fetchFn } = makeFakeFetch(routes);
  await assert.rejects(
    runConvert(ROOT, {}, { cwd: tempDir(), logFile: '/proc/cannot-create-this-file.jsonl', fetch: fetchFn, sleep: async () => {} }),
    (error) => {
      assert.ok(error instanceof CategoryDiscoveryError);
      assert.equal(error.code, 'log_write_failed');
      assert.equal(error.stage, 'log');
      return true;
    },
  );
});

test('an explicit logFile lands exactly where the caller asked', async () => {
  const cwd = tempDir();
  const logFile = `${cwd}/custom-run.jsonl`;
  const { fetchFn } = makeFakeFetch(routes);
  const result = await runConvert(ROOT, {}, { cwd, logFile, fetch: fetchFn, sleep: async () => {} });
  assert.equal(result.logFile, logFile);
  const lines = await readLogLines(logFile);
  assert.ok(lines.length >= 4);
  assert.equal(lines[0].event, 'run_started');
  assert.equal(lines[0].options.maxPages, 200);
  assert.equal(lines[0].options.timeoutMs, 20000);
  assert.equal(lines[0].options.retries, 2);
  assert.equal(lines[0].options.minDelayMs, 0);
  const pageResults = lines.filter((l) => l.event === 'page_result');
  assert.deepEqual(pageResults.map((p) => p.outcome), ['extracted', 'extracted', 'failed']);
  const failed = pageResults.at(-1);
  assert.equal(failed.url, 'https://docs.ros.org/en/humble/Tutorials/Missing.html');
  assert.equal(failed.failureStage, 'fetch');
  assert.equal(failed.errorCode, 'http_error');
  assert.equal(failed.status, 404);
  assert.equal(failed.attempts, 1);
});
