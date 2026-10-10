"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";

function CallbackInner() {
  const router = useRouter();
  const params = useSearchParams();
  const [error, setError] = useState("");

  useEffect(() => {
    const err = params.get("error");
    if (err) {
      setError(err);
      return;
    }
    const t = setTimeout(() => router.push("/career-home"), 1500);
    return () => clearTimeout(t);
  }, [params, router]);

  if (error) {
    return (
      <>
        <h2 className="text-xl font-semibold text-ink mb-6">
          Sign-in failed
        </h2>
        <p className="text-red-400 text-sm mb-6">{error}</p>
        <Link
          href="/login"
          className="block text-center w-full py-3 bg-ink/10 text-ink rounded-lg font-medium"
        >
          Back to sign in
        </Link>
      </>
    );
  }

  return (
    <>
      <h2 className="text-xl font-semibold text-ink mb-6">
        Signing you in...
      </h2>
      <p className="text-muted text-sm">Finishing up, one moment.</p>
    </>
  );
}

export default function CallbackPage() {
  return (
    <Suspense>
      <CallbackInner />
    </Suspense>
  );
}
