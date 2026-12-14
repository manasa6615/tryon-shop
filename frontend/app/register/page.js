"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const { login } = useAuth();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage("");

    if (!name.trim()) {
      setErrorMessage("Please enter your full name.");
      return;
    }

    if (!email.trim()) {
      setErrorMessage("Please enter a valid email address.");
      return;
    }

    // Backend validation rule: 8 to 72 characters
    if (password.length < 8 || password.length > 72) {
      setErrorMessage("Password must be between 8 and 72 characters long.");
      return;
    }

    setLoading(true);

    try {
      // POST /auth/register on FastAPI backend
      const data = await api.post("/auth/register", {
        name: name.trim(),
        email: email.trim().toLowerCase(),
        password: password,
      });

      // Automatically authenticate user with returned access token
      login(data.access_token, data.user);

      // Redirect to profile to setup measurements and optional photo
      router.push("/profile");
    } catch (err) {
      setErrorMessage(
        err.message || "Registration failed. An account with this email may already exist."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center px-4 py-12 sm:px-6 lg:px-8">
      <div className="w-full max-w-md space-y-8 bg-white p-8 sm:p-10 rounded-3xl shadow-sm border border-stone-200/80">
        
        {/* Header */}
        <div className="text-center">
          <div className="mx-auto w-12 h-12 rounded-2xl bg-stone-900 text-amber-400 flex items-center justify-center font-bold text-xl mb-4 shadow-sm">
            ✦
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
            Create an account
          </h1>
          <p className="mt-2 text-sm text-stone-600">
            Get personalized size recommendations and try on real clothing with AI.
          </p>
        </div>

        {/* Error Alert */}
        {errorMessage && (
          <div
            className="p-4 rounded-2xl bg-red-50 border border-red-200/80 text-red-700 text-sm flex items-start gap-3"
            id="register-error-alert"
          >
            <span className="text-red-500 font-bold">✕</span>
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Registration Form */}
        <form onSubmit={handleSubmit} className="mt-8 space-y-5" id="register-form">
          <div>
            <label
              htmlFor="full-name"
              className="block text-xs font-semibold uppercase tracking-wider text-stone-700 mb-1.5"
            >
              Full Name
            </label>
            <input
              id="full-name"
              name="name"
              type="text"
              autoComplete="name"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Jane Doe"
              className="w-full px-4 py-3 rounded-xl bg-stone-50 border border-stone-200 text-stone-900 placeholder-stone-600 text-sm focus:outline-none focus:bg-white focus:border-stone-900 focus:ring-2 focus:ring-stone-900/10 transition-all"
            />
          </div>

          <div>
            <label
              htmlFor="register-email"
              className="block text-xs font-semibold uppercase tracking-wider text-stone-700 mb-1.5"
            >
              Email Address
            </label>
            <input
              id="register-email"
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
            <div className="flex justify-between items-center mb-1.5">
              <label
                htmlFor="register-password"
                className="block text-xs font-semibold uppercase tracking-wider text-stone-700"
              >
                Password
              </label>
              <span className="text-[11px] text-stone-600">8 to 72 characters</span>
            </div>
            <input
              id="register-password"
              name="password"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              maxLength={72}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-4 py-3 rounded-xl bg-stone-50 border border-stone-200 text-stone-900 placeholder-stone-600 text-sm focus:outline-none focus:bg-white focus:border-stone-900 focus:ring-2 focus:ring-stone-900/10 transition-all"
            />
          </div>

          <div className="rounded-xl bg-stone-50 p-3 text-xs text-stone-600 border border-stone-200/60">
            🔒 <strong className="text-stone-800">Privacy Notice:</strong> Your body measurements and photos remain strictly private to you.
          </div>

          <button
            type="submit"
            disabled={loading}
            id="register-submit-btn"
            className="w-full py-3.5 px-4 rounded-xl text-white font-semibold text-sm bg-stone-900 hover:bg-stone-800 active:scale-[0.99] disabled:opacity-50 disabled:pointer-events-none shadow-sm hover:shadow transition-all flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <svg className="animate-spin h-4 w-4 text-white" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
                </svg>
                Creating Account...
              </>
            ) : (
              "Complete Registration"
            )}
          </button>
        </form>

        {/* Footer Link */}
        <div className="pt-4 border-t border-stone-100 text-center text-sm text-stone-600">
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-bold text-stone-900 hover:text-amber-600 transition-colors"
            id="link-to-login"
          >
            Sign in
          </Link>
        </div>
      </div>
    </div>
  );
}
