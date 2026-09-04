"use client";

import { useEffect, useState } from "react";
import StatsGrid from "@/components/dashboard/StatsGrid";
import PipelineFunnel from "@/components/dashboard/PipelineFunnel";
import {
  getDashboardStats,
  getDashboardPipeline,
  getCareerAnalytics,
  DashboardStats,
  PipelineStage,
  CareerAnalytics,
} from "@/lib/api";

export default function CareerHomePage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [pipeline, setPipeline] = useState<PipelineStage[]>([]);
  const [analytics, setAnalytics] = useState<CareerAnalytics | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [statsRes, pipelineRes, analyticsRes] = await Promise.allSettled([
          getDashboardStats(),
          getDashboardPipeline(),
          getCareerAnalytics(),
        ]);

        if (statsRes.status === "fulfilled") setStats(statsRes.value);
        if (pipelineRes.status === "fulfilled") setPipeline(pipelineRes.value.funnel);
        if (analyticsRes.status === "fulfilled") setAnalytics(analyticsRes.value);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        {/* Shimmer stats */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass p-5 h-28 shimmer rounded-glass" />
          ))}
        </div>
        {/* Shimmer funnel */}
        <div className="glass p-6 h-64 shimmer rounded-glass" />
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white mb-1">Career Home</h1>
        <p className="text-white/40 text-sm">
          Your career intelligence at a glance
        </p>
      </div>

      <StatsGrid
        totalApplications={stats?.total_applications ?? 0}
        interviews={analytics?.interviews ?? stats?.applications_by_status?.interview ?? 0}
        offers={analytics?.offers ?? stats?.applications_by_status?.offer ?? 0}
        responseRate={analytics?.response_rate ?? 0}
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <PipelineFunnel stages={pipeline} />
        </div>
        <div className="space-y-4">
          {/* Quick Stats Card */}
          <div className="glass p-5">
            <h3 className="text-sm font-semibold text-white/80 mb-3">
              Quick Stats
            </h3>
            <div className="space-y-3">
              <div className="flex justify-between">
                <span className="text-xs text-white/50">Avg Match Score</span>
                <span className="text-sm font-bold text-white">
                  {stats?.average_match_score?.toFixed(1) ?? "—"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-xs text-white/50">Conversion Rate</span>
                <span className="text-sm font-bold text-accent-green">
                  {stats?.conversion_rate_pct?.toFixed(1) ?? "—"}%
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-xs text-white/50">Total Jobs Found</span>
                <span className="text-sm font-bold text-white">
                  {stats?.total_jobs ?? 0}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-xs text-white/50">Pending Follow-ups</span>
                <span className="text-sm font-bold text-accent-amber">
                  {stats?.pending_followups ?? 0}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
