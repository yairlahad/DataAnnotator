// Talking to the server's API: JSON requests, and keeping only the newest answer of a kind.
export async function request(path, { method = "GET", json } = {}) {
  // JSON from the server's API (path under /api); json, if given, is sent as the body. An error carries the server's message.
  const opts = json === undefined ? { method } : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(json) };
  const r = await fetch("/api" + path, opts);
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new Error((body && body.detail) || r.statusText);
  return body;
}

const asked = {};  // kind of request -> how many were made, so only the newest one's answer is used

export function newest(kind) {
  // A check for a request of this kind about to be made: true only while no newer one of the kind was made since, so
  // a slow answer (e.g. a collection on an unreachable share) never shows over a newer one the person asked for.
  const n = asked[kind] = (asked[kind] || 0) + 1;
  return () => asked[kind] === n;
}
