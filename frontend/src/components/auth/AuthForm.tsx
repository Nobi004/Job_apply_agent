"use client";

import React, { useState } from "react";
import GlassInput from "@/components/ui/GlassInput";
import GlassButton from "@/components/ui/GlassButton";
import { Mail, Lock, User } from "lucide-react";

interface AuthFormProps {
  mode: "login" | "signup";
  onSubmit: (data: {
    email: string;
    password: string;
    username?: string;
    fullName?: string;
  }) => Promise<void>;
  error?: string;
}

export default function AuthForm({ mode, onSubmit, error }: AuthFormProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await onSubmit({ email, password, username, fullName });
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {mode === "signup" && (
        <>
          <GlassInput
            label="Full Name"
            type="text"
            placeholder="John Doe"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            icon={<User size={16} />}
          />
          <GlassInput
            label="Username"
            type="text"
            placeholder="johndoe"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            icon={<User size={16} />}
            required
          />
        </>
      )}

      <GlassInput
        label="Email"
        type="email"
        placeholder="you@example.com"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        icon={<Mail size={16} />}
        required
      />

      <GlassInput
        label="Password"
        type="password"
        placeholder="••••••••"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        icon={<Lock size={16} />}
        required
        minLength={12}
      />

      {error && (
        <p className="text-sm text-accent-red bg-accent-red/10 px-3 py-2 rounded-lg">
          {error}
        </p>
      )}

      <GlassButton
        type="submit"
        variant="primary"
        size="lg"
        loading={loading}
        className="w-full"
      >
        {mode === "login" ? "Sign in" : "Create account"}
      </GlassButton>
    </form>
  );
}
