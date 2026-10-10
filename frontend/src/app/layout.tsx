import type { Metadata } from "next";
import "./globals.css";
import FreeFeatureNotice from "@/components/FreeFeatureNotice";
import { AuthProvider } from "@/lib/auth";

export const metadata: Metadata = {
  title: "CareerOS — Your next move starts here",
  description: "Free personal tools for job discovery, resume insights and interview preparation.",
  icons: { icon: "/brand/careeros-mark.png", apple: "/brand/careeros-mark.png" },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        {process.env.NEXT_PUBLIC_FREE_DEMO === "true" && <FreeFeatureNotice />}
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
