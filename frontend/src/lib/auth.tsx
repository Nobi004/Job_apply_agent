"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { usePathname } from "next/navigation";
import { User, getMe, demoLogin as apiDemoLogin, login as apiLogin, register as apiRegister, removeToken, setToken } from "./api";

interface AuthContextType {
  user: User | null;
  candidateId: number | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  loginAsDemo: () => Promise<void>;
  register: (email: string, username: string, password: string, fullName?: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function getCandidateId(): number | null {
  if (typeof window === "undefined") return null;
  const val = localStorage.getItem("careeros_candidate_id");
  return val ? parseInt(val, 10) : null;
}

function setCandidateId(id: number | null): void {
  if (id === null) {
    localStorage.removeItem("careeros_candidate_id");
  } else {
    localStorage.setItem("careeros_candidate_id", String(id));
  }
}

function setRefreshToken(token: string | null | undefined): void {
  if (!token) return;
  localStorage.setItem("careeros_refresh_token", token);
}

function removeRefreshToken(): void {
  localStorage.removeItem("careeros_refresh_token");
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const staffPage = pathname === "/admin" || pathname.startsWith("/admin/");
  const [user, setUser] = useState<User | null>(null);
  const [candidateId, setCandidateIdState] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Staff authenticate independently. A missing customer session must never
    // redirect a staff login or an authenticated admin page to /login.
    if (staffPage) {
      setUser(null);
      setCandidateIdState(null);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setCandidateIdState(getCandidateId());
    getMe()
      .then((currentUser) => { if (active) setUser(currentUser); })
      .catch(() => {
        if (!active) return;
        removeToken();
        setUser(null);
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [staffPage]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await apiLogin({ email, password });
    setToken(res.access_token);
    setRefreshToken(res.refresh_token);
    setUser(res.user);
    if (res.candidate_id) {
      setCandidateId(res.candidate_id);
      setCandidateIdState(res.candidate_id);
    }
  }, []);

  const loginAsDemo = useCallback(async () => {
    const res = await apiDemoLogin();
    setToken(res.access_token);
    setRefreshToken(res.refresh_token);
    setUser(res.user);
    if (res.candidate_id) {
      setCandidateId(res.candidate_id);
      setCandidateIdState(res.candidate_id);
    }
  }, []);

  const register = useCallback(
    async (email: string, username: string, password: string, fullName?: string) => {
      const res = await apiRegister({
        email,
        username,
        password,
        full_name: fullName,
      });
      setToken(res.access_token);
      setRefreshToken(res.refresh_token);
      setUser(res.user);
      if (res.candidate_id) {
        setCandidateId(res.candidate_id);
        setCandidateIdState(res.candidate_id);
      }
    },
    []
  );

  const logout = useCallback(() => {
    fetch("/api/auth/logout", { method: "POST", credentials: "include" }).catch(() => {});
    removeToken();
    removeRefreshToken();
    setCandidateId(null);
    setCandidateIdState(null);
    setUser(null);
    window.location.href = "/login";
  }, []);

  return (
    <AuthContext.Provider value={{ user, candidateId, loading, login, loginAsDemo, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
