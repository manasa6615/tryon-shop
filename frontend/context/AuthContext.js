"use client";

import React, { createContext, useContext, useState, useEffect } from "react";
import { useRouter } from "next/navigation";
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
  const router = useRouter();
  const [user, setCurrentUser] = useState(null);
  const [token, setCurrentToken] = useState(null);
  const [loading, setLoading] = useState(true);

  // Load existing credentials on mount
  useEffect(() => {
    let active = true;
    const savedToken = getToken();
    const savedUser = getUser();

    Promise.resolve().then(() => {
      if (!active) return;

      if (!savedToken) {
        setLoading(false);
        return;
      }

      setCurrentToken(savedToken);
      if (savedUser) {
        setCurrentUser(savedUser);
      }

      // Re-verify and fetch latest profile from backend /auth/me
      api.get("/auth/me")
        .then((latestUser) => {
          if (!active) return;
          setCurrentUser(latestUser);
          setUser(latestUser);
        })
        .catch(() => {
          if (!active) return;
          // Token expired or invalid
          clearAuth();
          setCurrentUser(null);
          setCurrentToken(null);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    });

    return () => {
      active = false;
    };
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
    router.push("/");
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
