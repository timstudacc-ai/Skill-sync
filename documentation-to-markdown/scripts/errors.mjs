export class CategoryDiscoveryError extends Error {
  constructor(message, { code, url, stage, logFile = null, summary }) {
    super(message);
    this.name = 'CategoryDiscoveryError';
    this.code = code;
    this.url = url;
    this.stage = stage;
    this.logFile = logFile;
    this.summary = summary;
  }
}

export function emptySummary() {
  return {
    discoveredPages: 0,
    attemptedPages: 0,
    extractedPages: 0,
    failedPages: 0,
    failedUrls: [],
    skippedPages: 0,
    skippedUrls: [],
    totalFetchAttempts: 0,
    partial: false,
  };
}
