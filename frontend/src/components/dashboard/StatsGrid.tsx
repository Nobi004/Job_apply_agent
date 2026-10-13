"use client";

import { Briefcase, MessageSquare, Trophy, TrendingUp } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string | number;
  icon: React.ReactNode;
  color: string;
  subtitle?: string;
}

function StatCard({ label, value, icon, color, subtitle }: StatCardProps) {
  return (
    <div className="glass p-5 group hover:bg-white/12 transition-all duration-200">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-white/50 text-xs font-medium uppercase tracking-wider">
            {label}
          </p>
          <p className={`text-3xl font-bold mt-2 ${color}`}>{value}</p>
          {subtitle && (
            <p className="text-white/40 text-xs mt-1">{subtitle}</p>
          )}
        </div>
        <div
          className={`p-3 rounded-xl ${color.replace("text-", "bg-").replace("/70", "/15")}`}
        >
          {icon}
        </div>
      </div>
    </div>
  );
}

interface StatsGridProps {
  totalApplications: number;
  interviews: number;
  offers: number;
  responseRate: number;
}

export default function StatsGrid({
  totalApplications,
  interviews,
  offers,
  responseRate,
}: StatsGridProps) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <StatCard
        label="Applications"
        value={totalApplications}
        icon={<Briefcase size={20} className="text-accent-blue" />}
        color="text-white"
      />
      <StatCard
        label="Interviews"
        value={interviews}
        icon={<MessageSquare size={20} className="text-accent-green" />}
        color="text-accent-green"
      />
      <StatCard
        label="Offers"
        value={offers}
        icon={<Trophy size={20} className="text-accent-amber" />}
        color="text-accent-amber"
      />
      <StatCard
        label="Response Rate"
        value={`${Math.round(responseRate)}%`}
        icon={<TrendingUp size={20} className="text-accent-purple" />}
        color="text-accent-purple"
      />
    </div>
  );
}
