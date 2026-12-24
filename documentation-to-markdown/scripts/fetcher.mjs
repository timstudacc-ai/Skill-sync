const RETRYABLE_STATUSES = new Set([408, 425, 429, 500, 502, 503, 504]);
const MAX_BACKOFF_MS = 15000;
const MAX_RETRY_AFTER_MS = 30000;
const USER_AGENT = 'documentation-category-markdown/1.0 (node fetch)';

export const challengeMatchers = [
  {
    name: 'anubis',
    test(html, document) {
      if (document.querySelector('script#anubis_challenge')) return true;
      if (/<script[^>]+id=["']?anubis_challenge/i.test(html)) return true;
      if (document.querySelector('link[href*="anubis"]')) return true;
      const title = document.querySelector('title')?.textContent ?? '';
      return /just a moment|making sure you'?re (a )?human|not a bot/i.test(title);
    },
  },
];

export function detectChallenge(html, document) {
  for (const matcher of challengeMatchers) {
    try {
      if (matcher.test(html, document)) return matcher.name;
    } catch {}
  }
  return null;
}

export function parseRetryAfter(headerValue, now = Date.now()) {
  if (!headerValue) return null;
  const seconds = Number(headerValue);
  if (Number.isFinite(seconds) && seconds >= 0) return Math.min(seconds * 1000, MAX_RETRY_AFTER_MS);
  const date = Date.parse(headerValue);
  if (!Number.isNaN(date)) return Math.min(Math.max(date - now, 0), MAX_RETRY_AFTER_MS);
  return null;
}

function isTransientError(error) {
  if (!error) return false;
  if (error.name === 'TimeoutError' || error.name === 'AbortError') return true;
  if (error.name === 'TypeError') return true;
  if (typeof error.code === 'string' && /^ERR_(NETWORK|UND_ERR|SOCKET)/.test(error.code)) return true;
  return false;
}

export function createFetcher({
  fetchFn = globalThis.fetch,
  log,
  runId,
  timeoutMs,
  retries,
  minDelayMs,
  sleep,
  now = () => Date.now(),
}) {
  let lastRequestAt = 0;

  async function politeness() {
    if (!lastRequestAt || minDelayMs <= 0) return;
    const wait = minDelayMs - (now() - lastRequestAt);
    if (wait > 0) await sleep(wait);
  }

  return async function fetchPage(url) {
    const requested = url.href;
    let attempts = 0;
    for (let attempt = 1; attempt <= retries + 1; attempt += 1) {
      await politeness();
      attempts = attempt;
      lastRequestAt = now();
      const startedAt = new Date(lastRequestAt).toISOString();
      const startMs = lastRequestAt;
      const event = {
        event: 'fetch_attempt',
        runId,
        url: requested,
        attempt,
        startedAt,
      };
      let retryDelayMs = null;
      try {
        const response = await fetchFn(requested, {
          redirect: 'follow',
          signal: AbortSignal.timeout(timeoutMs),
          headers: {
            'user-agent': USER_AGENT,
            accept: 'text/html,application/xhtml+xml;q=0.9,*/*;q=0.8',
          },
        });
        const status = response.status;
        const finalUrl = response.url ? String(response.url) : requested;
        event.durationMs = now() - startMs;
        event.status = status;
        event.finalUrl = finalUrl;
        if (status >= 400) {
          if (RETRYABLE_STATUSES.has(status) && attempt <= retries) {
            const retryAfter = parseRetryAfter(response.headers?.get?.('retry-after'), now());
            const backoff = Math.min(MAX_BACKOFF_MS, Math.max(minDelayMs, 1) * 2 ** (attempt - 1));
            retryDelayMs = retryAfter !== null ? Math.min(retryAfter, MAX_RETRY_AFTER_MS) : Math.round(backoff * (1 + Math.random() * 0.3));
            event.retryDelayMs = retryDelayMs;
            log.write(event);
            await sleep(retryDelayMs);
            continue;
          }
          log.write(event);
          return { ok: false, stage: 'fetch', code: 'http_error', status, finalUrl, attempts, requested };
        }
        let html;
        try {
          html = await response.text();
        } catch (error) {
          event.error = String(error?.message ?? error);
          log.write(event);
          if (attempt <= retries) {
            const backoff = Math.min(MAX_BACKOFF_MS, Math.max(minDelayMs, 1) * 2 ** (attempt - 1));
            retryDelayMs = Math.round(backoff * (1 + Math.random() * 0.3));
            await sleep(retryDelayMs);
            continue;
          }
          return { ok: false, stage: 'fetch', code: 'network_error', status, finalUrl, attempts, requested, error: event.error };
        }
        log.write(event);
        return { ok: true, status, finalUrl, html, attempts, requested };
      } catch (error) {
        event.durationMs = now() - startMs;
        event.error = `${error?.name ?? 'Error'}: ${error?.message ?? String(error)}`;
        const timedOut = error?.name === 'TimeoutError' || error?.name === 'AbortError';
        const code = timedOut ? 'timeout' : 'network_error';
        if (isTransientError(error) && attempt <= retries) {
          const backoff = Math.min(MAX_BACKOFF_MS, Math.max(minDelayMs, 1) * 2 ** (attempt - 1));
          retryDelayMs = Math.round(backoff * (1 + Math.random() * 0.3));
          event.retryDelayMs = retryDelayMs;
          log.write(event);
          await sleep(retryDelayMs);
          continue;
        }
        log.write(event);
        return { ok: false, stage: 'fetch', code, attempts, requested, error: event.error };
      }
    }
    return { ok: false, stage: 'fetch', code: 'network_error', attempts, requested };
  };
}
