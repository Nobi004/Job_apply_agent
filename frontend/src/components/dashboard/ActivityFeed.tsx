"use client";

import { parseUtcTimestamp } from "@/lib/utils";

import GlassCard from "@/components/ui/GlassCard";
import GlassBadge from "@/components/ui/GlassBadge";
import { ActivityItem } from "@/lib/api";
import { Clock, Send, CheckCircle, XCircle, MessageSquare } from "lucide-react";

interface ActivityFeedProps {
  activities: ActivityItem[];
}

const statusConfig: Record<string, { color: "success" | "warning" | "danger" | "info" | "default"; icon: React.ReactNode }> = {
  submitted: { color: "info", icon: <Send size={12} /> },
  interview: { color: "success", icon: <MessageSquare size={12} /> },
  offer: { color: "success", icon: <CheckCircle size={12} /> },
  rejected: { color: "danger", icon: <XCircle size={12} /> },
  approved: { color: "info", icon: <CheckCircle size={12} /> },
  waiting_for_review: { color: "warning", icon: <Clock size={12} /> },
};

function timeAgo(dateStr: string): string {
  const date = parseUtcTimestamp(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  if (diffMins < 1) return "just now";
  if (diffMins < 60) return `${diffMins}m ago`;
  const diffHours = Math.floor(diffMins / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  return `${diffDays}d ago`;
}

export default function ActivityFeed({ activities }: ActivityFeedProps) {
  return (
    <GlassCard>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-white/80">
          Recent Activity
        </h3>
        <span className="text-[10px] text-white/30">
          Last {activities.length} items
        </span>
      </div>

      {activities.length === 0 ? (
        <p className="text-xs text-white/40 text-center py-4">
          No recent activity
        </p>
      ) : (
        <div className="space-y-3">
          {activities.map((item, i) => {
            const config = statusConfig[item.status] || {
              color: "default",
              icon: <Clock size={12} />,
            };
            return (
              <div
                key={i}
                className="flex items-center gap-3 py-2 border-b border-white/5 last:border-0"
              >
                <div className="shrink-0">{config.icon}</div>
                <div className="flex-1 min-w-0">
                  <p className="text-xs text-white/80 truncate">
                    <span className="font-medium">{item.job_title}</span>
                    {item.company && (
                      <span className="text-white/40"> at {item.company}</span>
                    )}
                  </p>
                  <p className="text-[10px] text-white/30 mt-0.5">
                    {timeAgo(item.created_at)}
                  </p>
                </div>
                <GlassBadge variant={config.color} size="sm">
                  {item.status.split("_").join(" ")}
                </GlassBadge>
              </div>
            );
          })}
        </div>
      )}
    </GlassCard>
  );
}
