"use client";

import { parseUtcTimestamp } from "@/lib/utils";

import GlassBadge from "@/components/ui/GlassBadge";
import GlassButton from "@/components/ui/GlassButton";
import { Application } from "@/lib/api";
import { Building2, Clock, CheckCircle, Send, Eye, Award, XCircle } from "lucide-react";
import Link from "next/link";

const STATUS_BADGE: Record<string, { variant: string; icon: typeof Clock }> = {
  waiting_for_review: { variant: "warning", icon: Eye },
  approved: { variant: "success", icon: CheckCircle },
  submitted: { variant: "info", icon: Send },
  confirmed: { variant: "success", icon: CheckCircle },
  interview_scheduled: { variant: "info", icon: Clock },
  offer_received: { variant: "success", icon: Award },
  rejected: { variant: "danger", icon: XCircle },
  qualified: { variant: "default", icon: Clock },
  prepared: { variant: "default", icon: Clock },
};

function formatStatus(status: string): string {
  return status
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return "—";
  return parseUtcTimestamp(dateStr).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

interface ApplicationCardProps {
  application: Application;
  onAction?: (appId: number, action: string) => void;
  acting?: boolean;
}

export default function ApplicationCard({
  application,
  onAction,
  acting,
}: ApplicationCardProps) {
  const statusInfo = STATUS_BADGE[application.status] || {
    variant: "default",
    icon: Clock,
  };
  const Icon = statusInfo.icon;

  return (
    <div className="glass p-5 hover:bg-white/12 transition-all duration-200 group">
      <div className="flex items-start justify-between mb-3">
        <div className="flex-1 min-w-0">
          <Link
            href={`/applications/${application.id}`}
            className="text-base font-semibold text-white hover:text-accent-blue transition-colors truncate block"
          >
            {application.job_title || `Job #${application.job_id}`}
          </Link>
          {application.company_name && (
            <span className="text-xs text-white/50 flex items-center gap-1 mt-1">
              <Building2 size={12} />
              {application.company_name}
            </span>
          )}
        </div>
        <div className="shrink-0 ml-4">
          <GlassBadge variant={statusInfo.variant as any}>
            <Icon size={12} className="mr-1" />
            {formatStatus(application.status)}
          </GlassBadge>
        </div>
      </div>

      <div className="flex items-center gap-4 text-xs text-white/40 mb-3">
        {application.quality_score != null && (
          <span>
            Quality:{" "}
            <span className="text-white/60 font-medium">
              {Math.round(application.quality_score)}/100
            </span>
          </span>
        )}
        <span className="flex items-center gap-1">
          <Clock size={12} />
          {formatDate(application.created_at)}
        </span>
      </div>

      {/* Action buttons */}
      {onAction && (
        <div className="flex gap-2 pt-3 border-t border-white/5">
          {application.status === "waiting_for_review" && (
            <GlassButton
              size="sm"
              onClick={() => onAction(application.id, "approve")}
              disabled={acting}
              className="text-accent-green"
            >
              <CheckCircle size={14} />
              Approve
            </GlassButton>
          )}
          {application.status === "approved" && (
            <GlassButton
              size="sm"
              onClick={() => onAction(application.id, "submit")}
              disabled={acting}
              className="text-accent-blue"
            >
              <Send size={14} />
              Submit
            </GlassButton>
          )}
          {!["rejected", "withdrawn", "offer_accepted", "offer_declined"].includes(
            application.status
          ) && (
            <GlassButton
              size="sm"
              variant="ghost"
              onClick={() => onAction(application.id, "reject")}
              disabled={acting}
              className="text-accent-red"
            >
              <XCircle size={14} />
              Reject
            </GlassButton>
          )}
        </div>
      )}
    </div>
  );
}
