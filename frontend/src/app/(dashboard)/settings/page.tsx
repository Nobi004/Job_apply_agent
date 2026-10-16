"use client";

import { useEffect, useState } from "react";
import GlassButton from "@/components/ui/GlassButton";
import GlassInput from "@/components/ui/GlassInput";
import GlassBadge from "@/components/ui/GlassBadge";
import {
  getPolicy,
  updatePolicy,
  getNotificationPrefs,
  updateNotificationPrefs,
  testNotification,
  getSubscription,
  subscribe,
  cancelSubscription,
  Policy,
  NotificationPrefs,
  Subscription,
} from "@/lib/api";
import { Shield, Bell, CreditCard, Check } from "lucide-react";

type Tab = "policy" | "notifications" | "billing";

// Reversible free-mode kill switch — kept for future billing work (no deletions).
// Live builds hide Billing unless explicitly enabled; dev can opt in via env.
const FREE_MODE = process.env.NEXT_PUBLIC_FREE_DEMO === "true";
const BILLING_ENABLED = process.env.NEXT_PUBLIC_BILLING_ENABLED === "true";

const PLANS = [
  { key: "free", name: "Free", price: 0, apps: 20 },
  { key: "pro", name: "Pro", price: 29, apps: 200 },
  { key: "enterprise", name: "Enterprise", price: 99, apps: -1 },
];

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>("policy");
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");

  // Policy
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [policyDraft, setPolicyDraft] = useState<Partial<Policy>>({});
  const [policyLoading, setPolicyLoading] = useState(true);
  const [policySaving, setPolicySaving] = useState(false);

  // Notifications
  const [prefs, setPrefs] = useState<NotificationPrefs | null>(null);
  const [prefsDraft, setPrefsDraft] = useState<NotificationPrefs | null>(null);
  const [prefsLoading, setPrefsLoading] = useState(true);
  const [prefsSaving, setPrefsSaving] = useState(false);
  const [testResult, setTestResult] = useState<string | null>(null);

  // Billing
  const [sub, setSub] = useState<Subscription | null>(null);
  const [subLoading, setSubLoading] = useState(true);
  const [subAction, setSubAction] = useState<string | null>(null);

  useEffect(() => {
    if (tab === "policy") loadPolicy();
    if (tab === "notifications") loadPrefs();
    if (tab === "billing" && BILLING_ENABLED) loadSub();
  }, [tab]);

  async function loadPolicy() {
    setPolicyLoading(true);
    try {
      const p = await getPolicy();
      setPolicy(p);
      setPolicyDraft(p);
    } catch {
      // policy may not exist yet
    } finally {
      setPolicyLoading(false);
    }
  }

  async function loadPrefs() {
    setPrefsLoading(true);
    try {
      const p = await getNotificationPrefs();
      setPrefs(p);
      setPrefsDraft(p);
    } catch {
      // prefs may not exist yet
    } finally {
      setPrefsLoading(false);
    }
  }

  async function loadSub() {
    setSubLoading(true);
    try {
      setSub(await getSubscription());
    } catch {
      // free plan default
    } finally {
      setSubLoading(false);
    }
  }

  const handleSavePolicy = async () => {
    setPolicySaving(true);
    setNotice("");
    setFormError("");
    try {
      const updated = await updatePolicy(policyDraft);
      setPolicy(updated);
      setPolicyDraft(updated);
      setNotice("Policy saved");
    } catch (err: any) {
      setFormError(err.message || "Failed to save policy");
    } finally {
      setPolicySaving(false);
    }
  };

  const handleSavePrefs = async () => {
    if (!prefsDraft) return;
    setPrefsSaving(true);
    setNotice("");
    setFormError("");
    try {
      const res = await updateNotificationPrefs(prefsDraft);
      setPrefs(res.preferences);
      setPrefsDraft(res.preferences);
      setNotice("Preferences saved");
    } catch (err: any) {
      setFormError(err.message || "Failed to save preferences");
    } finally {
      setPrefsSaving(false);
    }
  };

  const handleTestNotification = async () => {
    try {
      await testNotification({ type: "email" });
      setTestResult("Test notification sent!");
      setTimeout(() => setTestResult(null), 3000);
    } catch (err: any) {
      setTestResult(err.message || "Failed to send test");
      setTimeout(() => setTestResult(null), 3000);
    }
  };

  const handleSubscribe = async (plan: string) => {
    setSubAction(plan);
    setNotice("");
    setFormError("");
    try {
      const updated = await subscribe(plan);
      setSub(updated);
      setNotice(`Subscribed to ${plan}`);
    } catch (err: any) {
      setFormError(err.message || "Failed to subscribe");
    } finally {
      setSubAction(null);
    }
  };

  const handleCancel = async () => {
    if (!confirm("Cancel your subscription?")) return;
    setSubAction("cancel");
    setNotice("");
    setFormError("");
    try {
      await cancelSubscription();
      setSub({ plan: "free", status: "active", monthly_applications: 0, max_applications_per_month: 20, price_monthly: 0 });
      setNotice("Subscription cancelled — back on Free");
    } catch (err: any) {
      setFormError(err.message || "Failed to cancel");
    } finally {
      setSubAction(null);
    }
  };

  const TABS: { key: Tab; label: string; icon: typeof Shield }[] = [
    { key: "policy", label: "Policy", icon: Shield },
    { key: "notifications", label: "Notifications", icon: Bell },
    ...(BILLING_ENABLED ? [{ key: "billing" as Tab, label: "Billing", icon: CreditCard }] : []),
  ];

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Settings</h1>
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

      {/* Policy Tab */}
      {tab === "policy" && (
        <div className="glass p-6 space-y-5">
          <h2 className="text-lg font-semibold text-white">Application Policy</h2>
          {policyLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => <div key={i} className="h-10 shimmer rounded-glass" />)}
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div>
                  <label className="block text-xs text-white/50 mb-1.5">Max Applications/Day</label>
                  <GlassInput
                    type="number"
                    value={policyDraft.max_applications_per_day ?? 20}
                    onChange={(e) => setPolicyDraft((p) => ({ ...p, max_applications_per_day: Number(e.target.value) }))}
                  />
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1.5">Min Match Score</label>
                  <GlassInput
                    type="number"
                    value={policyDraft.min_match_score ?? 70}
                    onChange={(e) => setPolicyDraft((p) => ({ ...p, min_match_score: Number(e.target.value) }))}
                  />
                </div>
                <div>
                  <label className="block text-xs text-white/50 mb-1.5">Min Salary</label>
                  <GlassInput
                    type="number"
                    value={policyDraft.min_salary ?? ""}
                    onChange={(e) => setPolicyDraft((p) => ({ ...p, min_salary: e.target.value ? Number(e.target.value) : null }))}
                    placeholder="No minimum"
                  />
                </div>
                <div className="flex items-center gap-3 pt-5">
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      checked={policyDraft.remote_only ?? false}
                      onChange={(e) => setPolicyDraft((p) => ({ ...p, remote_only: e.target.checked }))}
                      className="sr-only peer"
                    />
                    <div className="w-10 h-5 bg-white/10 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white" />
                  </label>
                  <span className="text-sm text-white/60">Remote Only</span>
                </div>
                <div className="flex items-center gap-3 pt-5">
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      checked={policyDraft.require_human_approval ?? true}
                      onChange={(e) => setPolicyDraft((p) => ({ ...p, require_human_approval: e.target.checked }))}
                      className="sr-only peer"
                    />
                    <div className="w-10 h-5 bg-white/10 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white" />
                  </label>
                  <span className="text-sm text-white/60">Require Human Approval</span>
                </div>
              </div>
              <div>
                <label className="block text-xs text-white/50 mb-1.5">Excluded Companies (comma-separated)</label>
                <textarea
                  value={policyDraft.excluded_companies ?? ""}
                  onChange={(e) => setPolicyDraft((p) => ({ ...p, excluded_companies: e.target.value }))}
                  placeholder="Company A, Company B..."
                  className="w-full h-20 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors resize-none text-sm"
                />
              </div>
              <GlassButton
                onClick={handleSavePolicy}
                disabled={policySaving}
                className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
              >
                {policySaving ? "Saving..." : "Save Policy"}
              </GlassButton>
            </>
          )}
        </div>
      )}

      {/* Notifications Tab */}
      {tab === "notifications" && (
        <div className="glass p-6 space-y-5">
          <h2 className="text-lg font-semibold text-white">Notification Preferences</h2>
          {FREE_MODE && <p className="text-sm text-white/50">Email and webhook delivery are unavailable on this free host. Use the Telegram page for on-demand notifications.</p>}
          {prefsLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => <div key={i} className="h-10 shimmer rounded-glass" />)}
            </div>
          ) : prefsDraft ? (
            <>
              <div className="space-y-4">
                {/* Email */}
                <div className="flex items-center gap-3">
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={FREE_MODE}
                      checked={prefsDraft.email_enabled}
                      onChange={(e) => setPrefsDraft((p) => p ? { ...p, email_enabled: e.target.checked } : p)}
                      className="sr-only peer"
                    />
                    <div className="w-10 h-5 bg-white/10 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white" />
                  </label>
                  <span className="text-sm text-white/60">Email Notifications</span>
                </div>
                {prefsDraft.email_enabled && (
                  <div>
                    <label className="block text-xs text-white/50 mb-1.5">Email Address</label>
                    <GlassInput
                      type="email"
                      value={prefsDraft.email_address}
                      onChange={(e) => setPrefsDraft((p) => p ? { ...p, email_address: e.target.value } : p)}
                      placeholder="you@example.com"
                    />
                  </div>
                )}

                {/* Webhook */}
                <div className="flex items-center gap-3">
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={FREE_MODE}
                      checked={prefsDraft.webhook_enabled}
                      onChange={(e) => setPrefsDraft((p) => p ? { ...p, webhook_enabled: e.target.checked } : p)}
                      className="sr-only peer"
                    />
                    <div className="w-10 h-5 bg-white/10 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white" />
                  </label>
                  <span className="text-sm text-white/60">Webhook Notifications</span>
                </div>
                {prefsDraft.webhook_enabled && (
                  <div>
                    <label className="block text-xs text-white/50 mb-1.5">Webhook URL</label>
                    <GlassInput
                      value={prefsDraft.webhook_url}
                      onChange={(e) => setPrefsDraft((p) => p ? { ...p, webhook_url: e.target.value } : p)}
                      placeholder="https://hooks.example.com/..."
                    />
                  </div>
                )}

                {/* Digest */}
                <div>
                  <label className="block text-xs text-white/50 mb-1.5">Digest Frequency</label>
                  <select
                    aria-label="Digest frequency"
                    value={prefsDraft.digest_frequency}
                    onChange={(e) => setPrefsDraft((p) => p ? { ...p, digest_frequency: e.target.value } : p)}
                    className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white text-sm focus:outline-none focus:border-accent-blue/50 [&>option]:bg-zinc-900"
                  >
                    <option value="realtime">Real-time</option>
                    <option value="daily">Daily</option>
                    <option value="weekly">Weekly</option>
                  </select>
                </div>

                {/* Notify toggles */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {[
                    { key: "notify_new_jobs" as const, label: "New Jobs" },
                    { key: "notify_applications" as const, label: "Applications" },
                    { key: "notify_followups" as const, label: "Follow-ups" },
                    { key: "notify_errors" as const, label: "Errors" },
                  ].map((item) => (
                    <div key={item.key} className="flex items-center gap-3">
                      <label className="relative inline-flex items-center cursor-pointer">
                        <input
                          type="checkbox"
                          checked={prefsDraft[item.key]}
                          onChange={(e) => setPrefsDraft((p) => p ? { ...p, [item.key]: e.target.checked } : p)}
                          className="sr-only peer"
                        />
                        <div className="w-10 h-5 bg-white/10 peer-focus-visible:ring-2 peer-focus-visible:ring-accent-blue/60 rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white" />
                      </label>
                      <span className="text-sm text-white/60">{item.label}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex gap-3">
                <GlassButton
                  onClick={handleSavePrefs}
                  disabled={prefsSaving}
                  className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
                >
                  {prefsSaving ? "Saving..." : "Save Preferences"}
                </GlassButton>
                <GlassButton onClick={handleTestNotification} disabled={FREE_MODE} variant="ghost">
                  <Bell size={14} />
                  Send Test
                </GlassButton>
              </div>
              {testResult && (
                <p className="text-sm text-accent-green">{testResult}</p>
              )}
            </>
          ) : (
            <p className="text-sm text-white/30">Loading preferences...</p>
          )}
        </div>
      )}

      {/* Billing Tab — hidden in free mode (BILLING_ENABLED=false), code kept for re-enable */}
      {tab === "billing" && BILLING_ENABLED && (
        <div className="space-y-6">
          {/* Current Plan */}
          <div className="glass p-6">
            <h2 className="text-lg font-semibold text-white mb-4">Current Plan</h2>
            {subLoading ? (
              <div className="h-20 shimmer rounded-glass" />
            ) : sub ? (
              <div className="space-y-3">
                <div className="flex items-center gap-3">
                  <span className="text-xl font-bold text-white capitalize">{sub.plan}</span>
                  <GlassBadge variant={sub.status === "active" ? "success" : "danger"}>
                    {sub.status}
                  </GlassBadge>
                </div>
                <div className="flex items-center gap-4 text-sm text-white/50">
                  <span>
                    {sub.monthly_applications}/{sub.max_applications_per_month === -1 ? "∞" : sub.max_applications_per_month} applications used
                  </span>
                  {sub.price_monthly > 0 && <span>${sub.price_monthly}/mo</span>}
                </div>
                {sub.max_applications_per_month !== -1 && sub.max_applications_per_month > 0 && (
                  <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-accent-blue to-accent-purple transition-all duration-500"
                      style={{
                        width: `${Math.min((sub.monthly_applications / sub.max_applications_per_month) * 100, 100)}%`,
                      }}
                    />
                  </div>
                )}
                {sub.plan !== "free" && (
                  <GlassButton variant="ghost" onClick={handleCancel} disabled={subAction === "cancel"} className="text-accent-red">
                    {subAction === "cancel" ? "Cancelling..." : "Cancel Subscription"}
                  </GlassButton>
                )}
              </div>
            ) : (
              <p className="text-sm text-white/30">Free plan</p>
            )}
          </div>

          {/* Plan Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {PLANS.map((plan) => {
              const isCurrent = sub?.plan === plan.key;
              return (
                <div
                  key={plan.key}
                  className={`glass p-6 flex flex-col ${isCurrent ? "border border-accent-blue/30" : ""}`}
                >
                  <h3 className="text-lg font-semibold text-white">{plan.name}</h3>
                  <p className="text-3xl font-bold text-white mt-2">
                    ${plan.price}
                    <span className="text-sm font-normal text-white/40">/mo</span>
                  </p>
                  <p className="text-sm text-white/40 mt-1">
                    {plan.apps === -1 ? "Unlimited" : plan.apps} applications/month
                  </p>
                  <div className="mt-4">
                    {isCurrent ? (
                      <GlassButton disabled className="w-full">
                        <Check size={16} /> Current Plan
                      </GlassButton>
                    ) : (
                      <GlassButton
                        onClick={() => handleSubscribe(plan.key)}
                        disabled={subAction === plan.key}
                        className={`w-full ${
                          plan.key === "pro"
                            ? "bg-gradient-to-r from-accent-blue to-accent-purple text-white"
                            : ""
                        }`}
                      >
                        {subAction === plan.key ? "Processing..." : "Upgrade"}
                      </GlassButton>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
