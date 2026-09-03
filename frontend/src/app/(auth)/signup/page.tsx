"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import AuthForm from "@/components/auth/AuthForm";
import { useAuth } from "@/lib/auth";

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
      router.push("/career-home");
    } catch (err: any) {
      setError(err.message || "Registration failed");
    }
  };

  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">
        Create your account
      </h2>

      <AuthForm mode="signup" onSubmit={handleSubmit} error={error} />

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
