"use client";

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

  const formatTime = (iso: string | null) => {
    if (!iso) return "Never";
    const d = new Date(iso);
    const now = new Date();
    const diffMs = now.getTime() - d.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    if (diffMins < 1) return "Just now";
    if (diffMins < 60) return `${diffMins}m ago`;
    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours}h ago`;
    return `${Math.floor(diffHours / 24)}d ago`;
  };

  return (
    <div className="glass p-5">
      <h3 className="text-sm font-semibold text-muted mb-3 flex items-center gap-2">
        <Search size={14} className="text-accent-blue" />
        Search Status
      </h3>
      <div className="space-y-3">
        <div className="flex justify-between">
          <span className="text-xs text-muted">Last Run</span>
          <span className="text-sm text-muted">{formatTime(settings?.last_run_at ?? null)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-xs text-muted">Next Run</span>
          <span className="text-sm text-muted">{formatTime(settings?.next_run_at ?? null)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-xs text-muted">Frequency</span>
          <span className="text-sm text-muted capitalize">{settings?.frequency ?? "—"}</span>
        </div>
        <div className="border-t border-ink/10 pt-3">
          <div className="flex justify-between">
            <span className="text-xs text-muted">Total Searches</span>
            <span className="text-sm font-bold text-ink">{metrics?.total_runs ?? 0}</span>
          </div>
          <div className="flex justify-between mt-1">
            <span className="text-xs text-muted">Success Rate</span>
            <span className="text-sm font-bold text-accent-green">{metrics?.success_rate?.toFixed(0) ?? "—"}%</span>
          </div>
          <div className="flex justify-between mt-1">
            <span className="text-xs text-muted">Jobs Matched</span>
            <span className="text-sm font-bold text-ink">{metrics?.total_jobs_matched ?? 0}</span>
          </div>
          {metrics?.source_health?.overall && (
            <div className="flex justify-between mt-1">
              <span className="text-xs text-muted">Source Health</span>
              <span className={`text-sm font-bold ${
                metrics.source_health.overall.rate_pct >= 80
                  ? "text-accent-green"
                  : metrics.source_health.overall.rate_pct >= 50
                    ? "text-accent-amber"
                    : "text-red-400"
              }`}>
                {metrics.source_health.overall.rate_pct}%
              </span>
            </div>
          )}
          {metrics?.avg_duration_ms != null && (
            <div className="flex justify-between mt-1">
              <span className="text-xs text-muted">Avg Duration</span>
              <span className="text-sm text-muted">{(metrics.avg_duration_ms / 1000).toFixed(1)}s</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
