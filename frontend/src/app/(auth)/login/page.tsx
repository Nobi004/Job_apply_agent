"use client";

import { useState } from "react";
import Link from "next/link";
import GoogleButton from "@/components/auth/GoogleButton";
import { useAuth } from "@/lib/auth";

// Google is the main sign-in option. Email/password login is hidden until the
// email verification (OTP) delivery is fixed. The judge demo button appears
// only when NEXT_PUBLIC_DEMO_LOGIN=true; the backend also needs DEMO_LOGIN_ENABLED=true.
const DEMO_LOGIN_ENABLED = process.env.NEXT_PUBLIC_DEMO_LOGIN === "true";

export default function LoginPage() {
  const { loginAsDemo } = useAuth();
  const [demoBusy, setDemoBusy] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);

  async function handleDemoLogin() {
    setDemoBusy(true);
    setDemoError(null);
    try {
      await loginAsDemo();
      window.location.href = "/career-home";
    } catch {
      setDemoError("The demo account is unavailable right now. Please try again later.");
      setDemoBusy(false);
    }
  }

  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">Welcome back</h2>

      <GoogleButton label="Continue with Google" />

      {DEMO_LOGIN_ENABLED && (
        <div className="mt-4">
          <button
            type="button"
            onClick={handleDemoLogin}
            disabled={demoBusy}
            className="w-full py-3 rounded-lg font-medium text-white border border-white/20 hover:bg-white/10 transition-colors disabled:opacity-50"
          >
            {demoBusy ? "Opening demo…" : "Try the judge demo account"}
          </button>
          <p className="text-center text-white/40 text-xs mt-2">
            Sample data only. No password needed.
          </p>
          {demoError && (
            <p role="alert" className="text-center text-red-300 text-sm mt-2">
              {demoError}
            </p>
          )}
        </div>
      )}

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
