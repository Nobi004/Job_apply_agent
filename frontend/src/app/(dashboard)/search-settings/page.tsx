"use client";

import { parseUtcTimestamp } from "@/lib/utils";

import { useEffect, useState } from "react";
import GlassButton from "@/components/ui/GlassButton";
import GlassInput from "@/components/ui/GlassInput";
import GlassBadge from "@/components/ui/GlassBadge";
import EmptyState from "@/components/ui/EmptyState";
import {
  getSearchSettings,
  updateSearchSettings,
  triggerSearch,
  getSearchRuns,
  getSearchMetrics,
  SearchSettings,
  SearchRun,
  SearchMetrics,
} from "@/lib/api";
import { Search, Clock, Play, CheckCircle, XCircle, Loader } from "lucide-react";

export default function SearchSettingsPage() {
  const freeMode = process.env.NEXT_PUBLIC_FREE_DEMO === 'true';
  const [settings, setSettings] = useState<SearchSettings | null>(null);
  const [runs, setRuns] = useState<SearchRun[]>([]);
  const [metrics, setMetrics] = useState<SearchMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [searching, setSearching] = useState(false);
  const [searchResult, setSearchResult] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    setLoading(true);
    try {
      const [s, r, m] = await Promise.allSettled([
        getSearchSettings(),
        getSearchRuns(10),
        getSearchMetrics(),
      ]);
      if (s.status === "fulfilled") setSettings(s.value);
      if (r.status === "fulfilled") setRuns(r.value);
      if (m.status === "fulfilled") setMetrics(m.value);
    } finally {
      setLoading(false);
    }
  }

  const handleSave = async () => {
    if (!settings) return;
    setSaving(true);
    setSearchResult(null);
    try {
      const updated = await updateSearchSettings(settings);
      setSettings(updated);
      setSearchResult("Settings saved");
    } catch (err: any) {
      setSearchResult(err.message || "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  const handleSearchNow = async () => {
    setSearching(true);
    setSearchResult(null);
    try {
      const res = await triggerSearch();
      setSearchResult(res.message);
      // Refresh timestamps without discarding unsaved search form edits.
      const [r, m, s] = await Promise.allSettled([getSearchRuns(10), getSearchMetrics(), getSearchSettings()]);
      if (r.status === "fulfilled") setRuns(r.value);
      if (m.status === "fulfilled") setMetrics(m.value);
      if (s.status === "fulfilled") setSettings((current) => current ? { ...current, last_run_at: s.value.last_run_at, next_run_at: s.value.next_run_at } : s.value);
    } catch (err: any) {
      setSearchResult(err.message || "Search failed");
    } finally {
      setSearching(false);
    }
  };

  const formatTime = (iso: string | null) => {
    if (!iso) return "—";
    const d = parseUtcTimestamp(iso);
    const date = `${d.getMonth() + 1}/${d.getDate()}/${d.getFullYear()}`;
    const time = d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
    return `${date}, ${time}`;
  };

  const formatDuration = (ms: number | null) => {
    if (!ms) return "—";
    return `${(ms / 1000).toFixed(1)}s`;
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="glass p-6 h-64 shimmer rounded-glass" />
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Search Settings</h1>
        <p className="text-white/40 text-sm">Configure your personalized job search</p>
        {freeMode && <p className="text-sm text-white/60 mt-2">Free search uses Remotive remote listings, delayed by 24 hours. The public feed refreshes at most every six hours; keywords are matched locally. Use Search Now to run a search. Automatic schedules are unavailable on this free host.</p>}
      </div>

      {/* Schedule Settings */}
      {settings && (
        <div className="glass p-6 space-y-5">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <Clock size={18} /> Schedule
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Frequency</label>
              <select
                aria-label="Search frequency"
                value={settings.frequency}
                disabled={freeMode}
                onChange={(e) => setSettings({ ...settings, frequency: e.target.value })}
                className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white text-sm focus:outline-none focus:border-accent-blue/50 disabled:opacity-50 [&>option]:bg-zinc-900"
              >
                {freeMode && <option value="manual">On demand (free)</option>}
                <option value="daily">Daily</option>
                <option value="every_2_days">Every 2 Days</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Preferred Hour</label>
              <GlassInput
                aria-label="Preferred hour"
                type="number"
                disabled={freeMode}
                min={0}
                max={23}
                value={settings.preferred_hour}
                onChange={(e) => setSettings({ ...settings, preferred_hour: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Timezone</label>
              <GlassInput
                aria-label="Timezone"
                value={settings.timezone}
                disabled={freeMode}
                onChange={(e) => setSettings({ ...settings, timezone: e.target.value })}
                placeholder="UTC"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Keywords (comma-separated)</label>
              <GlassInput
                aria-label="Keywords, comma-separated"
                value={settings.keywords}
                onChange={(e) => setSettings({ ...settings, keywords: e.target.value })}
                placeholder="AI Engineer, ML Engineer..."
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Min Match Score</label>
              <GlassInput
                aria-label="Minimum match score"
                type="number"
                min={0}
                max={100}
                value={settings.min_match_score}
                onChange={(e) => setSettings({ ...settings, min_match_score: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Max Results per Search</label>
              <GlassInput
                aria-label="Maximum results per search"
                type="number"
                min={1}
                max={50}
                value={settings.max_results_per_search}
                onChange={(e) => setSettings({ ...settings, max_results_per_search: Number(e.target.value) })}
              />
            </div>
          </div>

          <div className="flex items-center gap-4">
            <GlassButton
              onClick={handleSave}
              disabled={saving}
              className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
            >
              {saving ? "Saving..." : "Save Settings"}
            </GlassButton>
            <GlassButton
              onClick={handleSearchNow}
              disabled={searching}
              className="bg-accent-green text-white"
            >
              <Play size={16} />
              {searching ? "Searching..." : "Search Now"}
            </GlassButton>
          </div>

          {searchResult && (
            <p role="status" className={`text-sm ${searchResult.includes("failed") ? "text-accent-red" : "text-accent-green"}`}>
              {searchResult}
            </p>
          )}

          {/* Schedule Info */}
          <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
            <div>
              <span className="text-white/40">Last run: </span>
              <span className="text-white/70">{formatTime(settings.last_run_at)}</span>
            </div>
            <div>
              <span className="text-white/40">Next run: </span>
              <span className="text-white/70">{formatTime(settings.next_run_at)}</span>
            </div>
          </div>
        </div>
      )}

      {/* Metrics */}
      {metrics && (
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">Search Metrics</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="text-center">
              <div className="text-2xl font-bold text-white">{metrics.total_runs}</div>
              <div className="text-xs text-white/40">Total Runs</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-accent-green">{metrics.completed_runs}</div>
              <div className="text-xs text-white/40">Completed</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-accent-red">{metrics.failed_runs}</div>
              <div className="text-xs text-white/40">Failed</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-white">{metrics.total_jobs_matched}</div>
              <div className="text-xs text-white/40">Jobs Matched</div>
            </div>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-4 pt-4 border-t border-white/10">
            <div className="text-center">
              <div className="text-lg font-bold text-white">{metrics.success_rate?.toFixed(0) ?? "—"}%</div>
              <div className="text-xs text-white/40">Success Rate</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-white">{formatDuration(metrics.avg_duration_ms)}</div>
              <div className="text-xs text-white/40">Avg Duration</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-white">{metrics.total_jobs_discovered}</div>
              <div className="text-xs text-white/40">Total Discovered</div>
            </div>
          </div>
        </div>
      )}

      {/* Recent Runs */}
      <div className="glass p-6">
        <h2 className="text-lg font-semibold text-white mb-4">Recent Runs</h2>
        {runs.length === 0 ? (
          <EmptyState icon={<Clock size={32} />} title="No search runs yet" description='Click "Search Now" to start your first search' />
        ) : (
          <div className="space-y-2">
            {runs.map((run) => (
              <div key={run.id} className="flex flex-wrap items-center justify-between gap-2 p-3 bg-white/5 rounded-lg">
                <div className="flex items-center gap-3 min-w-0">
                  {run.status === "completed" ? (
                    <CheckCircle size={16} className="text-accent-green shrink-0" />
                  ) : run.status === "failed" ? (
                    <XCircle size={16} className="text-accent-red shrink-0" />
                  ) : (
                    <Loader size={16} className="text-accent-amber animate-spin shrink-0" />
                  )}
                  <div className="min-w-0">
                    <span className="text-sm text-white/80">{formatTime(run.started_at)}</span>
                    <span className="text-xs text-white/40 ml-2">({formatDuration(run.duration_ms)})</span>
                  </div>
                </div>
                <div className="flex items-center gap-4 text-xs text-white/50">
                  <span className="hidden sm:inline">{run.jobs_discovered} found</span>
                  <span className="hidden sm:inline">{run.jobs_matched} matched</span>
                  <GlassBadge variant={run.status === "completed" ? "success" : run.status === "failed" ? "danger" : "warning"}>
                    {run.status}
                  </GlassBadge>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
