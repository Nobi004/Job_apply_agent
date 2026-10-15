"use client";

import { parseUtcTimestamp } from "@/lib/utils";

import { useEffect, useState } from "react";
import GlassButton from "@/components/ui/GlassButton";
import GlassBadge from "@/components/ui/GlassBadge";
import {
  getTelegramStatus,
  getTelegramDeepLink,
  disconnectTelegram,
  updateTelegramSettings,
  testTelegram,
  sendDigest,
  TelegramStatus,
} from "@/lib/api";
import { MessageSquare, Link, CheckCircle, XCircle, Send, RefreshCw } from "lucide-react";

export default function TelegramPage() {
  const [status, setStatus] = useState<TelegramStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [action, setAction] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    loadStatus();
  }, []);

  async function loadStatus() {
    setLoading(true);
    try {
      const s = await getTelegramStatus();
      setStatus(s);
    } catch {
      // not connected
    } finally {
      setLoading(false);
    }
  }

  const handleConnect = async () => {
    setAction("connect");
    try {
      const link = await getTelegramDeepLink();
      window.open(link.deep_link, "_blank");
      setMessage("Opening Telegram... Click the link in the bot to complete connection.");
    } catch (err: any) {
      setMessage(err.message || "Failed to get deep link");
    } finally {
      setAction(null);
    }
  };

  const handleDisconnect = async () => {
    if (!confirm("Disconnect Telegram? You'll stop receiving digests.")) return;
    setAction("disconnect");
    try {
      await disconnectTelegram();
      setStatus({ connected: false, chat_id: null, notifications_enabled: true, digest_enabled: true, connected_at: null, deep_link: null });
      setMessage("Telegram disconnected");
    } catch (err: any) {
      setMessage(err.message || "Failed to disconnect");
    } finally {
      setAction(null);
    }
  };

  const handleTest = async () => {
    setAction("test");
    setMessage(null);
    try {
      await testTelegram();
      setMessage("Test message sent!");
    } catch (err: any) {
      setMessage(err.message || "Failed to send test");
    } finally {
      setAction(null);
    }
  };

  const handleSendDigest = async () => {
    setAction("digest");
    setMessage(null);
    try {
      await sendDigest();
      setMessage("Digest sent!");
    } catch (err: any) {
      setMessage(err.message || "Failed to send digest");
    } finally {
      setAction(null);
    }
  };

  const handleToggleNotifications = async (enabled: boolean) => {
    try {
      await updateTelegramSettings({ notifications_enabled: enabled });
      setStatus((prev) => prev ? { ...prev, notifications_enabled: enabled } : prev);
    } catch (err: any) {
      setMessage(err.message || "Failed to update settings");
    }
  };

  const handleToggleDigest = async (enabled: boolean) => {
    try {
      await updateTelegramSettings({ digest_enabled: enabled });
      setStatus((prev) => prev ? { ...prev, digest_enabled: enabled } : prev);
    } catch (err: any) {
      setMessage(err.message || "Failed to update settings");
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="glass p-6 h-64 shimmer rounded-glass" />
      </div>
    );
  }

  const connected = status?.connected ?? false;

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Telegram</h1>
        <p className="text-white/40 text-sm">Connect Telegram for job digests</p>
      </div>

      {/* Connection Status */}
      <div className="glass p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <MessageSquare size={18} />
            Connection Status
          </h2>
          {connected ? (
            <GlassBadge variant="success">
              <CheckCircle size={14} className="mr-1" /> Connected
            </GlassBadge>
          ) : (
            <GlassBadge variant="danger">
              <XCircle size={14} className="mr-1" /> Not Connected
            </GlassBadge>
          )}
        </div>

        {connected ? (
          <div className="space-y-4">
            {status?.chat_id && (
              <p className="text-sm text-white/50">Chat ID: {status.chat_id}</p>
            )}
            {status?.connected_at && (
              <p className="text-sm text-white/50">
                Connected: {parseUtcTimestamp(status.connected_at).toLocaleString()}
              </p>
            )}

            <div className="space-y-3">
              <label className="flex items-center gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={status?.notifications_enabled ?? true}
                  onChange={(e) => handleToggleNotifications(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-10 h-5 bg-white/10 rounded-full peer-focus-visible:ring-2 peer-focus-visible:ring-accent-blue/60 peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white relative" />
                <span className="text-sm text-white/60">Notifications Enabled</span>
              </label>
              <label className="flex items-center gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={status?.digest_enabled ?? true}
                  onChange={(e) => handleToggleDigest(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-10 h-5 bg-white/10 rounded-full peer-focus-visible:ring-2 peer-focus-visible:ring-accent-blue/60 peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white relative" />
                <span className="text-sm text-white/60">Digest Enabled</span>
              </label>
            </div>

            <div className="flex flex-wrap gap-3">
              <GlassButton
                onClick={handleTest}
                disabled={action === "test"}
                variant="ghost"
                className="whitespace-nowrap"
              >
                <RefreshCw size={14} className={action === "test" ? "animate-spin" : ""} />
                {action === "test" ? "Sending..." : "Send Test"}
              </GlassButton>
              <GlassButton
                onClick={handleSendDigest}
                disabled={action === "digest"}
                className="bg-gradient-to-r from-accent-blue to-accent-purple text-white whitespace-nowrap"
              >
                <Send size={14} />
                {action === "digest" ? "Sending..." : "Send Digest"}
              </GlassButton>
              <GlassButton
                onClick={handleDisconnect}
                disabled={action === "disconnect"}
                variant="ghost"
                className="text-accent-red whitespace-nowrap"
              >
                {action === "disconnect" ? "Disconnecting..." : "Disconnect"}
              </GlassButton>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-white/50">
              Connect your Telegram account to receive personalized job digests.
            </p>
            <GlassButton
              onClick={handleConnect}
              disabled={action === "connect"}
              className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
            >
              <Link size={16} />
              {action === "connect" ? "Opening..." : "Connect via Telegram"}
            </GlassButton>
            <div className="text-xs text-white/30 space-y-1">
              <p>1. Click the button above</p>
              <p>2. Telegram will open with the bot</p>
              <p>3. Click &quot;Start&quot; in the bot to complete connection</p>
            </div>
          </div>
        )}

        {message && (
          <p className={`mt-4 text-sm ${message.includes("Failed") || message.includes("failed") ? "text-accent-red" : "text-accent-green"}`}>
            {message}
          </p>
        )}
      </div>
    </div>
  );
}
