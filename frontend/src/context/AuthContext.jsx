import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadMe = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setStats(null);
      setLoading(false);
      return;
    }
    try {
      const data = await api.get("/api/auth/me");
      setUser(data.user);
      setStats(data.stats);
    } catch {
      setStoredToken(null);
      setUser(null);
      setStats(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMe();
  }, [loadMe]);

  const login = async (identifier, password) => {
    const data = await api.post("/api/auth/login", { identifier, password });
    setStoredToken(data.access_token);
    setUser(data.user);
    await loadMe();
    return data.user;
  };

  const register = async ({ username, email, password, display_name }) => {
    const data = await api.post("/api/auth/register", {
      username,
      email,
      password,
      display_name,
    });
    setStoredToken(data.access_token);
    setUser(data.user);
    await loadMe();
    return data.user;
  };

  const logout = async () => {
    try {
      if (getStoredToken()) {
        await api.post("/api/auth/logout", {});
      }
    } catch {
      // Ignore expired/invalid token on logout
    } finally {
      setStoredToken(null);
      setUser(null);
      setStats(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        stats,
        loading,
        isAuthenticated: Boolean(user),
        login,
        register,
        logout,
        refreshUser: loadMe,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
