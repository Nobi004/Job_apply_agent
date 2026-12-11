"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { getJob, getSavedJobs, getApplications, createApplication, saveJobAction, ignoreJobAction, generateResume, generateCoverLetter, downloadDocument, Job } from "@/lib/api";
import GlassButton from "@/components/ui/GlassButton";
import GlassBadge from "@/components/ui/GlassBadge";
import {
  ArrowLeft,
  Building2,
  MapPin,
  ExternalLink,
  Zap,
  Briefcase,
  Bookmark,
  X,
  FileText,
  FileDown,
  Loader2,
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
  const freeMode = process.env.NEXT_PUBLIC_FREE_DEMO === "true";
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [applying, setApplying] = useState(false);
  const [saved, setSaved] = useState(false);
  const [appId, setAppId] = useState<number | null>(null);
  const [generatingResume, setGeneratingResume] = useState(false);
  const [generatingCover, setGeneratingCover] = useState(false);
  const [resumeReady, setResumeReady] = useState(false);
  const [coverReady, setCoverReady] = useState(false);
  const [pageError, setPageError] = useState("");
  const [pageNotice, setPageNotice] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const [data, bookmarks, apps] = await Promise.all([
          getJob(Number(id)),
          getSavedJobs(500),
          getApplications().catch(() => []),
        ]);
        setSaved(bookmarks.some((item) => item.id === Number(id)));
        setJob(data);
        const existing = apps.find((a) => a.job_id === Number(id));
        if (existing) {
          setAppId(existing.id);
          setResumeReady(!!existing.resume_path);
          setCoverReady(!!existing.cover_letter_path);
        }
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
    setPageError("");
    setPageNotice("");
    try {
      const app = await createApplication(job.id);
      setAppId(app.id);
      setJob((prev) => (prev ? { ...prev, applied: true } : prev));
      setPageNotice("Application created — track it in Applications");
    } catch (err: any) {
      setPageError(err.message || "Failed to create application");
    } finally {
      setApplying(false);
    }
  };

  const handleGenerateResume = async () => {
    if (!appId) return;
    setGeneratingResume(true);
    setPageError("");
    setPageNotice("");
    try {
      const updated = await generateResume(appId);
      if (updated.resume_path) {
        setResumeReady(true);
        setPageNotice("Resume generated");
      }
    } catch (err: any) {
      setPageError(err.message || "Failed to generate resume");
    } finally {
      setGeneratingResume(false);
    }
  };

  const handleGenerateCoverLetter = async () => {
    if (!appId) return;
    setGeneratingCover(true);
    setPageError("");
    setPageNotice("");
    try {
      const updated = await generateCoverLetter(appId);
      if (updated.cover_letter_path) {
        setCoverReady(true);
        setPageNotice("Cover letter generated");
      }
    } catch (err: any) {
      setPageError(err.message || "Failed to generate cover letter");
    } finally {
      setGeneratingCover(false);
    }
  };

  const handleDownload = async (docType: "resume" | "cover_letter") => {
    if (!appId) return;
    setPageError("");
    setPageNotice("");
    try {
      const blob = await downloadDocument(appId, docType);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = docType === "resume" ? "resume.pdf" : "cover_letter.txt";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err: any) {
      setPageError(err.message || "Failed to download document");
    }
  };

  const handleSave = async () => {
    if (!job) return;
    setPageError("");
    setPageNotice("");
    try {
      await saveJobAction(job.id);
      setSaved(true);
      setPageNotice("Job saved — find it in Saved Jobs");
    } catch (err: any) {
      setPageError(err.message || "Failed to save job");
    }
  };

  const handleIgnore = async () => {
    if (!job) return;
    setPageError("");
    setPageNotice("");
    try {
      await ignoreJobAction(job.id);
      router.push("/jobs");
    } catch (err: any) {
      setPageError(err.message || "Failed to ignore job");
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

      {pageNotice && <p role="status" className="text-accent-green text-sm">{pageNotice}</p>}
      {pageError && <p role="alert" className="text-accent-red text-sm">{pageError}</p>}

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
          {job.applied && <GlassBadge variant="warning">{freeMode ? "Tracked" : "Applied"}</GlassBadge>}
          {saved && <GlassBadge variant="success">Saved</GlassBadge>}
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
              {applying ? "Creating..." : freeMode ? "Track application" : "Apply Now"}
            </GlassButton>
          ) : (
            <GlassButton disabled>
              <Briefcase size={16} />
              {freeMode ? "Already tracked" : "Already Applied"}
            </GlassButton>
          )}
          {!saved ? (
            <GlassButton onClick={handleSave} variant="ghost">
              <Bookmark size={16} />
              Save
            </GlassButton>
          ) : (
            <GlassButton disabled variant="ghost">
              <Bookmark size={16} />
              Saved
            </GlassButton>
          )}
          <GlassButton onClick={handleIgnore} variant="ghost" className="text-accent-red">
            <X size={16} />
            Ignore
          </GlassButton>
          {job.url && (
            <a href={job.url} target="_blank" rel="noopener noreferrer">
              <GlassButton variant="ghost">
                <ExternalLink size={16} />
                View Original
              </GlassButton>
            </a>
          )}
        </div>

        {/* Generate documents — visible after applying */}
        {job.applied && !freeMode && (
          <div className="mt-4 pt-4 border-t border-white/10">
            <p className="text-xs text-white/40 mb-3">Generate tailored documents:</p>
            <div className="flex flex-wrap gap-2">
              <GlassButton
                onClick={handleGenerateResume}
                disabled={generatingResume || resumeReady}
                variant="ghost"
                className="text-sm"
              >
                {generatingResume ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : resumeReady ? (
                  <FileDown size={14} />
                ) : (
                  <FileText size={14} />
                )}
                {generatingResume
                  ? "Generating..."
                  : resumeReady
                    ? "Resume Ready"
                    : "Generate Resume"}
              </GlassButton>
              <GlassButton
                onClick={handleGenerateCoverLetter}
                disabled={generatingCover || coverReady}
                variant="ghost"
                className="text-sm"
              >
                {generatingCover ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : coverReady ? (
                  <FileDown size={14} />
                ) : (
                  <FileText size={14} />
                )}
                {generatingCover
                  ? "Generating..."
                  : coverReady
                    ? "Cover Letter Ready"
                    : "Generate Cover Letter"}
              </GlassButton>
              {resumeReady && (
                <GlassButton
                  onClick={() => handleDownload("resume")}
                  variant="ghost"
                  className="text-sm"
                >
                  <FileDown size={14} />
                  Download Resume
                </GlassButton>
              )}
              {coverReady && (
                <GlassButton
                  onClick={() => handleDownload("cover_letter")}
                  variant="ghost"
                  className="text-sm"
                >
                  <FileDown size={14} />
                  Download Cover Letter
                </GlassButton>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Score Breakdown */}
      <div className="glass p-6">
        <h2 className="text-lg font-semibold text-white mb-4">
          {process.env.NEXT_PUBLIC_FREE_DEMO === 'true' ? 'Keyword match estimate' : 'Score Breakdown'}
        </h2>
        {process.env.NEXT_PUBLIC_FREE_DEMO === 'true' ? <p className="text-sm text-white/60">This free score measures how many of your listed skills occur in the job description. Without listed skills, 70 is a neutral starting value. It is not an interview prediction or a detailed fit assessment.</p> : /Scraper$/.test(job.source ?? '') ? <p className="text-sm text-white/60">Score breakdown is not shown for shared listings yet. The overall match score still ranks this job.</p> : <div className="space-y-3">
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
        </div>}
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
