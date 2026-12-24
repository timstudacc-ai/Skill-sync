function flatten(text) {
  return String(text).replace(/\s+/g, ' ').trim();
}

function titleLevel(depth) {
  return Math.min(depth + 1, 6);
}

function fenceMarker(line) {
  const match = line.match(/^\s{0,3}(`{3,}|~{3,})/);
  return match ? match[1][0].repeat(3) : null;
}

export function demoteHeadings(markdown, shift) {
  const lines = markdown.split('\n');
  let fence = null;
  const out = [];
  for (const line of lines) {
    if (fence) {
      if (line.trimStart().startsWith(fence) && line.trim().replace(/[^~`]/g, '').length >= fence.length) fence = null;
      out.push(line);
      continue;
    }
    const marker = fenceMarker(line);
    if (marker) {
      fence = marker;
      out.push(line);
      continue;
    }
    const heading = line.match(/^(#{1,6})(\s+\S)/);
    if (heading) {
      const level = Math.min(heading[1].length + shift, 6);
      out.push(`${'#'.repeat(level)}${line.slice(heading[1].length)}`);
      continue;
    }
    out.push(line);
  }
  return out.join('\n');
}

export function normalizeBlankLines(text) {
  const lines = text.split('\n');
  let fence = null;
  const out = [];
  let blanks = 0;
  for (const line of lines) {
    if (fence) {
      if (line.trimStart().startsWith(fence) && line.trim().replace(/[^~`]/g, '').length >= fence.length) fence = null;
      out.push(line);
      continue;
    }
    const marker = fenceMarker(line);
    if (marker) {
      fence = marker;
      blanks = 0;
      out.push(line);
      continue;
    }
    if (line.trim() === '') {
      blanks += 1;
      if (blanks <= 1) out.push('');
      continue;
    }
    blanks = 0;
    out.push(line);
  }
  return out.join('\n');
}

function failureReason(record) {
  const stage = record.stage ?? 'unknown';
  const code = record.code ?? 'unknown';
  const status = typeof record.status === 'number' ? ` HTTP ${record.status}` : '';
  return `${stage} failure: ${code}${status}`;
}

function sectionFor(record, logFile) {
  const level = titleLevel(record.depth);
  const hash = '#'.repeat(level);
  const source = record.finalUrl ?? record.url;
  const headingText = flatten(record.title || record.htmlTitle || record.label || source);
  const heading = `${hash} ${headingText}`;
  if (record.outcome === 'extracted') {
    return `${heading}\n\nSource: ${source}\n\n${demoteHeadings(record.markdown, level)}`;
  }
  if (record.outcome === 'skipped') {
    const reason = record.reason === 'max_pages' ? `excluded by the maxPages limit (${record.reason})` : record.reason;
    return `${heading}\n\nSource: ${source}\n\n> This page was not fetched: ${reason}. Its URL is listed in the conversion summary and the audit log: ${logFile}`;
  }
  return `${heading}\n\nSource: ${source}\n\n> This page could not be included (${failureReason(record)}). Exact accounting is in the audit log: ${logFile}`;
}

function summarySection(summary, logFile) {
  const parts = [
    '## Conversion summary',
    '',
    `- Extracted pages: ${summary.extractedPages}`,
    `- Failed pages: ${summary.failedPages}`,
    `- Skipped pages: ${summary.skippedPages}`,
  ];
  if (summary.failedUrls.length > 0) {
    parts.push('', 'Failed URLs:');
    for (const url of summary.failedUrls) parts.push(`- ${url}`);
  }
  if (summary.skippedUrls.length > 0) {
    parts.push('', 'Skipped URLs:');
    for (const url of summary.skippedUrls) parts.push(`- ${url}`);
  }
  parts.push('', `Audit log: ${logFile}`);
  return parts.join('\n');
}

export function mergeCategory({ pages, logFile, summary }) {
  const sections = [];
  for (const record of pages) {
    if (record.outcome === 'duplicate') continue;
    sections.push(sectionFor(record, logFile));
  }
  let markdown = `${sections.join('\n\n---\n\n')}\n`;
  if (summary.failedPages > 0 || summary.skippedPages > 0) {
    markdown = `${markdown}\n---\n\n${summarySection(summary, logFile)}\n`;
  }
  return normalizeBlankLines(markdown);
}
