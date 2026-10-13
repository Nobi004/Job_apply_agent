"use client";

import { usePathname } from "next/navigation";

export default function FreeFeatureNotice() {
  const pathname = usePathname();
  if (pathname === "/") return null;
  const hasMenu = ['/career-home', '/jobs', '/saved-jobs', '/applications', '/profile', '/search-settings', '/telegram', '/resume', '/resumes', '/outreach', '/analytics', '/settings'].some((route) => pathname === route || pathname.startsWith(`${route}/`));
  return <div className={`bg-amber-950 text-amber-100 pr-4 py-3 text-center text-sm ${hasMenu ? 'pl-16 lg:pl-4 lg:ml-64' : 'pl-4'}`}>Free personal features: save jobs, edit your profile, upload resumes, analyze skills and prepare for interviews. Sign in with Google. Analysis runs locally without paid AI. Job searches run on demand using Remotive. The public demo@example.com account remains read-only. Free hosting and storage limits apply.</div>;
}
