"use client";

import { parseUtcTimestamp } from "@/lib/utils";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  getApplication,
  getApplicationDocuments,
  approveApplication,
  submitApplication,
  rejectApplication,
  generateResume,
  generateCoverLetter,
  downloadDocument,
  listResumes,
  Application,
  Document as AppDocument,
  ResumeItem,
} from "@/lib/api";
import ManualStatus from "@/components/applications/ManualStatus";
import GlassButton from "@/components/ui/GlassButton";
import GlassBadge from "@/components/ui/GlassBadge";
import { ArrowLeft, FileText, CheckCircle, Send, XCircle, Loader2, FileDown } from "lucide-react";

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
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function ApplicationDetailPage() {
  const freeMode = process.env.NEXT_PUBLIC_FREE_DEMO === "true";
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [app, setApp] = useState<Application | null>(null);
  const [documents, setDocuments] = useState<AppDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState<string | null>(null);
  const [generatingResume, setGeneratingResume] = useState(false);
  const [generatingCover, setGeneratingCover] = useState(false);
  const [resumeReady, setResumeReady] = useState(false);
  const [coverReady, setCoverReady] = useState(false);
  const [pageError, setPageError] = useState("");
  const [pageNotice, setPageNotice] = useState("");
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState<number | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const [appData, docsData, resumeList] = await Promise.all([
          getApplication(Number(id)),
          freeMode ? Promise.resolve([] as AppDocument[]) : getApplicationDocuments(Number(id)),
          listResumes().catch(() => [] as ResumeItem[]),
        ]);
        setApp(appData);
        setDocuments(docsData);
        setResumeReady(!!appData.resume_path);
        setCoverReady(!!appData.cover_letter_path);
        setResumes(resumeList);
        const primary = resumeList.find((r) => r.is_primary);
        setSelectedResumeId(primary ? primary.id : null);
      } catch {
        setApp(null);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [id, freeMode]);

  const handleAction = async (action: string) => {
    if (!app) return;
    setActing(action);
    setPageError("");
    setPageNotice("");
    try {
      let updated: Application;
      if (action === "approve") updated = await approveApplication(app.id);
      else if (action === "submit") updated = await submitApplication(app.id);
      else updated = await rejectApplication(app.id);
      setApp((prev) => (prev ? { ...prev, status: updated.status } : prev));
      setPageNotice(`Application ${action === "approve" ? "approved" : action === "submit" ? "submitted" : "rejected"}`);
    } catch (err: any) {
      setPageError(err.message || `Failed to ${action}`);
    } finally {
      setActing(null);
    }
  };

  const handleGenerateResume = async () => {
    if (!app) return;
    setGeneratingResume(true);
    setPageError("");
    setPageNotice("");
    try {
      const updated = await generateResume(app.id, selectedResumeId ?? undefined);
      setApp((prev) => (prev ? { ...prev, resume_path: updated.resume_path } : prev));
      setResumeReady(!!updated.resume_path);
      if (updated.resume_path) setPageNotice("Resume generated");
    } catch (err: any) {
      setPageError(err.message || "Failed to generate resume");
    } finally {
      setGeneratingResume(false);
    }
  };

  const handleGenerateCoverLetter = async () => {
    if (!app) return;
    setGeneratingCover(true);
    setPageError("");
    setPageNotice("");
    try {
      const updated = await generateCoverLetter(app.id, "template", selectedResumeId ?? undefined);
      setApp((prev) => (prev ? { ...prev, cover_letter_path: updated.cover_letter_path } : prev));
      setCoverReady(!!updated.cover_letter_path);
      if (updated.cover_letter_path) setPageNotice("Cover letter generated");
    } catch (err: any) {
      setPageError(err.message || "Failed to generate cover letter");
    } finally {
      setGeneratingCover(false);
    }
  };

  const handleDownload = async (docType: "resume" | "cover_letter") => {
    if (!app) return;
    setPageError("");
    setPageNotice("");
    try {
      const blob = await downloadDocument(app.id, docType);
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

  if (loading) {
    return (
      <div className="space-y-4 animate-fade-in">
        <div className="glass p-8 h-64 shimmer rounded-glass" />
      </div>
    );
  }

  if (!app) {
    return (
      <div className="space-y-4 animate-fade-in">
        <GlassButton variant="ghost" onClick={() => router.back()}>
          <ArrowLeft size={16} /> Back
        </GlassButton>
        <div className="glass p-8 text-center text-white/40">
          Application not found
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <GlassButton variant="ghost" onClick={() => router.back()}>
        <ArrowLeft size={16} /> Back to Applications
      </GlassButton>

      {pageNotice && <p role="status" className="text-accent-green text-sm">{pageNotice}</p>}
      {pageError && <p role="alert" className="text-accent-red text-sm">{pageError}</p>}

      {/* Header */}
      <div className="glass p-6">
        <div className="flex items-start justify-between mb-4">
          <div>
            <h1 className="text-2xl font-bold text-white">
              {app.job_title || `Job #${app.job_id}`}
            </h1>
            {app.company_name && (
              <p className="text-white/50 text-sm mt-1">{app.company_name}</p>
            )}
          </div>
          <GlassBadge variant="info" size="md">
            {formatStatus(app.status)}
          </GlassBadge>
        </div>

        <div className="flex items-center gap-4 text-sm text-white/40 mb-4">
          {app.quality_score != null && (
            <span>
              Quality Score:{" "}
              <span className="text-white font-medium">
                {Math.round(app.quality_score)}/100
              </span>
            </span>
          )}
          <span>Created: {formatDate(app.created_at)}</span>
          {app.applied_at && <span>Applied: {formatDate(app.applied_at)}</span>}
        </div>

        {/* Actions */}
        {freeMode && <ManualStatus application={app} onChange={setApp} />}
        <div className="flex gap-3">
          {!freeMode && app.status === "waiting_for_review" && (
            <GlassButton
              onClick={() => handleAction("approve")}
              disabled={acting !== null}
              className="bg-accent-green/20 text-accent-green border border-accent-green/30"
            >
              <CheckCircle size={16} />
              {acting === "approve" ? "Approving..." : "Approve"}
            </GlassButton>
          )}
          {!freeMode && app.status === "approved" && (
            <GlassButton
              onClick={() => handleAction("submit")}
              disabled={acting !== null}
              className="bg-accent-blue/20 text-accent-blue border border-accent-blue/30"
            >
              <Send size={16} />
              {acting === "submit" ? "Submitting..." : "Submit"}
            </GlassButton>
          )}
          {!freeMode && ![
            "rejected",
            "withdrawn",
            "offer_accepted",
            "offer_declined",
          ].includes(app.status) && (
            <GlassButton
              variant="ghost"
              onClick={() => handleAction("reject")}
              disabled={acting !== null}
              className="text-accent-red"
            >
              <XCircle size={16} />
              {acting === "reject" ? "Rejecting..." : "Reject"}
            </GlassButton>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Documents */}
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">Documents</h2>

          {/* Source resume picker */}
          {resumes.length > 0 && (
            <div className="mb-4">
              <label className="block text-xs text-white/50 mb-1">
                Source resume for generation
              </label>
              <select
                value={selectedResumeId ?? ""}
                onChange={(e) =>
                  setSelectedResumeId(e.target.value ? Number(e.target.value) : null)
                }
                className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-sm text-white focus:outline-none focus:border-accent-blue/50"
              >
                <option value="">Profile data (default)</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label || r.original_filename || `Resume ${r.id}`}
                    {r.is_primary ? " (primary)" : ""}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Generate buttons */}
          {freeMode && <p className="text-sm text-white/50 mb-3">Paid AI document generation is disabled. Use Resume Library and Resume tools for free local analysis.</p>}
          <div className="flex flex-wrap gap-2 mb-4">
            <GlassButton
              onClick={handleGenerateResume}
              disabled={freeMode || generatingResume}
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
                  ? "Regenerate Resume"
                  : "Generate Resume"}
            </GlassButton>
            <GlassButton
              onClick={handleGenerateCoverLetter}
              disabled={freeMode || generatingCover}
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
                  ? "Regenerate Cover Letter"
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

          {/* Document list */}
          {documents.length === 0 ? (
            <p className="text-sm text-white/30 italic">No documents yet</p>
          ) : (
            <div className="space-y-3">
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center gap-3 p-3 bg-white/5 rounded-lg"
                >
                  <FileText size={16} className="text-white/40 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-white/70 truncate">
                      {doc.file_path}
                    </p>
                    <p className="text-xs text-white/30">
                      {doc.doc_type}
                      {doc.quality_score != null &&
                        ` — ${Math.round(doc.quality_score)}%`}
                      {doc.truth_level && ` (${doc.truth_level})`}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Notes */}
      {app.notes && (
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-3">Notes</h2>
          <p className="text-sm text-white/60 whitespace-pre-wrap">
            {app.notes}
          </p>
        </div>
      )}
    </div>
  );
}
