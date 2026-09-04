"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { getJob, createApplication, Job } from "@/lib/api";
import GlassButton from "@/components/ui/GlassButton";
import GlassBadge from "@/components/ui/GlassBadge";
import {
  ArrowLeft,
  Building2,
  MapPin,
  ExternalLink,
  Zap,
  Briefcase,
} from "lucide-react";

function ScoreBar({ label, value }: { label: string; value: number }) {
  const color =
    value >= 70
      ? "bg-accent-green"
      : value >= 40
        ? "bg-accent-amber"
        : "bg-white/20";
  return (
    <div className="flex items-center gap-3">
      <span className="text-sm text-white/50 w-28 shrink-0">{label}</span>
      <div className="flex-1 h-2 rounded-full bg-white/5 overflow-hidden">
        <div
          className={`h-full rounded-full ${color} transition-all duration-500`}
          style={{ width: `${Math.min(value, 100)}%` }}
        />
      </div>
      <span className="text-sm text-white/60 w-10 text-right">
        {Math.round(value)}
      </span>
    </div>
  );
}

export default function JobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [applying, setApplying] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const data = await getJob(Number(id));
        setJob(data);
      } catch {
        setJob(null);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [id]);

  const handleApply = async () => {
    if (!job) return;
    setApplying(true);
    try {
      await createApplication(job.id);
      setJob((prev) => (prev ? { ...prev, applied: true } : prev));
    } catch (err: any) {
      alert(err.message || "Failed to create application");
    } finally {
      setApplying(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4 animate-fade-in">
        <div className="glass p-8 h-64 shimmer rounded-glass" />
      </div>
    );
  }

  if (!job) {
    return (
      <div className="space-y-4 animate-fade-in">
        <GlassButton variant="ghost" onClick={() => router.back()}>
          <ArrowLeft size={16} />
          Back
        </GlassButton>
        <div className="glass p-8 text-center text-white/40">
          Job not found
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <GlassButton variant="ghost" onClick={() => router.back()}>
        <ArrowLeft size={16} />
        Back to Jobs
      </GlassButton>

      {/* Header */}
      <div className="glass p-6">
        <div className="flex items-start justify-between mb-4">
          <div>
            <h1 className="text-2xl font-bold text-white">{job.title}</h1>
            <div className="flex items-center gap-3 mt-2">
              {job.company_name && (
                <span className="text-sm text-white/60 flex items-center gap-1">
                  <Building2 size={14} />
                  {job.company_name}
                </span>
              )}
              {job.location && (
                <span className="text-sm text-white/40 flex items-center gap-1">
                  <MapPin size={14} />
                  {job.location}
                </span>
              )}
            </div>
          </div>
          <div className="text-right">
            <div className="flex items-center gap-1">
              <Zap size={18} className="text-accent-amber" />
              <span className="text-3xl font-bold text-white">
                {Math.round(job.total_score)}
              </span>
            </div>
            <span className="text-xs text-white/40">match score</span>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 mb-4">
          {job.remote && <GlassBadge variant="success">Remote</GlassBadge>}
          {job.source && <GlassBadge variant="info">{job.source}</GlassBadge>}
          {job.applied && <GlassBadge variant="warning">Applied</GlassBadge>}
          {job.interview_probability != null && (
            <GlassBadge variant="default">
              {Math.round(job.interview_probability * 100)}% interview
              probability
            </GlassBadge>
          )}
        </div>

        <div className="flex gap-3">
          {!job.applied ? (
            <GlassButton
              onClick={handleApply}
              disabled={applying}
              className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
            >
              <Briefcase size={16} />
              {applying ? "Creating..." : "Apply Now"}
            </GlassButton>
          ) : (
            <GlassButton disabled>
              <Briefcase size={16} />
              Already Applied
            </GlassButton>
          )}
          {job.url && (
            <a href={job.url} target="_blank" rel="noopener noreferrer">
              <GlassButton variant="secondary">
                <ExternalLink size={16} />
                View Original
              </GlassButton>
            </a>
          )}
        </div>
      </div>

      {/* Score Breakdown */}
      <div className="glass p-6">
        <h2 className="text-lg font-semibold text-white mb-4">
          Score Breakdown
        </h2>
        <div className="space-y-3">
          <ScoreBar label="Role Fit" value={Math.round(job.role_fit)} />
          <ScoreBar label="Skill Fit" value={Math.round(job.skill_fit)} />
          <ScoreBar
            label="Experience"
            value={Math.round(job.experience_fit)}
          />
          <ScoreBar
            label="Seniority"
            value={Math.round(job.seniority_fit)}
          />
          <ScoreBar
            label="Location"
            value={Math.round(job.location_fit)}
          />
          <ScoreBar
            label="Compensation"
            value={Math.round(job.compensation_fit)}
          />
          <ScoreBar label="Domain" value={Math.round(job.domain_fit)} />
          <ScoreBar label="Company" value={Math.round(job.company_fit)} />
          <ScoreBar
            label="Sponsorship"
            value={Math.round(job.sponsorship_fit)}
          />
          <ScoreBar
            label="Career Growth"
            value={Math.round(job.career_growth)}
          />
        </div>
      </div>

      {/* Description */}
      {job.description && (
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-3">
            Job Description
          </h2>
          <div className="text-sm text-white/60 whitespace-pre-wrap leading-relaxed">
            {job.description}
          </div>
        </div>
      )}
    </div>
  );
}
