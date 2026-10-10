"use client";

import React from "react";
import Brand from "@/components/Brand";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Home,
  Briefcase,
  FileText,
  File,
  Users,
  BarChart3,
  Settings,
  LogOut,
  User,
  Search,
  Bookmark,
  MessageSquare,
} from "lucide-react";

interface NavItem {
  label: string;
  href: string;
  icon: React.ReactNode;
}

const navItems: NavItem[] = [
  { label: "Career Home", href: "/career-home", icon: <Home size={20} /> },
  { label: "Jobs", href: "/jobs", icon: <Briefcase size={20} /> },
  { label: "Saved Jobs", href: "/saved-jobs", icon: <Bookmark size={20} /> },
  { label: "Applications", href: "/applications", icon: <FileText size={20} /> },
  { label: "Profile", href: "/profile", icon: <User size={20} /> },
  { label: "Search", href: "/search-settings", icon: <Search size={20} /> },
  { label: "Telegram", href: "/telegram", icon: <MessageSquare size={20} /> },
  { label: "Resume", href: "/resume", icon: <File size={20} /> },
  { label: "Resume Library", href: "/resumes", icon: <FileText size={20} /> },
  { label: "Outreach", href: "/outreach", icon: <Users size={20} /> },
  { label: "Analytics", href: "/analytics", icon: <BarChart3 size={20} /> },
  { label: "Settings", href: "/settings", icon: <Settings size={20} /> },
];

interface GlassSidebarProps {
  onLogout?: () => void;
}

export default function GlassSidebar({ onLogout }: GlassSidebarProps) {
  const pathname = usePathname();

  return (
    <aside className="glass-sm w-64 h-screen flex flex-col">
      {/* Logo */}
      <div className="p-6 border-b border-white/8">
        <Link href="/" aria-label="CareerOS home"><Brand compact /></Link>
        <p className="text-xs text-white/40 mt-0.5">Your career workspace</p>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const isActive =
            pathname === item.href ||
            (item.href !== "/career-home" && pathname.startsWith(item.href));
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`
                flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium
                transition-all duration-200
                ${
                  isActive
                    ? "bg-white/12 text-white"
                    : "text-white/50 hover:text-white hover:bg-white/6"
                }
              `}
            >
              <span className={isActive ? "text-accent-blue" : ""}>{item.icon}</span>
              {item.label}
            </Link>
          );
        })}
      </nav>

      {/* Logout */}
      <div className="p-3 border-t border-white/8">
        <button
          onClick={onLogout}
          className="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-white/50 hover:text-accent-red hover:bg-white/6 transition-all duration-200 w-full"
        >
          <LogOut size={20} />
          Log out
        </button>
      </div>
    </aside>
  );
}
