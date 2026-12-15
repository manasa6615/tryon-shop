export const maxDuration = 300;

const REQUEST_TIMEOUT_MS = 295_000;

const FORWARDED_REQUEST_HEADERS = [
  "authorization",
  "content-type",
  "content-length",
  "accept",
  "user-agent",
];

const HOP_BY_HOP_RESPONSE_HEADERS = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

function resolveBackendBaseUrl() {
  const boundUrl = process.env.BACKEND_URL || process.env.INTERNAL_API_URL;
  if (boundUrl && boundUrl.trim()) {
    return boundUrl.trim().replace(/\/+$/, "");
  }
  if (process.env.NODE_ENV === "development") {
    return "http://127.0.0.1:8000";
  }
  return null;
}

async function proxyToBackend(request) {
  const baseUrl = resolveBackendBaseUrl();
  if (!baseUrl) {
    return Response.json(
      { detail: "Backend service binding (BACKEND_URL) is not configured." },
      { status: 503 }
    );
  }

  const urlObj = request.nextUrl || new URL(request.url);
  const targetUrl = `${baseUrl}${urlObj.pathname}${urlObj.search}`;

  const headers = new Headers();
  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value !== null) {
      headers.set(name, value);
    }
  }
  // Avoid upstream gzip compression so binary/streamed Content-Length & headers pass through intact
  headers.set("accept-encoding", "identity");

  const method = request.method.toUpperCase();
  const hasBody = method !== "GET" && method !== "HEAD" && request.body !== null;

  const fetchOptions = {
    method,
    headers,
    cache: "no-store",
    redirect: "manual",
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  };

  if (hasBody) {
    fetchOptions.body = request.body;
    fetchOptions.duplex = "half";
  }

  try {
    const upstream = await fetch(targetUrl, fetchOptions);

    const responseHeaders = new Headers();
    upstream.headers.forEach((value, key) => {
      if (!HOP_BY_HOP_RESPONSE_HEADERS.has(key.toLowerCase())) {
        responseHeaders.set(key, value);
      }
    });

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders,
    });
  } catch (err) {
    const isTimeout =
      err?.name === "TimeoutError" || err?.name === "AbortError";
    return Response.json(
      {
        detail: isTimeout
          ? "The backend request timed out. Please try again."
          : "Unable to reach the backend service.",
      },
      { status: isTimeout ? 504 : 502 }
    );
  }
}

export async function GET(request) {
  return proxyToBackend(request);
}

export async function POST(request) {
  return proxyToBackend(request);
}

export async function PUT(request) {
  return proxyToBackend(request);
}

export async function PATCH(request) {
  return proxyToBackend(request);
}

export async function DELETE(request) {
  return proxyToBackend(request);
}

export async function OPTIONS(request) {
  return proxyToBackend(request);
}

export async function HEAD(request) {
  return proxyToBackend(request);
}
