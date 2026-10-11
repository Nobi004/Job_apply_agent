import Link from "next/link";
import { googleLoginUrl } from "@/lib/api";

export default function FreeAccountAccess() {
  return <div className="space-y-5">
    <h2 className="text-xl font-semibold text-white">Continue with Google</h2>
    <p className="text-sm text-white/60">This free workspace uses Google sign-in. Email registration and password recovery are unavailable here. Manage your Google password through your Google account.</p>
    <a href={googleLoginUrl()} className="block text-center w-full py-3 bg-white/10 text-white rounded-lg font-medium hover:bg-white/15">Continue with Google</a>
    <Link href="/login" className="block text-center text-sm text-accent-blue">Back to sign in</Link>
  </div>;
}
