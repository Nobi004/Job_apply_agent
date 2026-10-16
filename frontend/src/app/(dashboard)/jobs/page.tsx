"use client";

import { useEffect, useState } from "react";
import JobCard from "@/components/jobs/JobCard";
import GlassButton from "@/components/ui/GlassButton";
import EmptyState from "@/components/ui/EmptyState";
import { getJobs, getSavedJobs, createApplication, saveJobAction, ignoreJobAction, Job } from "@/lib/api";
import { Briefcase, ChevronLeft, ChevronRight } from "lucide-react";

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [applying, setApplying] = useState<number | null>(null);
  const [savedIds, setSavedIds] = useState<Set<number>>(new Set());
  const [pageError, setPageError] = useState("");
  const [pageNotice, setPageNotice] = useState("");
  const limit = 12;
  const totalPages = Math.ceil(total / limit);

  useEffect(() => {
    async function load() {
      setLoading(true);
      setPageError("");
      try {
        const [res, bookmarks] = await Promise.all([getJobs(page, limit), getSavedJobs(500)]);
        setSavedIds(new Set(bookmarks.map((item) => item.id)));
        setJobs(res.items);
        setTotal(res.total);
      } catch (err: any) {
        setJobs([]);
        setPageError(err.message || "Failed to load jobs");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [page]);

  const handleApply = async (jobId: number) => {
    setApplying(jobId);
    setPageError("");
    setPageNotice("");
    try {
      await createApplication(jobId);
      setJobs((prev) =>
        prev.map((j) => (j.id === jobId ? { ...j, applied: true } : j))
      );
      setPageNotice("Application created — track it in Applications");
    } catch (err: any) {
      setPageError(err.message || "Failed to create application");
    } finally {
      setApplying(null);
    }
  };

  const handleSave = async (jobId: number) => {
    setPageError("");
    setPageNotice("");
    try {
      await saveJobAction(jobId);
      setSavedIds((prev) => new Set(prev).add(jobId));
      setPageNotice("Job saved — find it in Saved Jobs");
    } catch (err: any) {
      setPageError(err.message || "Failed to save job");
    }
  };

  const handleIgnore = async (jobId: number) => {
    setPageError("");
    setPageNotice("");
    try {
      await ignoreJobAction(jobId);
      const remaining = jobs.filter((j) => j.id !== jobId);
      setJobs(remaining);
      setTotal((prev) => prev - 1);
      if (remaining.length === 0 && page > 1) {
        setPage((p) => p - 1);
      }
      setPageNotice("Job ignored");
    } catch (err: any) {
      setPageError(err.message || "Failed to ignore job");
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Jobs</h1>
          <p className="text-white/40 text-sm">{total} jobs found</p>
        </div>
      </div>

      {pageNotice && <p role="status" className="text-accent-green text-sm">{pageNotice}</p>}
      {pageError && <p role="alert" className="text-accent-red text-sm">{pageError}</p>}

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="glass p-5 h-64 shimmer rounded-glass" />
          ))}
        </div>
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<Briefcase size={40} />}
          title="No jobs found"
          description="Jobs will appear here once the discovery pipeline runs"
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {jobs.map((job) => (
              <JobCard
                key={job.id}
                job={job}
                onApply={handleApply}
                applying={applying === job.id}
                onSave={handleSave}
                onIgnore={handleIgnore}
                saved={savedIds.has(job.id)}
              />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-4 pt-4">
              <GlassButton
                variant="ghost"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                <ChevronLeft size={16} />
                Previous
              </GlassButton>
              <span className="text-sm text-white/50">
                Page {page} of {totalPages}
              </span>
              <GlassButton
                variant="ghost"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
                <ChevronRight size={16} />
              </GlassButton>
            </div>
          )}
        </>
      )}
    </div>
  );
}
