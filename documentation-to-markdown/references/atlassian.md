# Atlassian Support content-platform (SAC) sites

Sites such as `support.atlassian.com` are server-rendered static HTML pages
built on Atlassian's internal content platform ("SAC" — the page HTML exposes
`class="content-platform-support"` and a Contentful-backed
`window.__APP_INITIAL_STATE__` payload). Responses come from S3/CloudFront as
ordinary HTML; there is no JavaScript-only navigation and no access challenge in
the normal case.

The platform is **not** Sphinx, MkDocs Material, or Devsite. Its documentation
hierarchy also is not encoded in URL path prefixes:

```text
https://support.atlassian.com/bitbucket-cloud/docs/build-test-and-deploy-with-pipelines/
https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/
https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/
```

The first page is a topic set ("collection") whose cards list 30 topics. Every
card and every descendant is a sibling slug under `/bitbucket-cloud/docs/`.
Prefix-only crawling with `convertDocumentationCategory` therefore returns only
the root page: `isInScope` checks `url.pathname.startsWith(descendantPrefix(root))`,
and `/bitbucket-cloud/docs/configure-your-first-pipeline/` does not start with
`/bitbucket-cloud/docs/build-test-and-deploy-with-pipelines/`. No descendant is
followed.

Do not try to fix this by widening the prefix to `/bitbucket-cloud/docs/`: that
pulls in the entire product documentation tree (all 10 top-level documentation
areas), not the requested topic. Use the page tree instead.

## 1. Identify the platform and its page model

Signs of this platform in the raw HTML:

- `<html class="content-platform-support" ...>`
- `<meta name="product-name" content="Bitbucket">` and
  `<meta name="page-type" content="Documentation">`
- An HTML comment with `COMMIT:` / `RELEASE_VERSION: sac@...`
- `window.__APP_INITIAL_STATE__ = { ... }` in an inline script
- `data-testid="page-template"`, `data-testid="pagetree"`,
  `data-testid="topic_set_body"`, `data-testid="topic-card"`
- Article bodies live in a Confluence ADF renderer wrapper:
  `.ak-renderer-wrapper` (the suffix `sac-adf-*` class names are generated and
  may change between releases)
- Code blocks are `[data-testid="renderer-code-block"] code` with one
  `<span data-testid="renderer-code-block-line-N">` per line

Three page kinds appear under `/docs/`:

1. **Collection page** (for example
   `/bitbucket-cloud/docs/build-test-and-deploy-with-pipelines/`): `entry.type`
   is `collection`; `<main>` contains an anthology hero and a
   `ul.cards__inner` list of topic cards; each `a.cards__link` points to one
   topic.
2. **Topic set page** (for example
   `/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/`): has an intro
   body in `.ak-renderer-wrapper` (sometimes absent) plus a card list under
   `[data-testid="topic_set_body"] .cards`; the card button says "View topics".
3. **Topic article page** (for example
   `/bitbucket-cloud/docs/configure-your-first-pipeline/`): a leaf page with a
   single `.ak-renderer-wrapper` body; the card button says "View topic".

All three kinds end up in the page tree with their complete `childList`.

## 2. Read membership from `window.__APP_INITIAL_STATE__`, not URL prefixes

The inline script assigns a JavaScript object literal (unquoted keys, trailing
commas) with these useful keys:

- `entry`: the current page's Contentful entry (`id`, `title`, `url`,
  `pageType`, `type`, `body`, `bodyRenderedAdf`, `tableOfContents`, ...)
- `pageTree`: an array of root nodes for the **whole product** (all 10 Bitbucket
  Cloud documentation areas, e.g. *Get started*, *Repositories*, *Pipelines*,
  *Plans and settings*, ...)
- `contentType`, `contentAri`, `featureFlags`, `featuredEntries`

Each page-tree node has this shape:

```json
{
  "id": "2ZmjqGP1TPgnK6HXxrfqks",
  "updatedAt": "2025-09-25T13:03:47.625Z",
  "slug": "/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/",
  "title": "Get started with Bitbucket Pipelines",
  "description": "...",
  "childList": [ ... ]
}
```

