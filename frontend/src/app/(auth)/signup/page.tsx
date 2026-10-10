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
      <h2 className="text-xl font-semibold text-ink mb-6">
        Create your account
      </h2>

      <AuthForm mode="signup" onSubmit={handleSubmit} error={error} />

      <div className="flex items-center gap-3 my-6">
        <div className="flex-1 h-px bg-ink/10" />
        <span className="text-muted text-xs">or</span>
        <div className="flex-1 h-px bg-ink/10" />
      </div>

      <a
        href={googleLoginUrl()}
        className="block text-center w-full py-3 bg-ink/10 text-ink rounded-lg font-medium hover:bg-ink/10 transition-colors"
      >
        Continue with Google
      </a>

      <p className="text-center text-muted text-sm mt-6">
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
