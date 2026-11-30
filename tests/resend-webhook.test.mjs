// Run: node tests/resend-webhook.test.mjs
import { webcrypto } from 'node:crypto';
import assert from 'node:assert/strict';
if (!globalThis.crypto) globalThis.crypto = webcrypto;
const { verifyResendWebhook, isAlertConfirmation, readEvent } = await import('../lib/resend-webhook.js');

const secretBytes = webcrypto.getRandomValues(new Uint8Array(24));
const secret = 'whsec_' + Buffer.from(secretBytes).toString('base64');
const body = JSON.stringify({ type: 'email.bounced', data: { to: ['alert-test@example.com'], subject: "You're on the list! Here's what we know", bounce: { type: 'Permanent', message: 'Recipient not found' } } });
const id = 'msg_123', now = 1_800_000_000_000, ts = String(Math.floor(now / 1000));
const key = await webcrypto.subtle.importKey('raw', secretBytes, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
const sig = Buffer.from(await webcrypto.subtle.sign('HMAC', key, new TextEncoder().encode(`${id}.${ts}.${body}`))).toString('base64');

assert.equal(await verifyResendWebhook({ secret, id, timestamp: ts, signature: 'v1,' + sig, body, now }), true, 'valid signature');
assert.equal(await verifyResendWebhook({ secret, id, timestamp: ts, signature: 'v1,AAAA v1,' + sig, body, now }), true, 'second signature in the list');
assert.equal(await verifyResendWebhook({ secret, id, timestamp: ts, signature: 'v1,' + sig, body: body + ' ', now }), false, 'body changed');
assert.equal(await verifyResendWebhook({ secret, id: 'msg_999', timestamp: ts, signature: 'v1,' + sig, body, now }), false, 'id changed');
assert.equal(await verifyResendWebhook({ secret, id, timestamp: ts, signature: 'v2,' + sig, body, now }), false, 'wrong version');
assert.equal(await verifyResendWebhook({ secret, id, timestamp: ts, signature: 'v1,' + sig, body, now: now + 10 * 60 * 1000 }), false, 'stale timestamp');
assert.equal(await verifyResendWebhook({ secret: 'whsec_' + Buffer.from('other-secret-bytes').toString('base64'), id, timestamp: ts, signature: 'v1,' + sig, body, now }), false, 'wrong secret');
assert.equal(await verifyResendWebhook({ secret: '', id, timestamp: ts, signature: 'v1,' + sig, body, now }), false, 'no secret');
assert.equal(await verifyResendWebhook({ secret: '%%%not base64%%%', id, timestamp: ts, signature: 'v1,' + sig, body, now }), false, 'bad secret never throws');

assert.equal(isAlertConfirmation("You're on the list! Here's what we know about the heat pump rebate"), true);
assert.equal(isAlertConfirmation('You’re on the list: Nova Scotia HARP'), true);
assert.equal(isAlertConfirmation('Welcome. Your 10 best reads on Alberta'), false);
assert.equal(isAlertConfirmation(''), false);

const ev = readEvent(body);
assert.deepEqual([ev.type, ev.to, ev.permanent, ev.reason], ['email.bounced', ['alert-test@example.com'], true, 'Recipient not found']);
assert.equal(readEvent('{"type":"email.bounced","data":{"to":["Name <A@B.com>"],"bounce":{"type":"Transient"}}}').permanent, false);
assert.deepEqual(readEvent('{"type":"email.bounced","data":{"to":["Name <A@B.com>"]}}').to, ['a@b.com']);
assert.equal(readEvent('not json'), null);
console.log('resend-webhook: all checks passed');
