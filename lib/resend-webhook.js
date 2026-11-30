// Resend webhooks (added 2026-11-27): tells us when a launch-alert confirmation email bounces.
// Resend signs each webhook with Svix: headers svix-id, svix-timestamp, svix-signature ("v1,<base64> v1,<base64>"), the signature
// being HMAC-SHA256 over `${id}.${timestamp}.${body}` keyed with the base64 part of the signing secret ("whsec_<base64>").
// Pure functions only (Web Crypto), so they run in the Worker and in Node tests (tests/resend-webhook.test.mjs).

const enc = new TextEncoder();

function b64decode(s) {
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function b64encode(bytes) {
  let s = '';
  for (const b of new Uint8Array(bytes)) s += String.fromCharCode(b);
  return btoa(s);
}

// Same result as ===, but takes the same time wherever the strings differ.
function sameString(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

/** True when the signature header holds a valid v1 signature for this body, and the timestamp is within `toleranceSeconds`. */
export async function verifyResendWebhook({ secret, id, timestamp, signature, body, now = Date.now(), toleranceSeconds = 300 }) {
  if (!secret || !id || !timestamp || !signature) return false;
  const ts = Number(timestamp);
  if (!Number.isFinite(ts) || Math.abs(now / 1000 - ts) > toleranceSeconds) return false;
  let key;
  try {
    key = await crypto.subtle.importKey('raw', b64decode(secret.replace(/^whsec_/, '')), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  } catch (e) {
    return false;
  }
  const expected = b64encode(await crypto.subtle.sign('HMAC', key, enc.encode(`${id}.${timestamp}.${body}`)));
  return String(signature).split(' ').some(part => {
    const [version, sig] = part.split(',');
    return version === 'v1' && !!sig && sameString(sig, expected);
  });
}

/** The two launch-alert confirmations: "You're on the list! Here's what we know..." (federal) and "You're on the list: <program>". */
export function isAlertConfirmation(subject) {
  return /^You(?:'|’)re on the list/i.test(String(subject || ''));
}

/** Pulls what we need from a Resend event: its type, the recipients, the subject and whether a bounce is permanent. */
export function readEvent(raw) {
  let ev;
  try { ev = JSON.parse(raw); } catch (e) { return null; }
  const d = ev && ev.data ? ev.data : {};
  const to = (Array.isArray(d.to) ? d.to : [d.to]).filter(Boolean).map(x => String(x).toLowerCase().replace(/^.*<([^>]+)>.*$/, '$1').trim());
  const bounce = d.bounce || {};
  return {
    type: String(ev.type || ''),
    to,
    subject: String(d.subject || ''),
    permanent: String(bounce.type || '').toLowerCase() !== 'transient',
    reason: String(bounce.message || bounce.subType || bounce.type || '').slice(0, 300)
  };
}
