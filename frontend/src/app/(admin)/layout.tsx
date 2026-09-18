"use client";
import { useRouter } from "next/navigation";
import { clearAdminToken, getAdminToken } from "@/lib/admin";
import { useEffect, useState } from "react";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const publicPaths = ["/admin/login"];
    if (!getAdminToken() && !publicPaths.includes(window.location.pathname)) {
      router.replace("/admin/login");
      return;
    }
    setReady(true);
  }, [router]);
  if (!ready) return null;
  return (
    <div className="min-h-screen">
      <header className="px-6 py-3 flex items-center justify-between border-b border-amber-400/30 bg-amber-400/10">
        <span className="text-sm font-semibold text-amber-200">ADMIN · staff session · masked by default</span>
        <button
          className="text-xs text-white/60 hover:text-white"
          onClick={() => {
            clearAdminToken();
            router.replace("/admin/login");
          }}
        >
          Sign out
        </button>
      </header>
      <nav className="px-6 py-2 flex gap-4 text-sm text-white/60">
        <a href="/admin/users">Users</a>
        <a href="/admin/audit">Audit</a>
      </nav>
      <main className="p-6">{children}</main>
    </div>
  );
}
