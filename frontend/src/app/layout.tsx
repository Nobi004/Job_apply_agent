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
            Free personal features: save jobs, edit your profile, upload resumes, analyze skills and prepare for interviews.
            {" "}Sign in with Google. Analysis runs locally without paid AI. Job searches run on demand using Remotive.
            {" "}The public demo@example.com account remains read-only. Free hosting and storage limits apply.
          </div>
        )}
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
