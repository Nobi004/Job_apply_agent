"use client";

import { useEffect, useState } from "react";
import GlassBadge from "@/components/ui/GlassBadge";
import EmptyState from "@/components/ui/EmptyState";
import {
  getLifecycleSummary,
  getConversionFunnel,
  getCareerAnalytics,
  getFeedbackStats,
  LifecycleSummary,
  FunnelData,
  CareerAnalytics,
  FeedbackStats,
} from "@/lib/api";
import {
  BarChart3,
  TrendingUp,
  Target,
  Users,
  Zap,
  Clock,
} from "lucide-react";

function StatCard({
  label,
  value,
  sub,
  Icon,
  color = "text-white",
}: {
  label: string;
  value: string | number;
  sub?: string;
  Icon: React.ComponentType<any>;
  color?: string;
}) {
  return (
    <div className="glass p-4">
      <div className="flex items-center gap-2 mb-2">
        <Icon size={16} className="text-white/30" />
        <span className="text-xs text-white/40">{label}</span>
      </div>
      <p className={`text-2xl font-bold ${color}`}>{value}</p>
      {sub && <p className="text-xs text-white/30 mt-0.5">{sub}</p>}
    </div>
  );
}

function BarItem({ label, value, max }: { label: string; value: number; max: number }) {
  const pct = max > 0 ? (value / max) * 100 : 0;
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs text-white/50 w-24 shrink-0 truncate">{label}</span>
      <div className="flex-1 h-2 rounded-full bg-white/5 overflow-hidden">
        <div
          className="h-full rounded-full bg-gradient-to-r from-accent-blue to-accent-purple transition-all duration-500"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-white/40 w-8 text-right">{value}</span>
    </div>
  );
}

function FunnelBar({ label, value, total, color }: { label: string; value: number; total: number; color: string }) {
  const pct = total > 0 ? (value / total) * 100 : 0;
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs text-white/50 w-20 shrink-0">{label}</span>
      <div className="flex-1 h-3 rounded-full bg-white/5 overflow-hidden">
        <div
          className={`h-full rounded-full ${color} transition-all duration-500`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-white/40 w-8 text-right">{value}</span>
    </div>
  );
}

