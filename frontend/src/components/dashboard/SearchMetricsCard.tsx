"use client";

import { parseUtcTimestamp } from "@/lib/utils";

import { useEffect, useState } from "react";
import { getSearchMetrics, getSearchSettings, SearchMetrics, SearchSettings } from "@/lib/api";
import { Search, Clock, CheckCircle, Zap } from "lucide-react";

export default function SearchMetricsCard() {
  const [metrics, setMetrics] = useState<SearchMetrics | null>(null);
  const [settings, setSettings] = useState<SearchSettings | null>(null);

  useEffect(() => {
    async function load() {
      const [m, s] = await Promise.allSettled([getSearchMetrics(), getSearchSettings()]);
      if (m.status === "fulfilled") setMetrics(m.value);
      if (s.status === "fulfilled") setSettings(s.value);
    }
    load();
  }, []);

  const formatPastTime = (iso: string | null) => {
    if (!iso) return "Never";
    const d = parseUtcTimestamp(iso);
    const now = new Date();
    const diffMs = now.getTime() - d.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    if (diffMins < 1) return "Just now";
    if (diffMins < 60) return `${diffMins}m ago`;
    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours}h ago`;
    return `${Math.floor(diffHours / 24)}d ago`;
  };

  const formatFutureTime = (iso: string | null) => {
    if (!iso) return "Never";
    const d = parseUtcTimestamp(iso);
    const now = new Date();
    const diffMs = d.getTime() - now.getTime();
    if (diffMs <= 0) return formatPastTime(iso);
    const diffMins = Math.floor(diffMs / 60000);
    if (diffMins < 1) return "Now";
    if (diffMins < 60) return `in ${diffMins}m`;
    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `in ${diffHours}h`;
    return `in ${Math.floor(diffHours / 24)}d`;
  };

  return (
    <div className="glass p-5">
      <h3 className="text-sm font-semibold text-white/80 mb-3 flex items-center gap-2">
        <Search size={14} className="text-accent-blue" />
        Search Status
      </h3>
      <div className="space-y-3">
        <div className="flex justify-between">
          <span className="text-xs text-white/50">Last Run</span>
          <span className="text-sm text-white/70">{formatPastTime(settings?.last_run_at ?? null)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-xs text-white/50">Next Run</span>
          <span className="text-sm text-white/70">{formatFutureTime(settings?.next_run_at ?? null)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-xs text-white/50">Frequency</span>
          <span className="text-sm text-white/70 capitalize">{settings?.frequency ?? "—"}</span>
        </div>
        <div className="border-t border-white/5 pt-3">
          <div className="flex justify-between">
            <span className="text-xs text-white/50">Total Searches</span>
            <span className="text-sm font-bold text-white">{metrics?.total_runs ?? 0}</span>
          </div>
          <div className="flex justify-between mt-1">
            <span className="text-xs text-white/50">Success Rate</span>
            <span className="text-sm font-bold text-accent-green">{metrics?.success_rate?.toFixed(0) ?? "—"}%</span>
          </div>
          <div className="flex justify-between mt-1">
            <span className="text-xs text-white/50">Jobs Matched</span>
            <span className="text-sm font-bold text-white">{metrics?.total_jobs_matched ?? 0}</span>
          </div>
          {metrics?.source_health?.overall && (
            <div className="flex justify-between mt-1">
              <span className="text-xs text-white/50">Source Health</span>
              <span className={`text-sm font-bold ${
                metrics.source_health.overall.rate_pct >= 80
                  ? "text-accent-green"
                  : metrics.source_health.overall.rate_pct >= 50
                    ? "text-accent-amber"
                    : "text-accent-red"
              }`}>
                {metrics.source_health.overall.rate_pct}%
              </span>
            </div>
          )}
          {metrics?.avg_duration_ms != null && (
            <div className="flex justify-between mt-1">
              <span className="text-xs text-white/50">Avg Duration</span>
              <span className="text-sm text-white/70">{(metrics.avg_duration_ms / 1000).toFixed(1)}s</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
