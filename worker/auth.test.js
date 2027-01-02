import assert from "node:assert/strict";
import test from "node:test";
import {
  authorizeApiRequest,
  hasApprovedProfileAccess,
  hasGoogleSignInProvider,
  verifyFirebaseIdToken,
  verifyFirebaseTokenWithKeys,
} from "./auth.js";

const PROJECT_ID = "example-project";
const DATABASE_ID = "ai-studio-55247b97-af2f-4aa6-bb70-97bd3c9ee603";
const NOW = 1_800_000_000;
const encoder = new TextEncoder();

function base64UrlEncode(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

function encodeJson(value) {
  return base64UrlEncode(encoder.encode(JSON.stringify(value)));
}

async function createToken(keyPair, claims) {
  const header = encodeJson({ alg: "RS256", kid: "test-key", typ: "JWT" });
  const payload = encodeJson(claims);
  const signingInput = `${header}.${payload}`;
  const signature = await crypto.subtle.sign(
    "RSASSA-PKCS1-v1_5",
    keyPair.privateKey,
    encoder.encode(signingInput),
  );
  return `${signingInput}.${base64UrlEncode(new Uint8Array(signature))}`;
}

const keyPairPromise = crypto.subtle.generateKey(
  {
    name: "RSASSA-PKCS1-v1_5",
    modulusLength: 2048,
    publicExponent: new Uint8Array([1, 0, 1]),
    hash: "SHA-256",
  },
  true,
  ["sign", "verify"],
);

test("accepts a signed, current Firebase ID token for the configured project", async () => {
  const keyPair = await keyPairPromise;
  const publicJwk = await crypto.subtle.exportKey("jwk", keyPair.publicKey);
  const jwks = {
    keys: [{ ...publicJwk, kid: "test-key", alg: "RS256", use: "sig" }],
  };
  const token = await createToken(keyPair, {
    aud: PROJECT_ID,
    iss: `https://securetoken.google.com/${PROJECT_ID}`,
    sub: "approved-user",
    iat: NOW - 60,
    exp: NOW + 3600,
    auth_time: NOW - 60,
    firebase: { sign_in_provider: "google.com" },
  });

  const claims = await verifyFirebaseTokenWithKeys(token, PROJECT_ID, jwks, NOW);
  assert.equal(claims?.sub, "approved-user");
});

test("rejects a token with a changed payload or a mismatched project", async () => {
  const keyPair = await keyPairPromise;
  const publicJwk = await crypto.subtle.exportKey("jwk", keyPair.publicKey);
  const jwks = {
    keys: [{ ...publicJwk, kid: "test-key", alg: "RS256", use: "sig" }],
  };
  const claims = {
    aud: PROJECT_ID,
    iss: `https://securetoken.google.com/${PROJECT_ID}`,
    sub: "approved-user",
    iat: NOW - 60,
    exp: NOW + 3600,
    auth_time: NOW - 60,
    firebase: { sign_in_provider: "google.com" },
  };
  const token = await createToken(keyPair, claims);
  const [header, payload, signature] = token.split(".");
  assert.ok(payload);
  const tampered = `${header}.${encodeJson({ ...claims, sub: "other-user" })}.${signature}`;

  assert.equal(await verifyFirebaseTokenWithKeys(tampered, PROJECT_ID, jwks, NOW), null);
  assert.equal(await verifyFirebaseTokenWithKeys(token, "another-project", jwks, NOW), null);
});

test("rejects expired tokens and tokens issued in the future", async () => {
  const keyPair = await keyPairPromise;
  const publicJwk = await crypto.subtle.exportKey("jwk", keyPair.publicKey);
  const jwks = {
    keys: [{ ...publicJwk, kid: "test-key", alg: "RS256", use: "sig" }],
  };
  const expiredToken = await createToken(keyPair, {
    aud: PROJECT_ID,
    iss: `https://securetoken.google.com/${PROJECT_ID}`,
    sub: "approved-user",
    iat: NOW - 3600,
    exp: NOW - 1,
    auth_time: NOW - 3600,
    firebase: { sign_in_provider: "google.com" },
  });
  const futureToken = await createToken(keyPair, {
    aud: PROJECT_ID,
    iss: `https://securetoken.google.com/${PROJECT_ID}`,
    sub: "approved-user",
    iat: NOW + 1,
    exp: NOW + 3600,
    auth_time: NOW,
    firebase: { sign_in_provider: "google.com" },
  });

  assert.equal(await verifyFirebaseTokenWithKeys(expiredToken, PROJECT_ID, jwks, NOW), null);
  assert.equal(await verifyFirebaseTokenWithKeys(futureToken, PROJECT_ID, jwks, NOW), null);
});

test("caches Firebase signing keys so later requests do not refetch them", async () => {
  const keyPair = await keyPairPromise;
  const publicJwk = await crypto.subtle.exportKey("jwk", keyPair.publicKey);
  const jwks = {
    keys: [{ ...publicJwk, kid: "test-key", alg: "RS256", use: "sig" }],
  };
  const nowSeconds = Math.floor(Date.now() / 1000);
  const token = await createToken(keyPair, {
    aud: PROJECT_ID,
    iss: `https://securetoken.google.com/${PROJECT_ID}`,
    sub: "approved-user",
    iat: nowSeconds - 60,
    exp: nowSeconds + 3600,
    auth_time: nowSeconds - 60,
    firebase: { sign_in_provider: "google.com" },
  });
  const originalFetch = globalThis.fetch;
  const originalCaches = globalThis.caches;
  const cache = new Map();
  let fetchCount = 0;
  globalThis.caches = {
    default: {
      async match(request) {
        return cache.get(request.url)?.clone();
      },
      async put(request, response) {
        cache.set(request.url, response.clone());
      },
    },
  };
  globalThis.fetch = async () => {
    fetchCount += 1;
    return new Response(JSON.stringify(jwks), {
      headers: { "Cache-Control": "public, max-age=300" },
    });
  };

  try {
    assert.equal((await verifyFirebaseIdToken(token, PROJECT_ID))?.sub, "approved-user");
    assert.equal((await verifyFirebaseIdToken(token, PROJECT_ID))?.sub, "approved-user");
    assert.equal(fetchCount, 1);
  } finally {
    globalThis.fetch = originalFetch;
    if (originalCaches === undefined) Reflect.deleteProperty(globalThis, "caches");
    else globalThis.caches = originalCaches;
  }
});

test("checks user approval in the configured named Firestore database", async () => {
  const keyPair = await keyPairPromise;
  const publicJwk = await crypto.subtle.exportKey("jwk", keyPair.publicKey);
  const jwks = {
    keys: [{ ...publicJwk, kid: "test-key", alg: "RS256", use: "sig" }],
  };
  const nowSeconds = Math.floor(Date.now() / 1000);
  const token = await createToken(keyPair, {
    aud: PROJECT_ID,
    iss: `https://securetoken.google.com/${PROJECT_ID}`,
    sub: "approved-user",
    iat: nowSeconds - 60,
    exp: nowSeconds + 3600,
    auth_time: nowSeconds - 60,
    firebase: { sign_in_provider: "google.com" },
  });
  const originalFetch = globalThis.fetch;
  const originalCaches = globalThis.caches;
  const cache = new Map();
  let firestoreUrl;
  globalThis.caches = {
    default: {
      async match(request) {
        return cache.get(request.url)?.clone();
      },
      async put(request, response) {
        cache.set(request.url, response.clone());
      },
    },
  };
  globalThis.fetch = async (input) => {
    const requestUrl = input instanceof URL
      ? input.href
      : input instanceof Request ? input.url : String(input);
    if (requestUrl.startsWith("https://www.googleapis.com/")) {
      return new Response(JSON.stringify(jwks), {
        headers: { "Cache-Control": "public, max-age=300" },
      });
    }
    firestoreUrl = requestUrl;
    return new Response(JSON.stringify({
      fields: { accessApproved: { booleanValue: true } },
    }));
  };

  try {
    const authorization = await authorizeApiRequest(
      new Request("https://example.test/api/matches", {
        headers: { Authorization: `Bearer ${token}` },
      }),
      { FIREBASE_PROJECT_ID: PROJECT_ID, FIREBASE_DATABASE_ID: DATABASE_ID },
    );
    assert.deepEqual(authorization, { authorized: true });
    assert.equal(
      new URL(firestoreUrl).pathname,
      `/v1/projects/${PROJECT_ID}/databases/${DATABASE_ID}/documents/users/approved-user`,
    );
  } finally {
    globalThis.fetch = originalFetch;
    if (originalCaches === undefined) Reflect.deleteProperty(globalThis, "caches");
    else globalThis.caches = originalCaches;
  }
});

test("only approved, non-suspended Firestore profiles grant API access", () => {
  assert.equal(hasApprovedProfileAccess(null), false);
  assert.equal(hasApprovedProfileAccess({
    fields: { accessApproved: { booleanValue: false } },
  }), false);
  assert.equal(hasApprovedProfileAccess({
    fields: { accessApproved: { booleanValue: true } },
  }), true);
  assert.equal(hasApprovedProfileAccess({
    fields: {
      accessApproved: { booleanValue: true },
      accessDisabled: { booleanValue: true },
    },
  }), false);
});

test("only Google sign-in sessions may use protected APIs", () => {
  assert.equal(hasGoogleSignInProvider({
    firebase: { sign_in_provider: "google.com" },
  }), true);
  assert.equal(hasGoogleSignInProvider({
    firebase: { sign_in_provider: "password" },
  }), false);
  assert.equal(hasGoogleSignInProvider({}), false);
});

test("rejects API requests that do not include a Google bearer token", async () => {
  const authorization = await authorizeApiRequest(
    new Request("https://example.test/api/matches"),
    {},
  );
  assert.deepEqual(authorization, {
    authorized: false,
    status: 401,
    detail: "Connectez-vous avec votre compte Google.",
  });
});
