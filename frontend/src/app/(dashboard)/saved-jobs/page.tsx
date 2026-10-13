"use client";

import { useEffect, useState } from "react";
import JobCard from "@/components/jobs/JobCard";
import EmptyState from "@/components/ui/EmptyState";
import GlassButton from "@/components/ui/GlassButton";
import { getSavedJobs, unsaveJobAction, JobHistoryItem } from "@/lib/api";
import { Bookmark, X } from "lucide-react";

export default function SavedJobsPage() {
  const [jobs, setJobs] = useState<JobHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadJobs();
  }, []);

  async function loadJobs() {
    setLoading(true);
    try {
      const data = await getSavedJobs();
      setJobs(data);
    } catch {
      setJobs([]);
    } finally {
      setLoading(false);
    }
  }

  const handleUnsave = async (jobId: number) => {
    try {
      await unsaveJobAction(jobId);
      setJobs((prev) => prev.filter((j) => j.id !== jobId));
    } catch (err: any) {
      alert(err.message || "Failed to unsave job");
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Saved Jobs</h1>
        <p className="text-white/40 text-sm">{jobs.length} saved jobs</p>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="glass p-5 h-64 shimmer rounded-glass" />
          ))}
        </div>
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<Bookmark size={40} />}
          title="No saved jobs"
          description="Save jobs from the Jobs page to review them later"
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {jobs.map((job) => (
            <div key={job.id} className="relative group">
              <JobCard
                hideScore={job.match_score == null}
                job={{
                  id: job.id,
                  title: job.title,
                  company_name: job.company || "",
                  location: job.location,
                  url: job.url,
                  source: null,
                  description: null,
                  remote: null,
                  tags: null,
                  total_score: job.match_score ?? 0,
                  applied: false,
                  role_fit: 0,
                  skill_fit: 0,
                  experience_fit: 0,
                  seniority_fit: 0,
                  location_fit: 0,
                  compensation_fit: 0,
                  domain_fit: 0,
                  company_fit: 0,
                  sponsorship_fit: 0,
                  career_growth: 0,
                  created_at: job.first_seen_at,
                  interview_probability: null,
                }}
              />
              <button
                onClick={() => handleUnsave(job.id)}
                aria-label={`Remove ${job.title} from saved jobs`}
                className="absolute top-3 right-3 p-1.5 rounded-lg bg-white/10 opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-opacity hover:bg-accent-red/20"
                title="Remove from saved"
              >
                <X size={14} className="text-white/60" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
