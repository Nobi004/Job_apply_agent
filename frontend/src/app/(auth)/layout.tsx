import Link from "next/link";
import Brand from "@/components/Brand";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <Link href="/" aria-label="CareerOS home"><Brand /></Link>
          <p className="text-white/50 text-sm mt-2">Your next move starts here</p>
        </div>

        {/* Auth Card */}
        <div className="glass p-8">{children}</div>

        {/* Footer */}
        <p className="text-center text-white/30 text-xs mt-6">
          Free personal tools. Built for your next chapter.
        </p>
      </div>
    </div>
  );
}
