import { randomUUID } from 'node:crypto';
import { parseHttpUrl } from './scope.mjs';
import { createFetcher } from './fetcher.mjs';
import { crawlCategory, summarize } from './crawler.mjs';
import { mergeCategory } from './merger.mjs';
import { RunLog, resolveLogFile } from './run-log.mjs';
import { CategoryDiscoveryError, emptySummary } from './errors.mjs';

const defaultSleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export { CategoryDiscoveryError };

export async function convertDocumentationCategory(categoryUrl, options = {}) {
  const {
    logFile = null,
    maxPages = 200,
    timeoutMs = 20000,
    retries = 2,
    minDelayMs = 250,
    cwd = process.cwd(),
    fetch: fetchFn = globalThis.fetch,
    sleep = defaultSleep,
    defuddle,
    debug = false,
    pageEntries = null,
  } = options;

  const root = parseHttpUrl(String(categoryUrl));
  if (!root) {
    throw new CategoryDiscoveryError(
      `convertDocumentationCategory requires an absolute HTTP(S) category URL, received: ${categoryUrl}`,
      { code: 'invalid_url', url: String(categoryUrl), stage: 'input', logFile: null, summary: emptySummary() },
    );
  }

  const logPath = resolveLogFile(logFile, cwd);
  let log;
  try {
    log = new RunLog(logPath);
  } catch (error) {
    throw new CategoryDiscoveryError(
      `Could not create the audit log at ${logPath}: ${error.message}`,
      { code: 'log_write_failed', url: root.href, stage: 'log', logFile: logPath, summary: emptySummary() },
    );
  }

  const runId = randomUUID();

  try {
    log.write({
      event: 'run_started',
      runId,
      url: root.href,
      startedAt: new Date().toISOString(),
      options: { maxPages, timeoutMs, retries, minDelayMs },
    });

    const fetchPage = createFetcher({ fetchFn, log, runId, timeoutMs, retries, minDelayMs, sleep });
    const crawl = await crawlCategory({
      root,
      fetchPage,
      log,
      runId,
      maxPages,
      extractOptions: { defuddleFn: defuddle, debug },
      pageEntries,
    });
    const summary = summarize(crawl.pages, crawl.totalFetchAttempts);
    const markdown = mergeCategory({ pages: crawl.pages, logFile: logPath, summary });
    log.write({ event: 'run_summary', runId, finishedAt: new Date().toISOString(), summary });
    return { markdown, logFile: logPath, summary };
  } catch (error) {
    if (error?.code === 'log_write_failed') {
      throw new CategoryDiscoveryError(error.message, {
        code: 'log_write_failed',
        url: root.href,
        stage: 'log',
        logFile: logPath,
        summary: emptySummary(),
      });
    }
    if (error instanceof CategoryDiscoveryError) {
      error.logFile = logPath;
      if (error.summary) {
        log.write({ event: 'run_summary', runId, finishedAt: new Date().toISOString(), summary: error.summary });
      }
      throw error;
    }
    log.write({
      event: 'run_summary',
      runId,
      finishedAt: new Date().toISOString(),
      summary: { ...emptySummary(), partial: true, fatal: String(error?.message ?? error) },
    });
    throw error;
  } finally {
    log.close();
  }
}
