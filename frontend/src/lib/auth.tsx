"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { User, getMe, login as apiLogin, register as apiRegister, setToken, getToken, removeToken } from "./api";

interface AuthContextType {
  user: User | null;
  candidateId: number | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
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

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [candidateId, setCandidateIdState] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (token) {
      setCandidateIdState(getCandidateId());
      getMe()
        .then(setUser)
        .catch(() => removeToken())
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await apiLogin({ email, password });
    setToken(res.access_token);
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
      setUser(res.user);
      if (res.candidate_id) {
        setCandidateId(res.candidate_id);
        setCandidateIdState(res.candidate_id);
      }
    },
    []
  );

  const logout = useCallback(() => {
    removeToken();
    setCandidateId(null);
    setCandidateIdState(null);
    setUser(null);
    window.location.href = "/login";
  }, []);

  return (
    <AuthContext.Provider value={{ user, candidateId, loading, login, register, logout }}>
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
