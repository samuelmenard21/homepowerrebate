// Loads the whole Worker (lead-router.js plus worker/*.js) the way Cloudflare does: bundled into one module.
// Catches a missing export, a missing import or a load-order error in the split, which would otherwise
// only show up in production. Needs esbuild (installed in node_modules); skipped if it is not there.
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

const esbuild = 'node_modules/.bin/esbuild';

test('the split Worker loads and answers basic requests', { skip: !existsSync(esbuild) }, async () => {
  const out = join(mkdtempSync(join(tmpdir(), 'worker-')), 'bundle.mjs');
  execFileSync(esbuild, ['lead-router.js', '--bundle', '--format=esm', '--loader:.json=json', '--log-level=error', `--outfile=${out}`]);
  const worker = (await import(pathToFileURL(out).href)).default;
  assert.equal(typeof worker.fetch, 'function');
  assert.equal(typeof worker.scheduled, 'function');

  const preflight = await worker.fetch(new Request('https://x.test/submit', { method: 'OPTIONS' }), {}, {});
  assert.equal(preflight.status, 204);

  const unknown = await worker.fetch(new Request('https://x.test/no-such-route', { method: 'POST' }), {}, {});
  assert.equal(unknown.status, 404);

  const wrongMethod = await worker.fetch(new Request('https://x.test/alert/count', { method: 'POST' }), {}, {});
  assert.equal(wrongMethod.status, 405);
});
