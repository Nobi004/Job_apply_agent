"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { adminAccess, adminOverview } from "@/lib/admin";

export default function AdminUserDetailPage() {
  const params = useParams<{ id: string }>();
  const id = Number(params.id);
  const [overview, setOverview] = useState<unknown>(null);
  const [access, setAccess] = useState<unknown>(null);
  useEffect(() => {
    if (id) {
      adminOverview(id).then(setOverview).catch(() => {});
      adminAccess(id).then(setAccess).catch(() => {});
    }
  }, [id]);
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold text-white">User 360 · {id}</h1>
      <pre className="text-xs text-white/70 bg-white/5 p-4 rounded overflow-auto">{JSON.stringify(overview, null, 2)}</pre>
      <h2 className="text-lg font-semibold text-white">Effective access</h2>
      <pre className="text-xs text-white/70 bg-white/5 p-4 rounded overflow-auto">{JSON.stringify(access, null, 2)}</pre>
    </div>
  );
}
