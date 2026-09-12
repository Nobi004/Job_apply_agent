"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { verifyEmail, resendCode } from "@/lib/api";

export default function VerifyPage() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setBusy(true);
    try {
      await verifyEmail(code.trim());
      router.push("/career-home");
    } catch (err: any) {
      setError(err.message || "Verification failed");
    } finally {
      setBusy(false);
    }
  };

  const handleResend = async () => {
    setError("");
    setInfo("");
    try {
      await resendCode();
      setInfo("A new code was sent. Check your inbox.");
    } catch (err: any) {
      setError(err.message || "Could not resend code");
    }
  };

  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">
        Verify your email
      </h2>

      <p className="text-white/50 text-sm mb-6">
        Enter the 6-digit code we sent to your inbox. It expires in 10 minutes.
      </p>

      <form onSubmit={handleVerify} className="space-y-4">
        <input
          type="text"
          inputMode="numeric"
          maxLength={6}
          placeholder="123456"
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
          className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white text-center text-2xl tracking-[0.5em] placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors"
        />

        {error && <p className="text-red-400 text-sm">{error}</p>}
        {info && <p className="text-accent-green text-sm">{info}</p>}

        <button
          type="submit"
          disabled={busy || code.length !== 6}
          className="w-full py-3 bg-gradient-to-r from-accent-blue to-accent-purple text-white rounded-lg font-medium disabled:opacity-50 transition-all"
        >
          {busy ? "Verifying..." : "Verify email"}
        </button>
      </form>

      <p className="text-center text-white/40 text-sm mt-6">
        Didn&apos;t get a code?{" "}
        <button
          onClick={handleResend}
          className="text-accent-blue hover:text-accent-blue/80 transition-colors"
        >
          Resend
        </button>
      </p>
    </>
  );
}