export default function AnalyticsPage() {
  const [lifecycle, setLifecycle] = useState<LifecycleSummary | null>(null);
  const [funnel, setFunnel] = useState<FunnelData | null>(null);
  const [analytics, setAnalytics] = useState<CareerAnalytics | null>(null);
  const [feedback, setFeedback] = useState<FeedbackStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [lc, fn, an, fb] = await Promise.all([
          getLifecycleSummary(90),
          getConversionFunnel(90),
          getCareerAnalytics().catch(() => null),
          getFeedbackStats().catch(() => null),
        ]);
        setLifecycle(lc);
        setFunnel(fn);
        setAnalytics(an);
        setFeedback(fb);
      } catch {
        // partial data is fine
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6 animate-fade-in">
        <h1 className="text-2xl font-bold text-white">Analytics</h1>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass p-4 h-24 shimmer rounded-glass" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Analytics</h1>
        <p className="text-white/40 text-sm">Last 90 days performance overview</p>
      </div>

      {/* Overview Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          label="Total Applications"
          value={lifecycle?.total_applications ?? 0}
          Icon={Target}
        />
        <StatCard
          label="Response Rate"
          value={`${Math.round((lifecycle?.response_rate ?? 0))}%`}
          sub={`${lifecycle?.applied ?? 0} applied`}
          Icon={TrendingUp}
          color="text-accent-green"
        />
        <StatCard
          label="Interview Rate"
          value={`${Math.round((lifecycle?.interview_rate ?? 0))}%`}
          sub={`${lifecycle?.interviewed ?? 0} interviews`}
          Icon={Users}
          color="text-accent-blue"
        />
        <StatCard
          label="Offer Rate"
          value={`${Math.round((lifecycle?.offer_rate ?? 0))}%`}
          sub={`${lifecycle?.offers ?? 0} offers`}
          Icon={Zap}
          color="text-accent-amber"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pipeline Funnel */}
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">Pipeline Funnel</h2>
          {funnel ? (
            <div className="space-y-3">
              <FunnelBar
                label="Discovered"
                value={funnel.discovered}
                total={funnel.discovered}
                color="bg-white/20"
              />
              <FunnelBar
                label="Prepared"
                value={funnel.prepared}
                total={funnel.discovered}
                color="bg-accent-amber"
              />
              <FunnelBar
                label="Applied"
                value={funnel.applied}
                total={funnel.discovered}
                color="bg-accent-blue"
              />
              <FunnelBar
                label="Interviewed"
                value={funnel.interviewed}
                total={funnel.discovered}
                color="bg-accent-purple"
              />
              <FunnelBar
                label="Offered"
                value={funnel.offered}
                total={funnel.discovered}
                color="bg-accent-green"
              />
            </div>
          ) : (
            <EmptyState icon={<TrendingUp size={32} />} title="No funnel data" description="Apply to jobs to build your conversion funnel" />
          )}
        </div>

        {/* Source Breakdown */}
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">By Status</h2>
          {lifecycle ? (
            <div className="space-y-3">
              {Object.entries(lifecycle.by_status).map(([status, count]) => (
                <BarItem
                  key={status}
                  label={status.split("_").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ")}
                  value={count}
                  max={Math.max(...Object.values(lifecycle.by_status), 1)}
                />
              ))}
            </div>
          ) : (
            <EmptyState icon={<Users size={32} />} title="No status data" description="Application statuses will appear here once you start tracking" />
          )}
        </div>

        {/* Conversion Rates */}
        {funnel?.conversion_rates && Object.keys(funnel.conversion_rates).length > 0 && (
          <div className="glass p-6">
            <h2 className="text-lg font-semibold text-white mb-4">Conversion Rates</h2>
            <div className="grid grid-cols-2 gap-3">
              {Object.entries(funnel.conversion_rates).map(([key, val]) => (
                <div key={key} className="p-3 bg-white/5 rounded-lg">
                  <p className="text-lg font-bold text-white">{Math.round(val)}%</p>
                  <p className="text-xs text-white/40 capitalize">
                    {key.replace(/_/g, " ")}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Feedback Stats */}
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">Feedback Summary</h2>
          {feedback ? (
            <div className="space-y-4">
              <div className="flex items-center gap-4">
                <div className="p-3 bg-white/5 rounded-lg text-center">
                  <p className="text-2xl font-bold text-white">
                    {feedback.average_rating.toFixed(1)}
                  </p>
                  <p className="text-xs text-white/40">Avg Rating</p>
                </div>
                <div className="p-3 bg-white/5 rounded-lg text-center">
                  <p className="text-2xl font-bold text-accent-green">
                    {Math.round(feedback.recommendation_rate)}%
                  </p>
                  <p className="text-xs text-white/40">Recommendation Rate</p>
                </div>
              </div>
              {Object.keys(feedback.action_distribution).length > 0 && (
                <div>
                  <h4 className="text-xs text-white/40 mb-2">Action Distribution</h4>
                  <div className="space-y-2">
                    {Object.entries(feedback.action_distribution).map(([action, count]) => (
                      <BarItem
                        key={action}
                        label={action}
                        value={count}
                        max={Math.max(...Object.values(feedback.action_distribution), 1)}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <EmptyState icon={<Target size={32} />} title="No feedback yet" description="Rate job matches to see your feedback summary" />
          )}
        </div>
      </div>

      {/* Career Analytics */}
      {analytics && (
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">Career Overview</h2>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="p-3 bg-white/5 rounded-lg text-center">
              <p className="text-xl font-bold text-white">{analytics.total_applications}</p>
              <p className="text-xs text-white/40">Total Apps</p>
            </div>
            <div className="p-3 bg-white/5 rounded-lg text-center">
              <p className="text-xl font-bold text-accent-green">{analytics.applied}</p>
              <p className="text-xs text-white/40">Applied</p>
            </div>
            <div className="p-3 bg-white/5 rounded-lg text-center">
              <p className="text-xl font-bold text-accent-blue">{analytics.interviews}</p>
              <p className="text-xs text-white/40">Interviews</p>
            </div>
            <div className="p-3 bg-white/5 rounded-lg text-center">
              <p className="text-xl font-bold text-accent-amber">{analytics.offers}</p>
              <p className="text-xs text-white/40">Offers</p>
            </div>
            <div className="p-3 bg-white/5 rounded-lg text-center">
              <p className="text-xl font-bold text-accent-red">{analytics.rejected}</p>
              <p className="text-xs text-white/40">Rejected</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
