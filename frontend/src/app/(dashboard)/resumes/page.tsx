"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import EmptyState from "@/components/ui/EmptyState";
import {
  listResumes,
  uploadResume,
  deleteResume,
  setPrimaryResume,
  ResumeItem,
} from "@/lib/api";
import { FileText } from "lucide-react";

export default function ResumesPage() {
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [listLoading, setListLoading] = useState(true);
  const [pendingId, setPendingId] = useState<number | null>(null);
  const [label, setLabel] = useState("");
  const [roleTag, setRoleTag] = useState("");

  const refresh = async () => {
    setListLoading(true);
    try {
      setResumes(await listResumes());
      setError("");
    } catch (err: any) {
      setError(err.message || "Failed to load resumes");
    } finally {
      setListLoading(false);
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const displayName = label || file.name;
      await uploadResume(file, displayName, roleTag || "general");
      setLabel("");
      setRoleTag("");
      await refresh();
      setNotice(`Uploaded “${displayName}” to your library`);
    } catch (err: any) {
      setError(err.message || "Upload failed");
    } finally {
      input.value = "";
      setBusy(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Delete this resume? This cannot be undone.")) return;
    setError("");
    setNotice("");
    setPendingId(id);
    try {
      await deleteResume(id);
      await refresh();
      setNotice("Resume deleted");
    } catch (err: any) {
      setError(err.message || "Delete failed");
    } finally {
      setPendingId(null);
    }
  };

  const handlePrimary = async (id: number) => {
    setError("");
    setNotice("");
    setPendingId(id);
    try {
      await setPrimaryResume(id);
      await refresh();
      setNotice("Primary resume updated");
    } catch (err: any) {
      setError(err.message || "Failed to set primary");
    } finally {
      setPendingId(null);
    }
  };

  return (
    <>
      <h1 className="text-xl font-semibold text-white mb-6">Resume library</h1>

      <div className="glass p-6 mb-6 space-y-4">
        <h2 className="text-sm font-semibold text-white/70">Upload a resume (PDF, DOCX, TXT — max 10 MB)</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <input
            type="text"
            aria-label="Resume label"
            placeholder="Label (e.g. Backend 2026)"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            className="px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors"
          />
          <input
            type="text"
            aria-label="Target role"
            placeholder="Target role (e.g. backend)"
            value={roleTag}
            onChange={(e) => setRoleTag(e.target.value)}
            className="px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors"
          />
        </div>
        <input
          type="file"
          aria-label="Resume file (PDF, DOCX, or TXT)"
          accept=".pdf,.docx,.txt"
          disabled={busy}
          onChange={handleFile}
          className="block w-full text-sm text-white/60 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-white/10 file:text-white hover:file:bg-white/15 transition-colors disabled:opacity-50"
        />
        {busy && <p role="status" className="text-white/40 text-sm">Uploading and extracting text...</p>}
        {notice && <p role="status" className="text-accent-green text-sm">{notice}</p>}
        {error && <p role="alert" className="text-accent-red text-sm">{error}</p>}
      </div>

      <div className="space-y-3">
        {resumes.map((r) => (
          <div key={r.id} className="glass p-4 flex items-center justify-between gap-4">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <Link
                  href={`/resumes/${r.id}`}
                  className="text-white font-medium hover:text-accent-blue transition-colors truncate"
                >
                  {r.label || r.original_filename || `Resume ${r.id}`}
                </Link>
                {r.is_primary && (
                  <span className="text-xs px-2 py-0.5 rounded-full bg-accent-green/20 text-accent-green">
                    Primary
                  </span>
                )}
              </div>
              <p className="text-white/40 text-xs mt-1">
                {r.role_tag} · {r.parse_source}
                {r.ats_last_score != null ? ` · ATS ${Math.round(r.ats_last_score)}` : ""}
              </p>
            </div>
            <div className="flex gap-2 shrink-0">
              {!r.is_primary && (
                <button
                  onClick={() => handlePrimary(r.id)}
                  disabled={pendingId !== null}
                  className="text-xs px-3 py-1.5 rounded-lg bg-white/5 text-white/60 hover:bg-white/10 transition-colors disabled:opacity-50"
                >
                  {pendingId === r.id ? "Saving..." : "Make primary"}
                </button>
              )}
              <button
                onClick={() => handleDelete(r.id)}
                disabled={pendingId !== null}
                aria-label={`Delete ${r.label || r.original_filename || `Resume ${r.id}`}`}
                className="text-xs px-3 py-1.5 rounded-lg bg-white/5 text-accent-red hover:bg-white/10 transition-colors disabled:opacity-50"
              >
                {pendingId === r.id ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        ))}
        {!listLoading && resumes.length === 0 && !error && (
          <EmptyState icon={<FileText size={32} />} title="No resumes yet" description="Upload your first resume above to build your library" />
        )}
      </div>
    </>
  );
}
