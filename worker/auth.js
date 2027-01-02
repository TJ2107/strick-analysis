const FIREBASE_JWKS_URL =
  "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com";
const PRINCIPAL_ADMIN_EMAIL = "cyber.kan587@gmail.com";
const JWKS_REFRESH_GUARD_URL = "https://strick-analysis.invalid/firebase-jwks-refresh";

function decodeBase64Url(value) {
  if (!/^[A-Za-z0-9_-]+$/.test(value)) return null;
  try {
    const base64 = value.replaceAll("-", "+").replaceAll("_", "/");
    const binary = atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, "="));
    return Uint8Array.from(binary, (character) => character.charCodeAt(0));
  } catch {
    return null;
  }
}

function decodeJsonSegment(value) {
  const bytes = decodeBase64Url(value);
  if (!bytes) return null;
  try {
    const parsed = JSON.parse(new TextDecoder().decode(bytes));
    return parsed && typeof parsed === "object" && !Array.isArray(parsed)
      ? parsed
      : null;
  } catch {
    return null;
  }
}

function isFirebaseTokenClaims(payload, projectId, nowSeconds) {
  return payload.aud === projectId
    && payload.iss === `https://securetoken.google.com/${projectId}`
    && typeof payload.sub === "string"
    && payload.sub.length > 0
    && payload.sub.length <= 128
    && typeof payload.exp === "number"
    && Number.isFinite(payload.exp)
    && payload.exp > nowSeconds
    && typeof payload.iat === "number"
    && Number.isFinite(payload.iat)
    && payload.iat <= nowSeconds
    && typeof payload.auth_time === "number"
    && Number.isFinite(payload.auth_time)
    && payload.auth_time <= nowSeconds;
}

function parseFirebaseToken(token, projectId, nowSeconds) {
  if (typeof token !== "string" || token.length > 8192) return null;
  const segments = token.split(".");
  if (segments.length !== 3) return null;

  const header = decodeJsonSegment(segments[0]);
  const payload = decodeJsonSegment(segments[1]);
  const signature = decodeBase64Url(segments[2]);
  if (
    !header ||
    header.alg !== "RS256" ||
    typeof header.kid !== "string" ||
    !payload ||
    !signature ||
    !isFirebaseTokenClaims(payload, projectId, nowSeconds)
  ) {
    return null;
  }
  return { header, payload, signature, signingInput: `${segments[0]}.${segments[1]}` };
}

