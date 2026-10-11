"use client";

import { useState } from "react";
import Link from "next/link";
import { forgotPassword } from "@/lib/api";
import FreeAccountAccess from "@/components/auth/FreeAccountAccess";

export default function ForgotPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await forgotPassword(email.trim());
      setSent(true);
    } catch (err: any) {
      setError(err.message || "Request failed");
    } finally {
      setBusy(false);
    }
  };

  if (process.env.NEXT_PUBLIC_FREE_DEMO === 'true') return <FreeAccountAccess />;
  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">
        Reset your password
      </h2>

      {sent ? (
        <div className="space-y-4">
          <p className="text-white/60 text-sm">
            If an account exists for <span className="text-white">{email}</span>,
            a reset code is on its way. Enter it on the next screen along with
            your new password.
          </p>
          <Link
            href="/reset"
            className="block text-center w-full py-3 bg-gradient-to-r from-accent-blue to-accent-purple text-white rounded-lg font-medium"
          >
            Continue to reset
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            type="email"
            placeholder="Email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors"
          />

          {error && <p className="text-red-400 text-sm">{error}</p>}

          <button
            type="submit"
            disabled={busy || !email}
            className="w-full py-3 bg-gradient-to-r from-accent-blue to-accent-purple text-white rounded-lg font-medium disabled:opacity-50 transition-all"
          >
            {busy ? "Sending..." : "Send reset code"}
          </button>
        </form>
      )}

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
