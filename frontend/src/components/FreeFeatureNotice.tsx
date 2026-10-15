"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { X } from "lucide-react";

const DISMISS_KEY = "careeros_hide_notice";

export default function FreeFeatureNotice() {
  const pathname = usePathname();
  const [dismissed, setDismissed] = useState(false);
  useEffect(() => {
    try {
      setDismissed(localStorage.getItem(DISMISS_KEY) === "1");
    } catch {
      setDismissed(false);
    }
  }, []);
  if (pathname === "/" || dismissed) return null;
  const dismiss = () => {
    try {
      localStorage.setItem(DISMISS_KEY, "1");
    } catch {
      /* storage unavailable — hide for this session only */
    }
    setDismissed(true);
  };
  const hasMenu = ['/career-home', '/jobs', '/saved-jobs', '/applications', '/profile', '/search-settings', '/telegram', '/resume', '/resumes', '/outreach', '/analytics', '/settings'].some((route) => pathname === route || pathname.startsWith(`${route}/`));
  return <div className={`relative bg-amber-950 text-amber-100 pr-10 py-3 text-center text-sm ${hasMenu ? 'pl-16 lg:pl-4 lg:ml-64' : 'pl-4'}`}>Free personal features: save jobs, edit your profile, upload resumes, analyze skills and prepare for interviews. Sign in with Google. Analysis runs locally without paid AI. Job searches run on demand using Remotive. The public demo@example.com account remains read-only. Free hosting and storage limits apply.<button onClick={dismiss} aria-label="Dismiss notice" className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded-lg text-amber-100/60 hover:text-amber-100 hover:bg-white/10 transition-colors"><X size={14} /></button></div>;
}