export async function verifyFirebaseTokenWithKeys(
  token,
  projectId,
  jwks,
  nowSeconds = Math.floor(Date.now() / 1000),
) {
  const parsed = parseFirebaseToken(token, projectId, nowSeconds);
  if (!parsed) return null;
  const jwk = jwks.keys.find((key) =>
    key.kid === parsed.header.kid &&
    key.kty === "RSA" &&
    key.use === "sig" &&
    key.alg === "RS256",
  );
  if (!jwk) return null;

  const publicKey = await crypto.subtle.importKey(
    "jwk",
    jwk,
    { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" },
    false,
    ["verify"],
  );
  const signingInput = new TextEncoder().encode(parsed.signingInput);
  const validSignature = await crypto.subtle.verify(
    "RSASSA-PKCS1-v1_5",
    publicKey,
    parsed.signature,
    signingInput,
  );
  return validSignature ? parsed.payload : null;
}

async function loadFirebaseJwks(forceRefresh = false) {
  const cacheKey = new Request(FIREBASE_JWKS_URL);
  if (!forceRefresh) {
    try {
      const cached = await caches.default.match(cacheKey);
      if (cached) {
        const jwks = await cached.json();
        if (Array.isArray(jwks.keys)) return jwks;
        await caches.default.delete(cacheKey);
      }
    } catch (cacheError) {
      console.warn("Could not read cached Firebase signing keys:", cacheError);
    }
  }

  const response = await fetch(FIREBASE_JWKS_URL, {
    headers: { Accept: "application/json" },
    signal: AbortSignal.timeout(5_000),
  });
  if (!response.ok) {
    throw new Error(`Firebase signing keys returned HTTP ${response.status}.`);
  }
  const cacheableResponse = response.clone();
  const jwks = await response.json();
  if (!Array.isArray(jwks.keys)) {
    throw new Error("Firebase returned an invalid signing key set.");
  }
  try {
    await caches.default.put(cacheKey, cacheableResponse);
  } catch (cacheError) {
    console.warn("Could not cache Firebase signing keys:", cacheError);
  }
  return jwks;
}

async function mayRefreshFirebaseJwks() {
  const guardKey = new Request(JWKS_REFRESH_GUARD_URL);
  try {
    if (await caches.default.match(guardKey)) return false;
    await caches.default.put(
      guardKey,
      new Response("refresh", {
        headers: { "Cache-Control": "public, max-age=60" },
      }),
    );
    return true;
  } catch (cacheError) {
    console.warn("Could not guard Firebase signing key refresh:", cacheError);
    return false;
  }
}

export async function verifyFirebaseIdToken(token, projectId) {
  if (typeof projectId !== "string" || projectId.length === 0) {
    throw new Error("FIREBASE_PROJECT_ID is not configured.");
  }

  const parsed = parseFirebaseToken(token, projectId, Math.floor(Date.now() / 1000));
  if (!parsed) return null;
  let jwks = await loadFirebaseJwks();
  let verified = await verifyFirebaseTokenWithKeys(token, projectId, jwks);
  const hasKey = jwks.keys.some((key) => key.kid === parsed.header.kid);
  if (!verified && !hasKey && await mayRefreshFirebaseJwks()) {
    jwks = await loadFirebaseJwks(true);
    verified = await verifyFirebaseTokenWithKeys(token, projectId, jwks);
  }
  return verified;
}

function isPrincipalAdministrator(claims) {
  return claims.email === PRINCIPAL_ADMIN_EMAIL && claims.email_verified === true;
}

export function hasGoogleSignInProvider(claims) {
  return claims.firebase?.sign_in_provider === "google.com";
}

export function hasApprovedProfileAccess(document) {
  const fields = document?.fields ?? {};
  return fields.accessApproved?.booleanValue === true
    && fields.accessDisabled?.booleanValue !== true;
}

export async function authorizeApiRequest(request, env) {
  const authorization = request.headers.get("Authorization") ?? "";
  const tokenMatch = /^Bearer ([^\s]+)$/.exec(authorization);
  if (!tokenMatch) {
    return {
      authorized: false,
      status: 401,
      detail: "Connectez-vous avec votre compte Google.",
    };
  }

  const claims = await verifyFirebaseIdToken(
    tokenMatch[1],
    env.FIREBASE_PROJECT_ID,
  );
  if (!claims) {
    return {
      authorized: false,
      status: 401,
      detail: "La session Google est invalide ou expirée.",
    };
  }
  if (!hasGoogleSignInProvider(claims)) {
    return {
      authorized: false,
      status: 403,
      detail: "Connectez-vous avec un compte Google.",
    };
  }
  if (typeof env.FIREBASE_DATABASE_ID !== "string" || !env.FIREBASE_DATABASE_ID) {
    throw new Error("FIREBASE_DATABASE_ID is not configured.");
  }
  if (isPrincipalAdministrator(claims)) return { authorized: true };

  const profileUrl = new URL(
    `https://firestore.googleapis.com/v1/projects/${encodeURIComponent(env.FIREBASE_PROJECT_ID)}/databases/${encodeURIComponent(env.FIREBASE_DATABASE_ID)}/documents/users/${encodeURIComponent(claims.sub)}`,
  );
  const profileResponse = await fetch(profileUrl, {
    headers: { Authorization: `Bearer ${tokenMatch[1]}` },
    signal: AbortSignal.timeout(10_000),
  });
  if (profileResponse.status === 404) {
    return {
      authorized: false,
      status: 403,
      detail: "Votre demande d’accès est en attente de validation.",
    };
  }
  if (profileResponse.status === 401 || profileResponse.status === 403) {
    return {
      authorized: false,
      status: 403,
      detail: "Votre compte n’est pas approuvé ou son accès est suspendu.",
    };
  }
  if (!profileResponse.ok) {
    throw new Error(`Firestore access check returned HTTP ${profileResponse.status}.`);
  }

  const profile = await profileResponse.json();
  if (!hasApprovedProfileAccess(profile)) {
    return {
      authorized: false,
      status: 403,
      detail: "Votre compte n’est pas approuvé ou son accès est suspendu.",
    };
  }
  return { authorized: true };
}