`childList` is the authoritative, ordered membership. It is depth-first
preorder: parent first, then each child's subtree in document order. Titles in
the tree are clean visible page titles (no `| Bitbucket Cloud | Atlassian
Support` suffix) and are the right headings for merged Markdown.

The rendered sidebar (`[data-testid="pagetree"]`) contains the same hierarchy
but is truncated/collapsed in places; treat it only as a visual cross-check.
`/sitemap.xml` and `/bitbucket-cloud.xml` list URLs without hierarchy and
include pages outside the requested topic; do not use them as the primary
membership source.

### Safe parsing

Never `eval` the inline script or run it in a `vm` context: fetched pages are
untrusted data and the literal could contain code-constructor escapes. The
site-specific adapter contains a small tokenizer/recursive-descent parser for
the JSON-like subset used by this payload (objects, arrays, single/double
quoted strings with escapes, numbers, `true`/`false`/`null`/`undefined`,
comments, trailing commas):

```text
scripts/Atlassian/page-tree.mjs
```

Exports:

- `extractInitialState(html)` — parse the whole state object
- `extractPageTree(html)` — return `state.pageTree` or `null`
- `findPageTreeNode(pageTree, url)` — find a node by normalized pathname
- `flattenTopicEntries(node, origin)` — deterministic preorder
  `[{ url, depth, title, label }]` for the node and all descendants
- `listChildTopics(pageTree, categoryUrl)` — the immediate child topics
  (`{ title, url }`) of the node matching `categoryUrl`
- `fetchPageTreeFromUrl(pageUrl, { fetch, timeoutMs, headers })` — fetch one
  static HTML page and parse its tree (`{ pageTree, html, finalUrl }`)
- `convertDocumentationTopic(topicUrl, { pageTree, ...conversionOptions })` —
  convert one tree node and its whole subtree into one merged Markdown result

The parser throws if the payload stops looking like data instead of silently
skipping code. If `pageTree` is missing, the platform changed or the page is
JavaScript-only; stop and inspect the page rather than guessing the structure.

## 3. Convert one output file per topic

`convertDocumentationTopic` flattens the topic node's subtree into an explicit
ordered `pageEntries` list and passes it to the generic API:

```js
convertDocumentationCategory(topicUrl, {
  ...conversionOptions,
  pageEntries: [
    { url: topicUrl, depth: 0, title: 'Get started with Bitbucket Pipelines', label: ... },
    { url: childUrl, depth: 1, title: 'Configure your first pipeline', label: ... },
    // ... depth-first preorder, parent before descendants
  ],
});
```

`pageEntries` is a generic crawler option added for sites whose membership is
not URL-prefix based. In explicit mode the crawler:

- fetches exactly the supplied URLs in order and never follows links;
- skips the URL-prefix scope check but still rejects an off-origin redirect;
- deduplicates by normalized requested/final URL;
- keeps all retry, timeout, politeness, challenge detection, audit-log,
  extraction, omission-notice, and deterministic-merger behavior;
- requires the first entry to be the category root URL.

Site-specific extraction is isolated in `scripts/Atlassian/page-tree.mjs`
(`atlassianDefuddle`) and passed through the generic `defuddle` option; the
general `scripts/extractor.mjs` is not modified for this site. The adapter:

- flattens each code block's per-line spans to plain code text, which prevents
  Defuddle from inserting a blank line between every code line;
- selects `main .ak-renderer-wrapper` for article bodies and topic-set intros;
- falls back to `[data-testid="topic_set_body"] .cards` for topic-set pages
  that have no intro body (otherwise the generic fallback pulls in the
  "Was this helpful?" / "Still need help?" footer chrome);
- keeps hidden elements (`removeHiddenElements: false`) so language/content
  tabs are not dropped.

Example that produces one merged Markdown document and one audit log per
top-level topic of a collection page:

