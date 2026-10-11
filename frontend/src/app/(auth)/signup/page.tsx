"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import AuthForm from "@/components/auth/AuthForm";
import { useAuth } from "@/lib/auth";
import { googleLoginUrl, resendCode } from "@/lib/api";

export default function SignupPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [error, setError] = useState("");

  const handleSubmit = async (data: {
    email: string;
    password: string;
    username?: string;
    fullName?: string;
  }) => {
    setError("");
    try {
      await register(
        data.email,
        data.username || data.email.split("@")[0],
        data.password,
        data.fullName
      );
      await resendCode();
      router.push("/verify");
    } catch (err: any) {
      setError(err.message || "Registration failed");
    }
  };

  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">
        Create your account
      </h2>

      {process.env.NEXT_PUBLIC_FREE_DEMO === 'true' ? <p className="text-sm text-white/60 mb-6">Create your free workspace with Google. Email registration is unavailable on this deployment.</p> : <AuthForm mode="signup" onSubmit={handleSubmit} error={error} />}

      {process.env.NEXT_PUBLIC_FREE_DEMO !== 'true' && <div className="flex items-center gap-3 my-6">
        <div className="flex-1 h-px bg-white/10" />
        <span className="text-white/30 text-xs">or</span>
        <div className="flex-1 h-px bg-white/10" />
      </div>}

      <a
        href={googleLoginUrl()}
        className="block text-center w-full py-3 bg-white/10 text-white rounded-lg font-medium hover:bg-white/15 transition-colors"
      >
        Continue with Google
      </a>

      <p className="text-center text-white/40 text-sm mt-6">
        Already have an account?{" "}
        <Link
          href="/login"
          className="text-accent-blue hover:text-accent-blue/80 transition-colors"
        >
          Sign in
        </Link>
      </p>
    </>
  );
}
