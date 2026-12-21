import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

import worker, { type Env } from '../src/index.ts';

function makeEnv(
  overrides: Partial<Env> = {},
  onQuickAction?: (action: string, options: Record<string, unknown>) => Promise<Response>,
): Env {
  return {
    BROWSER: {
      quickAction:
        onQuickAction ??
        (async () =>
          new Response(new Uint8Array([137, 80, 78, 71]), {
            status: 200,
            headers: { 'Content-Type': 'image/png' },
          })),
    },
    MOD_BROWSER_TOKEN: 'test-worker-token',
    ALLOWED_HOSTS: 'demo.example.test, cockpit.example.test',
    ...overrides,
  };
}

describe('mod-browser worker', () => {
  it('serves /health without authentication', async () => {
    const res = await worker.fetch(new Request('https://worker.example.test/health'), makeEnv());
    assert.equal(res.status, 200);
    assert.deepEqual(await res.json(), { status: 'ok', worker: 'mod-browser' });
  });

  it('rejects missing, malformed, or mismatched bearer tokens with 401', async () => {
    const env = makeEnv();
    const headerCases: Record<string, string>[] = [
      {},
      { Authorization: 'Basic abc' },
      { Authorization: 'Bearer wrong-token' },
    ];
    for (const headers of headerCases) {
      const res = await worker.fetch(
        new Request('https://worker.example.test/?url=https://demo.example.test/', { headers }),
        env,
      );
      assert.equal(res.status, 401);
      assert.deepEqual(await res.json(), { error: 'Unauthorized' });
    }

    const noSecretRes = await worker.fetch(
      new Request('https://worker.example.test/?url=https://demo.example.test/', {
        headers: { Authorization: 'Bearer test-worker-token' },
      }),
      makeEnv({ MOD_BROWSER_TOKEN: '' }),
    );
    assert.equal(noSecretRes.status, 401);
  });

  it('rejects missing, non-HTTPS, credentialed, or disallowed target URLs with 400', async () => {
    const env = makeEnv();
    const auth = { Authorization: 'Bearer test-worker-token' };
    const credentialedUrl = new URL('https://demo.example.test/');
    credentialedUrl.username = 'demo-user';
    credentialedUrl.password = 'demo-pass'; // pragma: allowlist secret
    for (const target of [
      '',
      'not-a-url',
      'http://demo.example.test/',
      credentialedUrl.toString(),
      'https://evil.example.test/',
    ]) {
      const qs = target ? `?url=${encodeURIComponent(target)}` : '';
      const res = await worker.fetch(new Request(`https://worker.example.test/${qs}`, { headers: auth }), env);
      assert.equal(res.status, 400, `expected 400 for ${target || '<empty>'}`);
      assert.deepEqual(await res.json(), { error: 'Invalid or disallowed target url' });
    }
  });

  it('rejects non-finite viewport dimensions and clamps out-of-range dimensions', async () => {
    const auth = { Authorization: 'Bearer test-worker-token' };
    const invalidRes = await worker.fetch(
      new Request('https://worker.example.test/?url=https://demo.example.test/&width=abc', { headers: auth }),
      makeEnv(),
    );
    assert.equal(invalidRes.status, 400);
    assert.deepEqual(await invalidRes.json(), { error: 'Invalid viewport dimensions' });

    let capturedAction = '';
    let capturedOptions: Record<string, unknown> = {};
    const env = makeEnv({}, async (action, options) => {
      capturedAction = action;
      capturedOptions = options;
      return new Response('ok', { status: 200, headers: { 'Content-Type': 'image/png' } });
    });

    const clampedRes = await worker.fetch(
      new Request('https://worker.example.test/?url=https://demo.example.test/screen&width=9999&height=50', {
        headers: auth,
      }),
      env,
    );
    assert.equal(clampedRes.status, 200);
    assert.equal(capturedAction, 'screenshot');
    assert.deepEqual(capturedOptions, {
      url: 'https://demo.example.test/screen',
      viewport: { width: 3840, height: 240 },
      gotoOptions: { waitUntil: 'load' },
      waitForTimeout: 4000,
    });
  });

  it('returns 500 when browser rendering fails', async () => {
    const env = makeEnv({}, async () => {
      throw new Error('browser unavailable');
    });
    const res = await worker.fetch(
      new Request('https://worker.example.test/?url=https://cockpit.example.test/', {
        headers: { Authorization: 'Bearer test-worker-token' },
      }),
      env,
    );
    assert.equal(res.status, 500);
    assert.deepEqual(await res.json(), { error: 'Screenshot capture failed' });
  });
});
