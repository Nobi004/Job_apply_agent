"use client";
import { usePathname, useRouter } from "next/navigation";
import { getAdminToken, staffLogout, staffStepUp } from "@/lib/admin";
import { useEffect, useState } from "react";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(false);
  const [stepUpOpen, setStepUpOpen] = useState(false);
  const [stepPassword, setStepPassword] = useState("");
  const [stepTotp, setStepTotp] = useState("");
  const [stepRecovery, setStepRecovery] = useState("");
  const [stepError, setStepError] = useState("");
  useEffect(() => {
    const publicPaths = ["/admin/login"];
    if (!getAdminToken() && !publicPaths.includes(pathname)) {
      setReady(false);
      router.replace("/admin/login");
      return;
    }
    setReady(true);
  }, [router, pathname]);
  if (!ready) return null;
  return (
    <div className="min-h-screen">
      <header className="px-6 py-3 flex items-center justify-between border-b border-amber-400/30 bg-amber-400/10">
        <span className="text-sm font-semibold text-amber-200">ADMIN · staff session · masked by default</span>
        <div className="flex items-center gap-3">
          <button className="text-xs text-white/60 hover:text-white" onClick={() => setStepUpOpen((v) => !v)}>
            Step up
          </button>
          <button
            className="text-xs text-white/60 hover:text-white"
            onClick={async () => {
              await staffLogout();
              router.replace("/admin/login");
            }}
          >
            Sign out
          </button>
        </div>
      </header>
      {stepUpOpen && (
        <form
          className="px-6 py-3 flex items-center gap-2 bg-white/5"
          onSubmit={async (e) => {
            e.preventDefault();
            setStepError("");
            try {
              await staffStepUp(stepPassword, stepTotp, stepRecovery);
              setStepPassword("");
              setStepTotp("");
              setStepRecovery("");
              setStepUpOpen(false);
            } catch (e) {
              setStepError(e instanceof Error ? e.message : "Step-up failed");
            }
          }}
        >
          <input
            type="password"
            className="px-3 py-1 rounded bg-white/10 text-white text-sm"
            placeholder="Confirm password for sensitive actions"
            value={stepPassword}
            onChange={(e) => setStepPassword(e.target.value)}
          />
          <input
            className="px-3 py-1 rounded bg-white/10 text-white text-sm w-28"
            placeholder="MFA code (if enrolled)"
            value={stepTotp}
            onChange={(e) => setStepTotp(e.target.value)}
            inputMode="numeric"
          />
          <input
            className="px-3 py-1 rounded bg-white/10 text-white text-sm w-32"
            placeholder="Recovery code (alt.)"
            value={stepRecovery}
            onChange={(e) => setStepRecovery(e.target.value)}
          />
          <button className="text-xs px-3 py-1 rounded bg-amber-400/80 font-semibold" type="submit">
            Verify
          </button>
          {stepError && <span className="text-xs text-red-400">{stepError}</span>}
        </form>
      )}
      <nav className="px-6 py-2 flex gap-4 text-sm text-white/60">
        <a href="/admin/users">Users</a>
        <a href="/admin/cases">Cases</a>
        <a href="/admin/dashboards">Dashboards</a>
        <a href="/admin/audit">Audit</a>
      </nav>
      <main className="p-6">{children}</main>
    </div>
  );
}
