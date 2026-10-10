"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { setAdminToken, staffLogin } from "@/lib/admin";

export default function AdminLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totp, setTotp] = useState("");
  const [error, setError] = useState("");
  return (
    <form
      className="max-w-sm mx-auto space-y-4"
      onSubmit={async (e) => {
        e.preventDefault();
        setError("");
        try {
          const r = await staffLogin(email, password, totp || undefined);
          setAdminToken(r.access_token);
          router.replace("/admin/users");
        } catch (err: unknown) {
          setError(err instanceof Error ? err.message : "Login failed");
        }
      }}
    >
      <h1 className="text-xl font-bold text-white">Staff sign in</h1>
      <input className="w-full px-3 py-2 rounded bg-white/5 text-white" placeholder="staff email" value={email} onChange={(e) => setEmail(e.target.value)} />
      <input className="w-full px-3 py-2 rounded bg-white/5 text-white" placeholder="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
      <input className="w-full px-3 py-2 rounded bg-white/5 text-white" placeholder="MFA code (if enrolled)" inputMode="numeric" value={totp} onChange={(e) => setTotp(e.target.value)} />
      {error && <p className="text-sm text-red-400">{error}</p>}
      <button className="w-full py-2 rounded bg-amber-400/80 font-semibold" type="submit">Sign in</button>
    </form>
  );
}
