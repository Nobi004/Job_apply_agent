"use client";
import { useEffect, useState } from "react";
import { adminAudit } from "@/lib/admin";

export default function AdminAuditPage() {
  const [items, setItems] = useState<unknown[]>([]);
  useEffect(() => {
    adminAudit().then((r) => setItems(r.items)).catch(() => {});
  }, []);
  return (
    <div>
      <h1 className="text-xl font-bold text-white mb-4">Audit events</h1>
      <pre className="text-xs text-white/70 bg-white/5 p-4 rounded overflow-auto">{JSON.stringify(items.slice(0, 50), null, 2)}</pre>
    </div>
  );
}
