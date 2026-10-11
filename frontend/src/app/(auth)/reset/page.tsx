"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { resetPassword } from "@/lib/api";
import FreeAccountAccess from "@/components/auth/FreeAccountAccess";

export default function ResetPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const valid = email && code.length === 6 && password.length >= 12;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await resetPassword({ email: email.trim(), code: code.trim(), new_password: password });
      router.push("/login");
    } catch (err: any) {
      setError(err.message || "Reset failed");
    } finally {
      setBusy(false);
    }
  };

  if (process.env.NEXT_PUBLIC_FREE_DEMO === 'true') return <FreeAccountAccess />;
  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">
        Choose a new password
      </h2>

      <form onSubmit={handleSubmit} className="space-y-4">
        <input
          type="email"
          placeholder="Email address"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors"
        />

        <input
          type="text"
          inputMode="numeric"
          maxLength={6}
          placeholder="6-digit code"
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
          className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white text-center text-xl tracking-[0.4em] placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors"
        />

        <input
          type="password"
          placeholder="New password (min 12 characters)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors"
        />

        {error && <p className="text-red-400 text-sm">{error}</p>}

        <button
          type="submit"
          disabled={busy || !valid}
          className="w-full py-3 bg-gradient-to-r from-accent-blue to-accent-purple text-white rounded-lg font-medium disabled:opacity-50 transition-all"
        >
          {busy ? "Resetting..." : "Reset password"}
        </button>
      </form>

      <p className="text-center text-white/40 text-sm mt-6">
        <Link
          href="/login"
          className="text-accent-blue hover:text-accent-blue/80 transition-colors"
        >
          Back to sign in
        </Link>
      </p>
    </>
  );
}
