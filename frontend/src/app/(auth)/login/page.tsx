"use client";

import Link from "next/link";
import { googleLoginUrl } from "@/lib/api";

// Google is the only sign-in option. Email/password login is hidden until the
// email verification (OTP) delivery is fixed.
export default function LoginPage() {
  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">Welcome back</h2>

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
