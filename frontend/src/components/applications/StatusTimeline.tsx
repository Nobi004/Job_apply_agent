"use client";

import { parseUtcTimestamp } from "@/lib/utils";

import { AppEvent } from "@/lib/api";
import {
  Clock,
  CheckCircle,
  XCircle,
  Send,
  Eye,
  FileText,
  Award,
  Mail,
} from "lucide-react";

const STATUS_ICONS: Record<string, typeof Clock> = {
  qualified: FileText,
  prepared: FileText,
  waiting_for_review: Eye,
  approved: CheckCircle,
  submitted: Send,
  confirmed: CheckCircle,
  interview_scheduled: Clock,
  offer_received: Award,
  offer_accepted: Award,
  offer_declined: XCircle,
  rejected: XCircle,
  withdrawn: XCircle,
  ghosted: XCircle,
  responded: Mail,
};

const STATUS_COLORS: Record<string, string> = {
  qualified: "border-white/20",
  prepared: "border-white/20",
  waiting_for_review: "border-accent-amber",
  approved: "border-accent-blue",
  submitted: "border-accent-purple",
  confirmed: "border-accent-green",
  interview_scheduled: "border-accent-blue",
  offer_received: "border-accent-green",
  offer_accepted: "border-accent-green",
  offer_declined: "border-accent-red",
  rejected: "border-accent-red",
  withdrawn: "border-white/20",
  ghosted: "border-white/20",
  responded: "border-accent-blue",
};

const STATUS_DOT_COLORS: Record<string, string> = {
  qualified: "bg-white/30",
  prepared: "bg-white/30",
  waiting_for_review: "bg-accent-amber",
  approved: "bg-accent-blue",
  submitted: "bg-accent-purple",
  confirmed: "bg-accent-green",
  interview_scheduled: "bg-accent-blue",
  offer_received: "bg-accent-green",
  offer_accepted: "bg-accent-green",
  offer_declined: "bg-accent-red",
  rejected: "bg-accent-red",
  withdrawn: "bg-white/30",
  ghosted: "bg-white/30",
  responded: "bg-accent-blue",
};

function formatStatus(status: string): string {
  return status
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return "";
  const d = parseUtcTimestamp(dateStr);
  return d.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function StatusTimeline({ events }: { events: AppEvent[] }) {
  if (events.length === 0) {
    return (
      <p className="text-sm text-white/30 italic">No status changes yet</p>
    );
  }

  return (
    <div className="relative">
      <div className="absolute left-4 top-0 bottom-0 w-px bg-white/10" />
      <div className="space-y-4">
        {[...events].reverse().map((ev, i) => {
          const Icon = STATUS_ICONS[ev.to_status] || Clock;
          const borderColor = STATUS_COLORS[ev.to_status] || "border-white/20";
          const dotColor = STATUS_DOT_COLORS[ev.to_status] || "bg-white/30";
          return (
            <div key={ev.id || i} className="flex items-start gap-3 relative">
              <div
                className={`w-8 h-8 rounded-full border-2 ${borderColor} flex items-center justify-center bg-black/40 z-10 shrink-0`}
              >
                <Icon size={14} className="text-white/70" />
              </div>
              <div className="flex-1 min-w-0 pt-1">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-white">
                    {formatStatus(ev.to_status)}
                  </span>
                  {ev.from_status && (
                    <span className="text-xs text-white/30">
                      from {formatStatus(ev.from_status)}
                    </span>
                  )}
                </div>
                {ev.trigger && (
                  <span className="text-xs text-white/40">
                    by {ev.trigger}
                  </span>
                )}
                {ev.details && (
                  <p className="text-xs text-white/30 mt-0.5">{ev.details}</p>
                )}
              </div>
              <span className="text-[10px] text-white/25 shrink-0 pt-1">
                {formatDate(ev.created_at)}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
