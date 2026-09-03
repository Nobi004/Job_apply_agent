"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import AuthForm from "@/components/auth/AuthForm";
import { useAuth } from "@/lib/auth";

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
      router.push("/career-home");
    } catch (err: any) {
      setError(err.message || "Login failed");
    }
  };

  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">Welcome back</h2>

      <AuthForm mode="login" onSubmit={handleSubmit} error={error} />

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
