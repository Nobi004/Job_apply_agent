"use client";

import { usePathname } from "next/navigation";

export default function FreeFeatureNotice() {
  const pathname = usePathname();
  if (pathname === "/") return null;
  return <div className="bg-amber-950 text-amber-100 px-4 py-3 text-center text-sm">Free personal features: save jobs, edit your profile, upload resumes, analyze skills and prepare for interviews. Sign in with Google. Analysis runs locally without paid AI. Job searches run on demand using Remotive. The public demo@example.com account remains read-only. Free hosting and storage limits apply.</div>;
}
