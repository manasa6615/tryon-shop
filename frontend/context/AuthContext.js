"use client";

import React, { createContext, useContext, useState, useEffect } from "react";
import { getToken, getUser, setToken, setUser, clearAuth, api } from "@/lib/api";

const AuthContext = createContext({
  user: null,
  token: null,
  loading: true,
  login: () => {},
  register: () => {},
  logout: () => {},
  refreshUser: () => {},
});

export function AuthProvider({ children }) {
  const [user, setCurrentUser] = useState(null);
  const [token, setCurrentToken] = useState(null);
  const [loading, setLoading] = useState(true);

  // Load existing credentials on mount
  useEffect(() => {
    const savedToken = getToken();
    const savedUser = getUser();

    if (savedToken) {
      setCurrentToken(savedToken);
      if (savedUser) {
        setCurrentUser(savedUser);
      }
      // Re-verify and fetch latest profile from backend /auth/me
      api.get("/auth/me")
        .then((latestUser) => {
          setCurrentUser(latestUser);
          setUser(latestUser);
        })
        .catch(() => {
          // Token expired or invalid
          clearAuth();
          setCurrentUser(null);
          setCurrentToken(null);
        })
        .finally(() => {
          setLoading(false);
        });
    } else {
      setLoading(false);
    }
  }, []);

  const handleLogin = (authToken, authUser) => {
    setToken(authToken);
    setUser(authUser);
    setCurrentToken(authToken);
    setCurrentUser(authUser);
  };

  const handleLogout = () => {
    clearAuth();
    setCurrentToken(null);
    setCurrentUser(null);
    if (typeof window !== "undefined") {
      window.location.href = "/";
    }
  };

  const refreshUser = async () => {
    try {
      const latest = await api.get("/auth/me");
      setCurrentUser(latest);
      setUser(latest);
      return latest;
    } catch {
      return null;
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        login: handleLogin,
        logout: handleLogout,
        refreshUser,
        isAuthenticated: !!token && !!user,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
