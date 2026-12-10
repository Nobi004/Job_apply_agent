"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import AuthForm from "@/components/auth/AuthForm";
import { useAuth } from "@/lib/auth";
import { googleLoginUrl } from "@/lib/api";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [error, setError] = useState("");

  const handleSubmit = async (data: {
    email: string;
    password: string;
  }) => {
    setError("");
    try {
      await login(data.email, data.password);
      // OAuth round-trip (ChatGPT connector): return to the saved same-site
      // path — e.g. /api/integrations/authorize?... — via a full page load
      // so the backend's 302 to the connector callback actually navigates.
      const next = new URLSearchParams(window.location.search).get("next");
      if (next && next.startsWith("/") && !next.startsWith("//")) {
        window.location.href = next;
        return;
      }
      router.push("/career-home");
    } catch (err: any) {
      if (err.resend) {
        router.push("/verify");
        return;
      }
      setError(err.message || "Login failed");
    }
  };

  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">Welcome back</h2>

      <AuthForm mode="login" onSubmit={handleSubmit} error={error} />

      <p className="text-center text-sm mt-4">
        <Link
          href="/forgot"
          className="text-white/40 hover:text-white/60 transition-colors"
        >
          Forgot password?
        </Link>
      </p>

      <div className="flex items-center gap-3 my-6">
        <div className="flex-1 h-px bg-white/10" />
        <span className="text-white/30 text-xs">or</span>
        <div className="flex-1 h-px bg-white/10" />
      </div>

      <a
        href={googleLoginUrl()}
        className="block text-center w-full py-3 bg-white/10 text-white rounded-lg font-medium hover:bg-white/15 transition-colors"
      >
        Continue with Google
      </a>

      <p className="text-center text-white/40 text-sm mt-6">
        Don&apos;t have an account?{" "}
        <Link
          href="/signup"
          className="text-accent-blue hover:text-accent-blue/80 transition-colors"
        >
          Sign up
        </Link>
      </p>
    </>
  );
}
