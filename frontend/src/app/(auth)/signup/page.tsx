"use client";

import Link from "next/link";
import GoogleButton from "@/components/auth/GoogleButton";

// Google is the only sign-up option. Email/password registration is hidden until
// email verification (OTP) delivery is fixed.
export default function SignupPage() {
  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">
        Create your account
      </h2>

      <GoogleButton label="Continue with Google" />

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
