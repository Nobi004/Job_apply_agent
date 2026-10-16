"use client";

import { useEffect, useState } from "react";
import GlassButton from "@/components/ui/GlassButton";
import GlassInput from "@/components/ui/GlassInput";
import GlassBadge from "@/components/ui/GlassBadge";
import EmptyState from "@/components/ui/EmptyState";
import {
  getContacts,
  createContact,
  deleteContact,
  getFollowups,
  createFollowup,
  generateOutreach,
  generateInterviewPrep,
  Contact,
  FollowUp,
} from "@/lib/api";
import {
  Users,
  Calendar,
  MessageSquare,
  Trash2,
  Send,
  Plus,
  ChevronDown,
  ChevronUp,
  UserPlus,
} from "lucide-react";

type Tab = "contacts" | "followups" | "interview";

export default function OutreachPage() {
  const [tab, setTab] = useState<Tab>("contacts");
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");

  // Contacts
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [contactsLoading, setContactsLoading] = useState(true);
  const [showAddContact, setShowAddContact] = useState(false);
  const [newContact, setNewContact] = useState({
    name: "",
    role: "",
    company_name: "",
    email: "",
    linkedin_url: "",
    notes: "",
  });

  // Follow-ups
  const [followups, setFollowups] = useState<FollowUp[]>([]);
  const [followupsLoading, setFollowupsLoading] = useState(true);
  const [showAddFollowup, setShowAddFollowup] = useState(false);
  const [newFollowup, setNewFollowup] = useState({
    contact_id: 0,
    contact_name: "",
    company: "",
    job_title: "",
    priority: "medium",
    notes: "",
  });

  // Outreach generator
  const [outreachTarget, setOutreachTarget] = useState("");
  const [outreachResult, setOutreachResult] = useState<string | null>(null);
  const [outreachLoading, setOutreachLoading] = useState(false);

  // Interview prep
  const [prepCompany, setPrepCompany] = useState("");
  const [prepRole, setPrepRole] = useState("");
  const [prepResult, setPrepResult] = useState<any>(null);
  const [prepLoading, setPrepLoading] = useState(false);

  useEffect(() => {
    if (tab === "contacts") loadContacts();
    if (tab === "followups") { loadFollowups(); loadContacts(); }
  }, [tab]);

  async function loadContacts() {
    setContactsLoading(true);
    try {
      setContacts(await getContacts());
    } catch {
      setContacts([]);
    } finally {
      setContactsLoading(false);
    }
  }

  async function loadFollowups() {
    setFollowupsLoading(true);
    try {
      setFollowups(await getFollowups());
    } catch {
      setFollowups([]);
    } finally {
      setFollowupsLoading(false);
    }
  }

  const handleAddContact = async () => {
    if (!newContact.name.trim()) return;
    setNotice("");
    setFormError("");
    try {
      const c = await createContact(newContact);
      setContacts((prev) => [c, ...prev]);
      setNewContact({ name: "", role: "", company_name: "", email: "", linkedin_url: "", notes: "" });
      setShowAddContact(false);
      setNotice(`Contact “${c.name}” added`);
    } catch (err: any) {
      setFormError(err.message || "Failed to add contact");
    }
  };

  const handleDeleteContact = async (id: number) => {
    if (!confirm("Delete this contact?")) return;
    setNotice("");
    setFormError("");
    try {
      await deleteContact(id);
      setContacts((prev) => prev.filter((c) => c.id !== id));
      setNotice("Contact deleted");
    } catch (err: any) {
      setFormError(err.message || "Failed to delete");
    }
  };

  const handleAddFollowup = async () => {
    if (!newFollowup.contact_id) return;
    setNotice("");
    setFormError("");
    try {
      const f = await createFollowup(newFollowup);
      setFollowups((prev) => [f, ...prev]);
      setNewFollowup({ contact_id: 0, contact_name: "", company: "", job_title: "", priority: "medium", notes: "" });
      setShowAddFollowup(false);
      setNotice("Follow-up scheduled");
    } catch (err: any) {
      setFormError(err.message || "Failed to add follow-up");
    }
  };

  const handleGenerateOutreach = async () => {
    if (!outreachTarget.trim()) return;
    setOutreachLoading(true);
    setNotice("");
    setFormError("");
    try {
      const result = await generateOutreach({ contact_name: outreachTarget });
      setOutreachResult(result.body);
      setNotice("Outreach message generated");
    } catch (err: any) {
      setFormError(err.message || "Failed to generate");
    } finally {
      setOutreachLoading(false);
    }
  };

  const handleGeneratePrep = async () => {
    if (!prepCompany.trim() || !prepRole.trim()) return;
    setPrepLoading(true);
    setNotice("");
    setFormError("");
    try {
      const result = await generateInterviewPrep({ company: prepCompany, role: prepRole });
      setPrepResult(result);
      setNotice("Interview prep generated");
    } catch (err: any) {
      setFormError(err.message || "Failed to generate");
    } finally {
      setPrepLoading(false);
    }
  };

  const TABS: { key: Tab; label: string; icon: typeof Users }[] = [
    { key: "contacts", label: "Contacts", icon: Users },
    { key: "followups", label: "Follow-ups", icon: Calendar },
    { key: "interview", label: "Interview Prep", icon: MessageSquare },
  ];

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Outreach</h1>
        <p className="text-white/40 text-sm">Contacts, follow-ups, and interview prep</p>
      </div>

      {notice && <p role="status" className="text-accent-green text-sm">{notice}</p>}
      {formError && <p role="alert" className="text-accent-red text-sm">{formError}</p>}

      {/* Tabs */}
      <div className="flex gap-2">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => {
              setTab(t.key);
              setNotice("");
              setFormError("");
            }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 flex items-center gap-2 ${
              tab === t.key
                ? "bg-white/15 text-white"
                : "bg-white/5 text-white/40 hover:bg-white/10"
            }`}
          >
            <t.icon size={16} />
            {t.label}
          </button>
        ))}
      </div>

      {/* Contacts Tab */}
      {tab === "contacts" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm text-white/40">{contacts.length} contacts</span>
            <GlassButton size="sm" onClick={() => setShowAddContact(!showAddContact)}>
              <UserPlus size={14} />
              Add Contact
              {showAddContact ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            </GlassButton>
          </div>

          {showAddContact && (
            <div className="glass p-4 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-white/50 mb-1">Name *</label>
                  <GlassInput aria-label="Contact name" value={newContact.name} onChange={(e) => setNewContact((p) => ({ ...p, name: e.target.value }))} placeholder="John Smith" />
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1">Role</label>
                  <GlassInput aria-label="Contact role" value={newContact.role} onChange={(e) => setNewContact((p) => ({ ...p, role: e.target.value }))} placeholder="Software Engineer" />
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1">Company</label>
                  <GlassInput aria-label="Contact company" value={newContact.company_name} onChange={(e) => setNewContact((p) => ({ ...p, company_name: e.target.value }))} placeholder="Google" />
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1">Email</label>
                  <GlassInput aria-label="Contact email" value={newContact.email} onChange={(e) => setNewContact((p) => ({ ...p, email: e.target.value }))} placeholder="john@example.com" />
                </div>
              </div>
              <GlassButton onClick={handleAddContact} className="bg-gradient-to-r from-accent-blue to-accent-purple text-white">
                Save Contact
              </GlassButton>
            </div>
          )}

          {contactsLoading ? (
            <div className="space-y-2">
              {[1, 2, 3].map((i) => <div key={i} className="glass p-4 h-16 shimmer rounded-glass" />)}
            </div>
          ) : contacts.length === 0 ? (
            <EmptyState icon={<Users size={32} />} title="No contacts" description="Add networking contacts to track your outreach" />
          ) : (
            <div className="glass overflow-x-auto">
              <table className="w-full min-w-[560px]">
                <thead>
                  <tr className="border-b border-white/5">
                    <th className="text-left text-xs text-white/40 px-4 py-3 font-medium">Name</th>
                    <th className="text-left text-xs text-white/40 px-4 py-3 font-medium">Role</th>
                    <th className="text-left text-xs text-white/40 px-4 py-3 font-medium">Company</th>
                    <th className="text-left text-xs text-white/40 px-4 py-3 font-medium">Email</th>
                    <th className="text-right text-xs text-white/40 px-4 py-3 font-medium w-12"></th>
                  </tr>
                </thead>
                <tbody>
                  {contacts.map((c) => (
                    <tr key={c.id} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                      <td className="px-4 py-3 text-sm text-white">{c.name}</td>
                      <td className="px-4 py-3 text-sm text-white/50">{c.role || "—"}</td>
                      <td className="px-4 py-3 text-sm text-white/50">{c.company_name || "—"}</td>
                      <td className="px-4 py-3 text-sm text-white/40">{c.email || "—"}</td>
                      <td className="px-4 py-3 text-right">
                        <button onClick={() => handleDeleteContact(c.id)} aria-label={`Delete contact ${c.name}`} className="text-white/20 hover:text-accent-red transition-colors">
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Follow-ups Tab */}
      {tab === "followups" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm text-white/40">{followups.length} follow-ups</span>
            <GlassButton size="sm" onClick={() => setShowAddFollowup(!showAddFollowup)}>
              <Plus size={14} />
              Schedule Follow-up
              {showAddFollowup ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            </GlassButton>
          </div>

          {showAddFollowup && (
            <div className="glass p-4 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-white/50 mb-1">Contact Name *</label>
                  <select aria-label="Follow-up contact" value={newFollowup.contact_id} onChange={(e) => {
                    const contact = contacts.find((item) => item.id === Number(e.target.value));
                    setNewFollowup((p) => ({ ...p, contact_id: contact?.id ?? 0, contact_name: contact?.name ?? "", company: contact?.company_name ?? "" }));
                  }} className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white text-sm focus:outline-none focus:border-accent-blue/50 [&>option]:bg-zinc-900">
                    <option value={0}>Select a saved contact</option>
                    {contacts.map((contact) => <option key={contact.id} value={contact.id}>{contact.name}</option>)}
                  </select>
                  {contacts.length === 0 && <p className="text-xs text-white/50 mt-1">Add a contact in the Contacts tab first.</p>}
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1">Company</label>
                  <GlassInput aria-label="Follow-up company" value={newFollowup.company} onChange={(e) => setNewFollowup((p) => ({ ...p, company: e.target.value }))} placeholder="Google" />
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1">Job Title</label>
                  <GlassInput aria-label="Follow-up job title" value={newFollowup.job_title} onChange={(e) => setNewFollowup((p) => ({ ...p, job_title: e.target.value }))} placeholder="SWE role" />
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1">Priority</label>
                  <select
                    aria-label="Follow-up priority"
                    value={newFollowup.priority}
                    onChange={(e) => setNewFollowup((p) => ({ ...p, priority: e.target.value }))}
                    className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white text-sm focus:outline-none focus:border-accent-blue/50 [&>option]:bg-zinc-900"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                  </select>
                </div>
              </div>
              <GlassButton onClick={handleAddFollowup} disabled={!newFollowup.contact_id} className="bg-gradient-to-r from-accent-blue to-accent-purple text-white">
                Save Follow-up
              </GlassButton>
            </div>
          )}

          {followupsLoading ? (
            <div className="space-y-2">
              {[1, 2, 3].map((i) => <div key={i} className="glass p-4 h-16 shimmer rounded-glass" />)}
            </div>
          ) : followups.length === 0 ? (
            <EmptyState icon={<Calendar size={32} />} title="No follow-ups" description="Schedule follow-ups to stay on top of your networking" />
          ) : (
            <div className="space-y-2">
              {followups.map((f) => (
                <div key={f.id} className="glass p-4 flex items-center gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-white">{f.contact_name}</span>
                      {f.company && <span className="text-xs text-white/40">at {f.company}</span>}
                    </div>
                    {f.job_title && <p className="text-xs text-white/30 mt-0.5">{f.job_title}</p>}
                  </div>
                  <GlassBadge variant={f.priority === "high" ? "danger" : f.priority === "medium" ? "warning" : "default"}>
                    {f.priority}
                  </GlassBadge>
                  <GlassBadge variant={f.status === "completed" ? "success" : "info"}>
                    {f.status}
                  </GlassBadge>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Interview Prep Tab */}
      {tab === "interview" && (
        <div className="space-y-6">
          <div className="glass p-6 space-y-4">
            <h2 className="text-lg font-semibold text-white">Generate Interview Prep</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-white/50 mb-1">Company *</label>
                <GlassInput aria-label="Interview prep company" value={prepCompany} onChange={(e) => setPrepCompany(e.target.value)} placeholder="Google" />
              </div>
              <div>
                <label className="block text-xs text-white/50 mb-1">Role *</label>
                <GlassInput aria-label="Interview prep role" value={prepRole} onChange={(e) => setPrepRole(e.target.value)} placeholder="Software Engineer" />
              </div>
            </div>
            <GlassButton
              onClick={handleGeneratePrep}
              disabled={prepLoading || !prepCompany.trim() || !prepRole.trim()}
              className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
            >
              <MessageSquare size={16} />
              {prepLoading ? "Generating..." : "Generate Prep Kit"}
            </GlassButton>
          </div>

          {prepResult && (
            <div className="glass p-6 space-y-4">
              <h3 className="text-lg font-semibold text-white">
                {prepResult.company} — {prepResult.role}
              </h3>
              <p className="text-sm text-white/60">{prepResult.method}</p>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="p-3 bg-white/5 rounded-lg text-center">
                  <p className="text-2xl font-bold text-white">{prepResult.behavioral_count}</p>
                  <p className="text-xs text-white/40">Behavioral Qs</p>
                </div>
                <div className="p-3 bg-white/5 rounded-lg text-center">
                  <p className="text-2xl font-bold text-white">{prepResult.technical_count}</p>
                  <p className="text-xs text-white/40">Technical Qs</p>
                </div>
                <div className="p-3 bg-white/5 rounded-lg text-center">
                  <p className="text-2xl font-bold text-white">{prepResult.checklist_count}</p>
                  <p className="text-xs text-white/40">Checklist Items</p>
                </div>
                <div className="p-3 bg-white/5 rounded-lg text-center">
                  <p className="text-2xl font-bold text-white">{prepResult.tips_count}</p>
                  <p className="text-xs text-white/40">Tips</p>
                </div>
              </div>
              {prepResult.technical_topics?.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-2">Technical Topics</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {prepResult.technical_topics.map((t: string, i: number) => (
                      <GlassBadge key={i} variant="info">{t}</GlassBadge>
                    ))}
                  </div>
                </div>
              )}
              {prepResult.questions?.map((q: any, i: number) => (
                <div key={i} className="p-3 bg-white/5 rounded-lg">
                  <h4 className="font-medium text-white">{q.question}</h4>
                  <p className="text-sm text-white/60 mt-1">{q.answer_framework}</p>
                </div>
              ))}
              {prepResult.checklist?.length > 0 && <ul className="list-disc pl-5 text-sm text-white/70">{prepResult.checklist.map((item: string, i: number) => <li key={i}>{item}</li>)}</ul>}
              {prepResult.day_of_tips?.length > 0 && <ul className="list-disc pl-5 text-sm text-white/70">{prepResult.day_of_tips.map((item: string, i: number) => <li key={i}>{item}</li>)}</ul>}
            </div>
          )}

          {/* Outreach Generator */}
          <div className="glass p-6 space-y-4">
            <h2 className="text-lg font-semibold text-white">Generate Outreach Message</h2>
            <div>
              <label className="block text-xs text-white/50 mb-1">Contact Name *</label>
              <GlassInput value={outreachTarget} onChange={(e) => setOutreachTarget(e.target.value)} placeholder="John Smith at Google" />
            </div>
            <GlassButton
              onClick={handleGenerateOutreach}
              disabled={outreachLoading || !outreachTarget.trim()}
              className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
            >
              <Send size={16} />
              {outreachLoading ? "Generating..." : "Generate Message"}
            </GlassButton>
            {outreachResult && (
              <div className="p-4 bg-white/5 rounded-lg">
                <p className="text-sm text-white/70 whitespace-pre-wrap leading-relaxed">{outreachResult}</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