```js
import { writeFile } from 'node:fs/promises';
import path from 'node:path';
import {
  fetchPageTreeFromUrl,
  listChildTopics,
  convertDocumentationTopic,
} from '<skill-dir>/scripts/Atlassian/page-tree.mjs';

const INDEX_URL = 'https://support.atlassian.com/bitbucket-cloud/docs/build-test-and-deploy-with-pipelines/';
const outDir = process.cwd();

const { pageTree } = await fetchPageTreeFromUrl(INDEX_URL);
const topics = listChildTopics(pageTree, INDEX_URL);

for (const topic of topics) {
  const fileBase = topic.title.replace(/[^A-Za-z0-9._ -]/g, '_').replace(/\s+/g, ' ').trim();
  const logStamp = new Date().toISOString().replace(/[:.]/g, '-');
  const result = await convertDocumentationTopic(topic.url, {
    pageTree,
    cwd: outDir,
    logFile: `audit-logs/${fileBase}-${logStamp}.audit.jsonl`,
  });
  await writeFile(path.join(outDir, `${fileBase}.md`), result.markdown, { flag: 'wx' });
  console.log(JSON.stringify({
    topic: topic.title,
    pages: result.topic.pages,
    outputFile: `${fileBase}.md`,
    logFile: result.logFile,
    summary: result.summary,
  }));
}
```

Create the `audit-logs` directory first if you use it. Keep sections sequential
and leave `maxPages` (default 200), `timeoutMs`, `retries`, and `minDelayMs`
(250 ms) bounded.

If the deliverable is one Markdown file per **individual article** instead of
one file per top-level topic, recursively walk `childList` and call
`convertDocumentationTopic` for each node; each call writes the node and its
subtree, so use leaf nodes for per-page files or call
`convertDocumentationCategory` with a one-element `pageEntries` list.

### Topic counts on a real collection page

The Bitbucket Pipelines collection has 30 top-level topic cards and 125
descendant pages in total (126 tree nodes including the collection root). Some
topics are single articles ("View topic"); most are topic sets ("View topics")
with 2–17 children. One file per topic yields 30 `.md` files and 30 audit logs.

## 4. Other Atlassian products on the same platform

The same structure appears on other Atlassian Support products, for example:

- `https://support.atlassian.com/jira-cloud/...`
- `https://support.atlassian.com/confluence-cloud/...`
- `https://support.atlassian.com/jira-service-management-cloud/...`

The product prefix changes (`/jira-cloud/docs/...`, `/confluence-cloud/docs/...`)
but the HTML platform, `window.__APP_INITIAL_STATE__`, `pageTree`, and flat
slug layout are the same. Start from the product's documentation landing page
(`https://support.atlassian.com/<product>/resources/` or a documentation
collection URL the user supplies), parse its `pageTree`, find the node matching
the requested collection or topic pathname, and use the same adapter.

## 5. Expected behavior, limits, and checks

- **Static HTML only.** No browser is needed and no browser should be used.
  If a challenge page or JS-only shell appears, stop and report it; do not
  attempt to bypass it.
- **`pageTree` is product-wide.** Always locate the node by exact normalized
  pathname; never treat the whole tree or a sidebar list as the requested scope.
- **Titles and slugs come from the tree.** The adapter passes tree titles as
  `titleHint`; the crawler uses them for merged headings instead of document
  `<title>` values that include the product/site suffix.
- **Redirects and stale entries.** If a tree slug redirects to another slug on
  the same origin, the crawler records the final URL and deduplicates; an
  off-origin redirect is recorded as `redirect_out_of_scope`. A permanent 404
  in the tree becomes an omission notice and appears in `failedUrls`.
- **Extraction fallback.** Topic-set pages without an ADF intro use the cards
  selector; if neither selector exists, Defuddle auto-detection runs. Raw HTML
  tables in Defuddle output are valid Markdown and are not rewritten.
- **Do not mix site logic into general scripts.** Keep new site-specific
  parsers/extractors under `scripts/<Product>/` and add a reference file under
  `references/`.

Quick checklist:

1. Fetch the collection/index page once; confirm it is static HTML and parse
   `pageTree` safely.
2. Verify the node matching the requested pathname exists and has `childList`.
3. Decide whether the deliverable is per top-level topic or per individual
   article.
4. Call `convertDocumentationTopic` sequentially with unique `.md` and `.jsonl`
   paths, never overwriting existing outputs.
5. Report extracted/failed/skipped counts, failed/skipped URLs, fetch attempts,
   output paths, and audit-log paths; explain that prefix crawling would have
   excluded sibling-slug descendants.
