"use client";

import { useEffect, useState } from "react";
import ManualStatus from "@/components/applications/ManualStatus";
import ApplicationCard from "@/components/applications/ApplicationCard";
import EmptyState from "@/components/ui/EmptyState";
import {
  getApplications,
  approveApplication,
  submitApplication,
  rejectApplication,
  Application,
} from "@/lib/api";
import { FileText } from "lucide-react";

const STATUS_FILTERS = [
  { key: "", label: "All" },
  { key: "waiting_for_review", label: "Waiting" },
  { key: "approved", label: "Approved" },
  { key: "submitted", label: "Submitted" },
  { key: "interview", label: "Interview" },
  { key: "offer", label: "Offer" },
  { key: "rejected", label: "Rejected" },
];

export default function ApplicationsPage() {
  const freeMode = process.env.NEXT_PUBLIC_FREE_DEMO === "true";
  const [applications, setApplications] = useState<Application[]>([]);
  const [filter, setFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState<number | null>(null);
  const [pageError, setPageError] = useState("");
  const [pageNotice, setPageNotice] = useState("");

  const visible = filter ? applications.filter((a) => a.status === filter) : applications;

  useEffect(() => {
    async function load() {
      setLoading(true);
      setPageError("");
      try {
        const data = await getApplications();
        setApplications(data);
      } catch (err: any) {
        setApplications([]);
        setPageError(err.message || "Failed to load applications");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const handleAction = async (appId: number, action: string) => {
    setActing(appId);
    setPageError("");
    setPageNotice("");
    try {
      let updated: Application;
      if (action === "approve") {
        updated = await approveApplication(appId);
      } else if (action === "submit") {
        updated = await submitApplication(appId);
      } else {
        updated = await rejectApplication(appId);
      }
      setApplications((prev) =>
        prev.map((a) => (a.id === appId ? { ...a, status: updated.status } : a))
      );
      setPageNotice(`Application ${action === "approve" ? "approved" : action === "submit" ? "submitted" : "rejected"}`);
    } catch (err: any) {
      setPageError(err.message || `Failed to ${action}`);
    } finally {
      setActing(null);
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Applications</h1>
        <p className="text-white/40 text-sm">
          {filter ? `${visible.length} of ${applications.length} applications` : `${applications.length} applications`}
        </p>
      </div>

      {pageNotice && <p role="status" className="text-accent-green text-sm">{pageNotice}</p>}
      {pageError && <p role="alert" className="text-accent-red text-sm">{pageError}</p>}

      {/* Status filters */}
      <div className="flex flex-wrap gap-2">
        {STATUS_FILTERS.map((sf) => (
          <button
            key={sf.key}
            onClick={() => setFilter(sf.key)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 ${
              filter === sf.key
                ? "bg-white/15 text-white"
                : "bg-white/5 text-white/40 hover:bg-white/10 hover:text-white/60"
            }`}
          >
            {sf.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass p-5 h-32 shimmer rounded-glass" />
          ))}
        </div>
      ) : visible.length === 0 ? (
        <EmptyState
          icon={<FileText size={40} />}
          title={filter ? "No applications with this status" : "No applications"}
          description={
            filter
              ? "Try a different status filter"
              : "Use Track application on a job to create a progress record"
          }
        />
      ) : (
        <div className="space-y-3">
          {visible.map((app) => (
            <div key={app.id}>
            <ApplicationCard
              application={app}
              onAction={freeMode ? undefined : handleAction}
              acting={acting === app.id}
            />
            {freeMode && <ManualStatus application={app} onChange={(updated) => setApplications((items) => items.map((item) => item.id === updated.id ? updated : item))} />}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
