"use client";

import GlassBadge from "@/components/ui/GlassBadge";
import { Job } from "@/lib/api";
import { MapPin, Building2, Clock, ExternalLink, Zap, Bookmark, X } from "lucide-react";
import Link from "next/link";

interface JobCardProps {
  job: Job;
  onApply?: (jobId: number) => void;
  onSave?: (jobId: number) => void;
  onIgnore?: (jobId: number) => void;
  saved?: boolean;
  hideScore?: boolean;
  applying?: boolean;
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  const color =
    value >= 70
      ? "bg-accent-green"
      : value >= 40
        ? "bg-accent-amber"
        : "bg-white/20";
  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] text-white/40 w-12 shrink-0">{label}</span>
      <div className="flex-1 h-1.5 rounded-full bg-white/5 overflow-hidden">
        <div
          className={`h-full rounded-full ${color} transition-all duration-500`}
          style={{ width: `${Math.min(value, 100)}%` }}
        />
      </div>
      <span className="text-[10px] text-white/50 w-7 text-right">{value}</span>
    </div>
  );
}

export default function JobCard({ job, onApply, onSave, onIgnore, saved, hideScore, applying }: JobCardProps) {
  const freeMode = process.env.NEXT_PUBLIC_FREE_DEMO === "true";
  return (
    <div className="glass p-5 hover:bg-white/12 transition-all duration-200 group">
      <div className="flex items-start justify-between mb-3">
        <div className="flex-1 min-w-0">
          <Link
            href={`/jobs/${job.id}`}
            className="text-base font-semibold text-white hover:text-accent-blue transition-colors truncate block"
          >
            {job.title}
          </Link>
          <div className="flex items-center gap-2 mt-1">
            {job.company_name && (
              <span className="text-xs text-white/50 flex items-center gap-1">
                <Building2 size={12} />
                {job.company_name}
              </span>
            )}
            {job.location && (
              <span className="text-xs text-white/40 flex items-center gap-1">
                <MapPin size={12} />
                {job.location}
              </span>
            )}
          </div>
        </div>
        <div className="text-right shrink-0 ml-4">
          <div className="flex items-center gap-1">
            <Zap size={14} className="text-accent-amber" />
            <span className="text-lg font-bold text-white">{hideScore ? "—" : Math.round(job.total_score)}</span>
          </div>
          <span className="text-[10px] text-white/40">match</span>
        </div>
      </div>

      {/* Badges */}
      <div className="flex flex-wrap gap-1.5 mb-3">
        {job.remote && <GlassBadge variant="success">Remote</GlassBadge>}
        {job.source && <GlassBadge variant="info">{job.source}</GlassBadge>}
        {job.applied && <GlassBadge variant="warning">{freeMode ? "Tracked" : "Applied"}</GlassBadge>}
        {saved && <GlassBadge variant="success">Saved</GlassBadge>}
        {job.interview_probability != null && (
          <GlassBadge variant="default">
            {Math.round(job.interview_probability * 100)}% interview
          </GlassBadge>
        )}
      </div>

      {/* Score breakdown */}
      {freeMode ? <p className="text-xs text-white/50 mb-3">Keyword match estimate; 70 is neutral without listed skills.</p> : /Scraper$/.test(job.source ?? "") ? <p className="text-xs text-white/50 mb-3">Score breakdown is not shown for shared listings yet.</p> : <div className="space-y-1 mb-3">
        <ScoreBar label="Role" value={Math.round(job.role_fit)} />
        <ScoreBar label="Skills" value={Math.round(job.skill_fit)} />
        <ScoreBar label="Exp" value={Math.round(job.experience_fit)} />
      </div>}

      {/* Footer */}
      <div className="flex items-center justify-between pt-3 border-t border-white/5">
        {job.url ? (
          <a
            href={job.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-white/40 hover:text-white/60 flex items-center gap-1"
          >
            <ExternalLink size={12} />
            View original
          </a>
        ) : (
          <span />
        )}
        <div className="flex items-center gap-2">
          {onSave && !saved && (
            <button
              onClick={() => onSave(job.id)}
              aria-label={`Save job ${job.title}`}
              className="text-xs px-2 py-1.5 rounded-lg bg-white/8 text-white/60 hover:bg-accent-blue/20 hover:text-white transition-colors flex items-center gap-1"
              title="Save job"
            >
              <Bookmark size={12} />
            </button>
          )}
          {onIgnore && (
            <button
              onClick={() => onIgnore(job.id)}
              aria-label={`Ignore job ${job.title}`}
              className="text-xs px-2 py-1.5 rounded-lg bg-white/8 text-white/40 hover:bg-accent-red/20 hover:text-accent-red transition-colors opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
              title="Ignore job"
            >
              <X size={12} />
            </button>
          )}
          {!job.applied && onApply && (
            <button
              onClick={() => onApply(job.id)}
              disabled={applying}
              className="text-xs px-3 py-1.5 rounded-lg bg-gradient-to-r from-accent-blue to-accent-purple text-white font-medium hover:opacity-90 transition-opacity disabled:opacity-50"
            >
              {applying ? "Applying..." : freeMode ? "Track application" : "Apply"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
