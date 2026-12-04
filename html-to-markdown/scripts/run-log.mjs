import { closeSync, openSync, writeSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import path from 'node:path';

export function resolveLogFile(explicitLogFile, cwd = process.cwd()) {
  if (explicitLogFile) return path.resolve(cwd, explicitLogFile);
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  return path.join(cwd, `documentation-category-${stamp}-${randomUUID().slice(0, 8)}.jsonl`);
}

export class RunLog {
  constructor(filePath) {
    this.filePath = filePath;
    this.fd = openSync(filePath, 'wx');
    this.closed = false;
  }

  write(event) {
    const line = `${JSON.stringify(event)}\n`;
    try {
      writeSync(this.fd, line);
    } catch (error) {
      this.close();
      const fatal = new Error(`Audit log write failed for ${this.filePath}: ${error.message}`);
      fatal.code = 'log_write_failed';
      throw fatal;
    }
  }

  close() {
    if (this.closed) return;
    this.closed = true;
    try {
      closeSync(this.fd);
    } catch {}
  }
}
