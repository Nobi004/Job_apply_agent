"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import GlassSidebar from "@/components/ui/GlassSidebar";
import { Bell } from "lucide-react";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [user, loading, router]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-accent-blue border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="min-h-screen">
      <GlassSidebar onLogout={logout} />

      {/* Main content area */}
      <div className="ml-64">
        {/* Top bar */}
        <header className="glass-sm sticky top-0 z-30 px-8 py-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-white">
              Welcome, {user.full_name || user.username}
            </h2>
            <p className="text-xs text-white/40">{user.email}</p>
          </div>

          <div className="flex items-center gap-4">
            <button className="glass-sm p-2 rounded-xl hover:bg-white/12 transition-colors relative">
              <Bell size={18} className="text-white/60" />
              <span className="absolute top-1 right-1 w-2 h-2 bg-accent-red rounded-full" />
            </button>

            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-accent-blue to-accent-purple flex items-center justify-center text-sm font-bold">
              {(user.full_name || user.username).charAt(0).toUpperCase()}
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="p-8">{children}</main>
      </div>
    </div>
  );
}
