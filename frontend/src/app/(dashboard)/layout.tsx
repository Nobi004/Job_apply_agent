"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import GlassSidebar from "@/components/ui/GlassSidebar";
import ErrorBoundary from "@/components/ui/ErrorBoundary";
import { Bell, Menu, X } from "lucide-react";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  useEffect(() => { setSidebarOpen(false); }, [pathname]);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [user, loading, router]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="glass p-8 text-center">
          <div className="w-8 h-8 border-2 border-accent-blue border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="mt-4 text-white/50 text-sm">Loading...</p>
        </div>
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="min-h-screen">
      {/* Mobile menu toggle */}
      <button
        onClick={() => setSidebarOpen(!sidebarOpen)}
        aria-label={sidebarOpen ? 'Close navigation' : 'Open navigation'}
        className="fixed top-4 left-4 z-50 glass-sm p-2 rounded-xl lg:hidden"
      >
        {sidebarOpen ? (
          <X size={20} className="text-white/70" />
        ) : (
          <Menu size={20} className="text-white/70" />
        )}
      </button>

      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <div
        className={`
          fixed left-0 top-0 z-40 h-screen w-64
          transition-transform duration-300
          lg:translate-x-0
          ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}
        `}
      >
        <GlassSidebar onLogout={logout} />
      </div>

      {/* Main content area */}
      <div className="lg:ml-64">
        {/* Top bar */}
        <header className="glass-sm sticky top-0 z-20 px-4 sm:px-8 py-4 flex items-center justify-between">
          <div className="ml-10 lg:ml-0">
            <h2 className="text-lg font-semibold text-white">
              Welcome, {user.full_name || user.username}
            </h2>
            <p className="text-xs text-white/40">{user.email}</p>
          </div>

          <div className="flex items-center gap-4">
            <button onClick={() => router.push('/settings')} aria-label="Notification settings" className="glass-sm p-2 rounded-xl hover:bg-white/12 transition-colors relative">
              <Bell size={18} className="text-white/60" />
              <span className="absolute top-1 right-1 w-2 h-2 bg-accent-red rounded-full" />
            </button>

            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-accent-blue to-accent-purple flex items-center justify-center text-sm font-bold">
              {(user.full_name || user.username).charAt(0).toUpperCase()}
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="p-4 sm:p-8">
          <ErrorBoundary>{children}</ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
