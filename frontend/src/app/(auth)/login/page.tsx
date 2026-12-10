"use client";

import Link from "next/link";
import GoogleButton from "@/components/auth/GoogleButton";

// Google is the only sign-in option. Email/password login is hidden until the
// email verification (OTP) delivery is fixed.
export default function LoginPage() {
  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">Welcome back</h2>

      <GoogleButton label="Continue with Google" />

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
