"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  getApplication,
  getAppEvents,
  getAppDocuments,
  approveApplication,
  submitApplication,
  rejectApplication,
  Application,
  AppEvent,
  AppDocument,
} from "@/lib/api";
import GlassButton from "@/components/ui/GlassButton";
import GlassBadge from "@/components/ui/GlassBadge";
import StatusTimeline from "@/components/applications/StatusTimeline";
import { ArrowLeft, FileText, CheckCircle, Send, XCircle } from "lucide-react";

function formatStatus(status: string): string {
  return status
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return "—";
  return new Date(dateStr).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function ApplicationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [app, setApp] = useState<Application | null>(null);
  const [events, setEvents] = useState<AppEvent[]>([]);
  const [documents, setDocuments] = useState<AppDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const [appData, eventsData, docsData] = await Promise.all([
          getApplication(Number(id)),
          getAppEvents(Number(id)),
          getAppDocuments(Number(id)),
        ]);
        setApp(appData);
        setEvents(eventsData);
        setDocuments(docsData);
      } catch {
        setApp(null);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [id]);

  const handleAction = async (action: string) => {
    if (!app) return;
    setActing(action);
    try {
      let updated: Application;
      if (action === "approve") updated = await approveApplication(app.id);
      else if (action === "submit") updated = await submitApplication(app.id);
      else updated = await rejectApplication(app.id);
      setApp((prev) => (prev ? { ...prev, status: updated.status } : prev));
      const newEvents = await getAppEvents(app.id);
      setEvents(newEvents);
    } catch (err: any) {
      alert(err.message || `Failed to ${action}`);
    } finally {
      setActing(null);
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
          <GlassBadge variant="info" className="text-sm px-3 py-1">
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
        <div className="flex gap-3">
          {app.status === "waiting_for_review" && (
            <GlassButton
              onClick={() => handleAction("approve")}
              disabled={acting !== null}
              className="bg-accent-green/20 text-accent-green border border-accent-green/30"
            >
              <CheckCircle size={16} />
              {acting === "approve" ? "Approving..." : "Approve"}
            </GlassButton>
          )}
          {app.status === "approved" && (
            <GlassButton
              onClick={() => handleAction("submit")}
              disabled={acting !== null}
              className="bg-accent-blue/20 text-accent-blue border border-accent-blue/30"
            >
              <Send size={16} />
              {acting === "submit" ? "Submitting..." : "Submit"}
            </GlassButton>
          )}
          {![
            "rejected",
            "withdrawn",
            "offer_accepted",
            "offer_declined",
          ].includes(app.status) && (
            <GlassButton
              variant="ghost"
              onClick={() => handleAction("reject")}
              disabled={acting !== null}
              className="text-red-400"
            >
              <XCircle size={16} />
              {acting === "reject" ? "Rejecting..." : "Reject"}
            </GlassButton>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Timeline */}
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">
            Status Timeline
          </h2>
          <StatusTimeline events={events} />
        </div>

        {/* Documents */}
        <div className="glass p-6">
          <h2 className="text-lg font-semibold text-white mb-4">Documents</h2>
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
