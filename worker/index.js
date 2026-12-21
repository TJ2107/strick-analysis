import { DurableObject } from "cloudflare:workers";

const API_PORT = 8080;
const API_HEALTH_URL = "http://container/api/health";
const MATCHES_STORAGE_KEY = "matches-response";
const CONTAINER_INACTIVITY_TIMEOUT_MS = 5 * 60 * 1000;

export class StrickApiContainer extends DurableObject {
  async fetch(request) {
    const requestUrl = new URL(request.url);

    if (request.method === "GET" && requestUrl.pathname === "/api/matches") {
      const cachedResponse = await this.ctx.storage.get(MATCHES_STORAGE_KEY);
      if (cachedResponse !== undefined) {
        return Response.json(cachedResponse);
      }
    }

    const container = this.ctx.container;
    if (!container) {
      throw new Error("The Strick Analysis container is not configured.");
    }

    if (!container.running) {
      container.start({
        image: container.images.base,
        instance: "basic",
        enableInternet: true,
      });
    }
    await container.setInactivityTimeout(CONTAINER_INACTIVITY_TIMEOUT_MS);

    const port = container.getTcpPort(API_PORT);
    await this.waitForApi(port);

    requestUrl.protocol = "http:";
    requestUrl.host = "container";
    const forwardedRequest = new Request(requestUrl, request);
    forwardedRequest.headers.delete("host");

    const response = await port.fetch(forwardedRequest);
    if (
      response.ok &&
      request.method === "POST" &&
      requestUrl.pathname === "/api/matches/refresh"
    ) {
      const matchesResponse = await response.clone().json();
      await this.ctx.storage.put(MATCHES_STORAGE_KEY, matchesResponse);
    }

    return response;
  }

  async waitForApi(port) {
    let lastError;

    for (let attempt = 0; attempt < 100; attempt += 1) {
      try {
        const response = await port.fetch(API_HEALTH_URL, {
          signal: AbortSignal.timeout(1000),
        });
        await response.body?.cancel();
        if (response.ok) {
          return;
        }
        lastError = new Error(`API health check returned ${response.status}.`);
      } catch (error) {
        lastError = error;
      }

      await scheduler.wait(200);
    }

    throw new Error("The Strick Analysis API container did not become ready.", {
      cause: lastError,
    });
  }
}

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (pathname === "/api" || pathname.startsWith("/api/")) {
      return env.STRICK_API.getByName("strick-api").fetch(request);
    }

    return env.ASSETS.fetch(request);
  },
};
