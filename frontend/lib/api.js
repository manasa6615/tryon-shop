/**
 * lib/api.js - Lightweight Fetch Wrapper for FastAPI Backend
 *
 * Handles:
 * 1. Base URL configuration (NEXT_PUBLIC_API_URL or fallback http://localhost:8000)
 * 2. Automatic JWT Authorization Bearer header injection from localStorage
 * 3. 401 Unauthorized interception: cleans up auth state and redirects to /login
 * 4. Automatic JSON and FormData handling with student-friendly error messages
 */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const TOKEN_KEY = "tryon_token";
export const USER_KEY = "tryon_user";

// Safe localStorage access helper (guards against SSR window undefined)
export const getToken = () => {
  if (typeof window !== "undefined") {
    return localStorage.getItem(TOKEN_KEY);
  }
  return null;
};

export const setToken = (token) => {
  if (typeof window !== "undefined") {
    localStorage.setItem(TOKEN_KEY, token);
  }
};

export const getUser = () => {
  if (typeof window !== "undefined") {
    try {
      const stored = localStorage.getItem(USER_KEY);
      return stored ? JSON.parse(stored) : null;
    } catch {
      return null;
    }
  }
  return null;
};

export const setUser = (user) => {
  if (typeof window !== "undefined") {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
};

export const clearAuth = () => {
  if (typeof window !== "undefined") {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }
};

export const logout = () => {
  clearAuth();
  if (typeof window !== "undefined") {
    window.location.href = "/login";
  }
};

/**
 * Core API request wrapper
 * @param {string} endpoint - API path (e.g. "/products" or "/auth/login")
 * @param {object} options - Fetch options (method, headers, body, etc.)
 */
export async function apiFetch(endpoint, options = {}) {
  const url = `${API_BASE_URL}${endpoint.startsWith("/") ? endpoint : `/${endpoint}`}`;

  // Build headers
  const headers = { ...options.headers };

  // Attach JWT Bearer token if present
  const token = getToken();
  if (token && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  // Handle body: automatically convert objects to JSON unless already FormData or string
  let body = options.body;
  if (body && typeof body === "object" && !(body instanceof FormData)) {
    if (!headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    body = JSON.stringify(body);
  }

  try {
    const response = await fetch(url, {
      ...options,
      headers,
      body,
    });

    // Intercept 401 Unauthorized: clear expired credentials and redirect to login
    if (response.status === 401) {
      clearAuth();
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
        window.location.href = `/login?redirect=${encodeURIComponent(window.location.pathname)}`;
      }
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Session expired. Please log in again.");
    }

    // Try parsing JSON response
    const contentType = response.headers.get("content-type") || "";
    let data;
    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (!response.ok) {
      const errorMessage =
        (data && data.detail) ||
        (typeof data === "string" && data) ||
        `Request failed with status ${response.status}`;
      throw new Error(errorMessage);
    }

    return data;
  } catch (err) {
    throw err;
  }
}

// Convenient HTTP verb helpers
export const api = {
  get: (endpoint, options = {}) => apiFetch(endpoint, { ...options, method: "GET" }),
  post: (endpoint, body, options = {}) =>
    apiFetch(endpoint, { ...options, method: "POST", body }),
  put: (endpoint, body, options = {}) =>
    apiFetch(endpoint, { ...options, method: "PUT", body }),
  delete: (endpoint, options = {}) =>
    apiFetch(endpoint, { ...options, method: "DELETE" }),
};

export default api;
