import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";

export const metadata: Metadata = {
  title: "CareerOS - AI Career Agent",
  description: "AI-powered career intelligence platform",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        {process.env.NEXT_PUBLIC_FREE_DEMO === "true" && (
          <div className="bg-amber-950 text-amber-100 px-4 py-3 text-center text-sm">
            Read-only demo with fictional data. Sign in: demo@example.com / CareerOS-Demo-2026!
            {" "}Google sign-in is available. Live searches, AI, uploads and Telegram are disabled.
            {" "}The shared demo account is read-only; personal account changes are currently disabled.
          </div>
        )}
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
