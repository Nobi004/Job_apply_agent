"use client";

import { useEffect, useState } from "react";
import StatsGrid from "@/components/dashboard/StatsGrid";
import PipelineFunnel from "@/components/dashboard/PipelineFunnel";
import StrategyCard from "@/components/dashboard/StrategyCard";
import ActivityFeed from "@/components/dashboard/ActivityFeed";
import SearchMetricsCard from "@/components/dashboard/SearchMetricsCard";
import {
  getDashboardStats,
  getDashboardPipeline,
  getDashboardActivity,
  getCareerAnalytics,
  getCareerStrategy,
  DashboardStats,
  PipelineStage,
  CareerAnalytics,
  CareerStrategy,
  ActivityItem,
} from "@/lib/api";

export default function CareerHomePage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [pipeline, setPipeline] = useState<PipelineStage[]>([]);
  const [analytics, setAnalytics] = useState<CareerAnalytics | null>(null);
  const [strategy, setStrategy] = useState<CareerStrategy | null>(null);
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [failedSections, setFailedSections] = useState<string[]>([]);

  async function loadData() {
    setLoading(true);
    setFailedSections([]);
    try {
      const results = await Promise.allSettled([
        getDashboardStats(),
        getDashboardPipeline(),
        getCareerAnalytics(),
        getCareerStrategy(),
        getDashboardActivity(),
      ]);

      const failed: string[] = [];
      if (results[0].status === "fulfilled") setStats(results[0].value);
      else failed.push("stats");
      if (results[1].status === "fulfilled") setPipeline(results[1].value.funnel);
      else failed.push("pipeline");
      if (results[2].status === "fulfilled") setAnalytics(results[2].value);
      else failed.push("analytics");
      if (results[3].status === "fulfilled") setStrategy(results[3].value);
      else failed.push("strategy");
      if (results[4].status === "fulfilled") setActivities(results[4].value.activity);
      else failed.push("activity");
      setFailedSections(failed);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass p-5 h-28 shimmer rounded-glass" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 glass h-64 shimmer rounded-glass" />
          <div className="space-y-4">
            <div className="glass h-48 shimmer rounded-glass" />
            <div className="glass h-48 shimmer rounded-glass" />
          </div>
        </div>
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

      {failedSections.length > 0 && (
        <div className="glass p-4 flex items-center justify-between gap-4 border-accent-amber/30">
          <p className="text-sm text-accent-amber">
            Some sections ({failedSections.join(", ")}) failed to load — figures below may be incomplete.
          </p>
          <button
            onClick={loadData}
            className="text-xs px-3 py-1.5 rounded-lg bg-white/10 text-white hover:bg-white/15 transition-colors shrink-0"
          >
            Retry
          </button>
        </div>
      )}

      <StatsGrid
        totalApplications={stats?.total_applications ?? 0}
        interviews={analytics?.interviews ?? stats?.applications_by_status?.interview ?? 0}
        offers={analytics?.offers ?? stats?.applications_by_status?.offer ?? 0}
        responseRate={analytics?.response_rate ?? 0}
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left column: Pipeline */}
        <div className="lg:col-span-2">
          <PipelineFunnel stages={pipeline} />
        </div>

        {/* Right column: Strategy + Activity */}
        <div className="space-y-4">
          <SearchMetricsCard />
          {/* Quick Stats */}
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

      {/* Bottom row: Strategy + Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <StrategyCard strategy={strategy} />
        <ActivityFeed activities={activities} />
      </div>
    </div>
  );
}
