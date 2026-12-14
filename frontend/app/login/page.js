"use client";

import React, { useState, Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirectPath = searchParams.get("redirect") || "/";
  const { login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage("");

    if (!email || !password) {
      setErrorMessage("Please enter both email and password.");
      return;
    }

    setLoading(true);

    try {
      // Backend /auth/login uses FastAPI OAuth2PasswordRequestForm (username & password)
      const formParams = new URLSearchParams();
      formParams.append("username", email.trim().toLowerCase());
      formParams.append("password", password);

      const data = await apiFetch("/auth/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body: formParams.toString(),
      });

      // Update auth context state with token and user
      login(data.access_token, data.user);
      router.push(redirectPath);
    } catch (err) {
      setErrorMessage(err.message || "Failed to sign in. Please verify your credentials.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full max-w-md space-y-8 bg-white p-8 sm:p-10 rounded-3xl shadow-sm border border-stone-200/80">
      {/* Header */}
      <div className="text-center">
        <div className="mx-auto w-12 h-12 rounded-2xl bg-stone-900 text-amber-400 flex items-center justify-center font-bold text-xl mb-4 shadow-sm">
          ✦
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
          Welcome back
        </h1>
        <p className="mt-2 text-sm text-stone-600">
          Sign in to access your virtual fitting room & fit profile.
        </p>
      </div>

      {/* Error Alert */}
      {errorMessage && (
        <div
          className="p-4 rounded-2xl bg-red-50 border border-red-200/80 text-red-700 text-sm flex items-start gap-3"
          id="login-error-alert"
        >
          <span className="text-red-500 font-bold">✕</span>
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Login Form */}
      <form onSubmit={handleSubmit} className="mt-8 space-y-5" id="login-form">
        <div>
          <label
            htmlFor="email-address"
            className="block text-xs font-semibold uppercase tracking-wider text-stone-700 mb-1.5"
          >
            Email Address
          </label>
          <input
            id="email-address"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="w-full px-4 py-3 rounded-xl bg-stone-50 border border-stone-200 text-stone-900 placeholder-stone-600 text-sm focus:outline-none focus:bg-white focus:border-stone-900 focus:ring-2 focus:ring-stone-900/10 transition-all"
          />
        </div>

        <div>
          <label
            htmlFor="password"
            className="block text-xs font-semibold uppercase tracking-wider text-stone-700 mb-1.5"
          >
            Password
          </label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="w-full px-4 py-3 rounded-xl bg-stone-50 border border-stone-200 text-stone-900 placeholder-stone-600 text-sm focus:outline-none focus:bg-white focus:border-stone-900 focus:ring-2 focus:ring-stone-900/10 transition-all"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          id="login-submit-btn"
          className="w-full py-3.5 px-4 rounded-xl text-white font-semibold text-sm bg-stone-900 hover:bg-stone-800 active:scale-[0.99] disabled:opacity-50 disabled:pointer-events-none shadow-sm hover:shadow transition-all flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <svg className="animate-spin h-4 w-4 text-white" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
              </svg>
              Signing In...
            </>
          ) : (
            "Sign In to Your Account"
          )}
        </button>
      </form>

      {/* Footer Link */}
      <div className="pt-4 border-t border-stone-100 text-center text-sm text-stone-600">
        Don&apos;t have an account yet?{" "}
        <Link
          href="/register"
          className="font-bold text-stone-900 hover:text-amber-600 transition-colors"
          id="link-to-register"
        >
          Create an account
        </Link>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <div className="flex-1 flex items-center justify-center px-4 py-12 sm:px-6 lg:px-8">
      <Suspense fallback={<div className="text-sm text-stone-500 font-medium">Loading login...</div>}>
        <LoginForm />
      </Suspense>
    </div>
  );
}
