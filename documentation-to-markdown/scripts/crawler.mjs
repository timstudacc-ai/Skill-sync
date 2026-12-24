import { parseHTML } from 'linkedom';
import { extractLinks, isInScope, parseHttpUrl } from './scope.mjs';
import { detectChallenge } from './fetcher.mjs';
import { extractPage, documentTitle } from './extractor.mjs';
import { CategoryDiscoveryError } from './errors.mjs';

export function summarize(pages, totalFetchAttempts) {
  const extracted = pages.filter((p) => p.outcome === 'extracted');
  const failed = pages.filter((p) => p.outcome === 'failed');
  const skipped = pages.filter((p) => p.outcome === 'skipped');
  const attempted = pages.filter((p) => p.outcome !== 'skipped');
  return {
    discoveredPages: pages.length,
    attemptedPages: attempted.length,
    extractedPages: extracted.length,
    failedPages: failed.length,
    failedUrls: failed.map((p) => p.url),
    skippedPages: skipped.length,
    skippedUrls: skipped.map((p) => p.url),
    totalFetchAttempts,
    partial: failed.length > 0 || skipped.length > 0,
  };
}

export async function crawlCategory({ root, fetchPage, log, runId, maxPages, extractOptions = {}, pageEntries = null }) {
  const visited = new Map();
  const pages = [];
  let totalFetchAttempts = 0;
  let attemptedCount = 0;
  const explicitMode = Array.isArray(pageEntries);

  const record = (entry) => {
    pages.push(entry);
    visited.set(entry.url, entry);
    if (entry.finalUrl && !visited.has(entry.finalUrl)) visited.set(entry.finalUrl, entry);
    const event = {
      event: 'page_result',
      runId,
      url: entry.url,
      finalUrl: entry.finalUrl ?? null,
      attempts: entry.attempts ?? 0,
      outcome: entry.outcome,
    };
    if (entry.outcome === 'failed') {
      event.failureStage = entry.stage;
      event.errorCode = entry.code;
      if (typeof entry.status === 'number') event.status = entry.status;
      if (entry.challenge) event.challenge = entry.challenge;
    }
    log.write(event);
    return entry;
  };

  let stack;
  if (explicitMode) {
    if (pageEntries.length === 0) {
      throw new CategoryDiscoveryError('pageEntries must contain at least the category root URL', {
        code: 'invalid_page_entries',
        url: root.href,
        stage: 'input',
        summary: summarize(pages, totalFetchAttempts),
      });
    }
    const normalized = pageEntries.map((entry) => {
      const rawUrl = typeof entry === 'string' ? entry : entry?.url;
      const url = rawUrl instanceof URL ? parseHttpUrl(rawUrl.href) : parseHttpUrl(String(rawUrl ?? ''), root.href);
      if (!url) {
        throw new CategoryDiscoveryError(`Invalid page entry URL: ${rawUrl}`, {
          code: 'invalid_page_entries',
          url: root.href,
          stage: 'input',
          summary: summarize(pages, totalFetchAttempts),
        });
      }
      const title = typeof entry === 'object' && entry !== null && typeof entry.title === 'string'
        ? entry.title.replace(/\s+/g, ' ').trim()
        : null;
      return {
        url,
        depth: Number.isInteger(entry?.depth) && entry.depth >= 0 ? entry.depth : 0,
        label: (typeof entry === 'object' && entry !== null && (entry.label || entry.title)) || title || null,
        titleHint: title,
        isRoot: false,
      };
    });
    if (normalized[0].url.href !== root.href) {
      throw new CategoryDiscoveryError('The first pageEntries item must be the category root URL', {
        code: 'invalid_page_entries',
        url: root.href,
        stage: 'input',
        summary: summarize(pages, totalFetchAttempts),
      });
    }
    normalized[0].isRoot = true;
    stack = [...normalized].reverse();
  } else {
    stack = [{ url: root, depth: 0, label: null, titleHint: null, isRoot: true }];
  }

  while (stack.length > 0) {
    const node = stack.pop();
    if (visited.has(node.url.href)) continue;

    if (!node.isRoot && attemptedCount >= maxPages) {
      const entry = {
        url: node.url.href,
        finalUrl: null,
        depth: node.depth,
        label: node.label,
        outcome: 'skipped',
        reason: 'max_pages',
        attempts: 0,
      };
      pages.push(entry);
      visited.set(entry.url, entry);
      log.write({ event: 'page_skipped', runId, url: entry.url, reason: 'max_pages', depth: node.depth, label: node.label });
      continue;
    }

    attemptedCount += 1;
    const result = await fetchPage(node.url);
    totalFetchAttempts += result.attempts ?? 0;

    if (!result.ok) {
      const entry = record({
        url: node.url.href,
        finalUrl: result.finalUrl ?? null,
        depth: node.depth,
        label: node.label,
        outcome: 'failed',
        stage: result.stage ?? 'fetch',
        code: result.code ?? 'network_error',
        status: result.status ?? null,
        attempts: result.attempts ?? 0,
      });
      if (node.isRoot) {
        throw new CategoryDiscoveryError(`Root category page could not be fetched (${entry.code})`, {
          code: entry.code,
          url: entry.url,
          stage: entry.stage,
          summary: summarize(pages, totalFetchAttempts),
        });
      }
      continue;
    }

    const finalUrl = parseHttpUrl(result.finalUrl, node.url.href) ?? node.url;

    if (!node.isRoot && (finalUrl.origin !== root.origin || (!explicitMode && !isInScope(finalUrl, root)))) {
      record({
        url: node.url.href,
        finalUrl: finalUrl.href,
        depth: node.depth,
        label: node.label,
        outcome: 'failed',
        stage: 'scope',
        code: 'redirect_out_of_scope',
        attempts: result.attempts ?? 0,
      });
      continue;
    }
    if (node.isRoot && finalUrl.origin !== root.origin) {
      record({
        url: node.url.href,
        finalUrl: finalUrl.href,
        depth: 0,
        label: null,
        outcome: 'failed',
        stage: 'scope',
        code: 'root_redirect_out_of_origin',
        attempts: result.attempts ?? 0,
      });
      throw new CategoryDiscoveryError(`Root category URL redirected out of its origin to ${finalUrl.href}`, {
        code: 'root_redirect_out_of_origin',
        url: node.url.href,
        stage: 'scope',
        summary: summarize(pages, totalFetchAttempts),
      });
    }

    if (finalUrl.href !== node.url.href && visited.has(finalUrl.href)) {
      record({
        url: node.url.href,
        finalUrl: finalUrl.href,
        depth: node.depth,
        label: node.label,
        outcome: 'duplicate',
        attempts: result.attempts ?? 0,
      });
      continue;
    }

    let doc;
    try {
      doc = parseHTML(result.html).document;
    } catch (error) {
      const entry = record({
        url: node.url.href,
        finalUrl: finalUrl.href,
        depth: node.depth,
        label: node.label,
        outcome: 'failed',
        stage: 'extract',
        code: 'parse_error',
        attempts: result.attempts ?? 0,
      });
      if (node.isRoot) {
        throw new CategoryDiscoveryError('Root category page HTML could not be parsed for link discovery', {
          code: 'root_discovery_failed',
          url: entry.url,
          stage: 'extract',
          summary: summarize(pages, totalFetchAttempts),
        });
      }
      continue;
    }

    const challengeName = detectChallenge(result.html, doc);
    if (challengeName) {
      const entry = record({
        url: node.url.href,
        finalUrl: finalUrl.href,
        depth: node.depth,
        label: node.label,
        outcome: 'failed',
        stage: 'challenge',
        code: 'access_challenge',
        challenge: challengeName,
        attempts: result.attempts ?? 0,
      });
      if (node.isRoot) {
        throw new CategoryDiscoveryError(`Root category page is behind an access challenge (${challengeName}); no Markdown was produced`, {
          code: 'access_challenge',
          url: entry.url,
          stage: 'challenge',
          summary: summarize(pages, totalFetchAttempts),
        });
      }
      continue;
    }

    const extraction = await extractPage(doc, result.html, finalUrl.href, extractOptions);
    record({
      url: node.url.href,
      finalUrl: finalUrl.href,
      depth: node.depth,
      label: node.label,
      attempts: result.attempts ?? 0,
      outcome: extraction.ok ? 'extracted' : 'failed',
      stage: extraction.ok ? null : 'extract',
      code: extraction.ok ? null : extraction.code,
      title: node.titleHint || extraction.title || null,
      htmlTitle: documentTitle(doc),
      markdown: extraction.ok ? extraction.markdown : null,
      format: extraction.format,
    });

    if (explicitMode) continue;
    const links = extractLinks(doc, finalUrl);
    for (const link of [...links].reverse()) {
      if (!isInScope(link.url, root)) continue;
      if (visited.has(link.url.href)) continue;
      stack.push({ url: link.url, depth: node.depth + 1, label: link.label, isRoot: false });
    }
  }

  return { pages, totalFetchAttempts };
}
