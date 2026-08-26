import type {Metadata} from "next";

export const metadata: Metadata = {
  title: "CareerOS - AI Career Agent",
  description: "Optimize your career journey with AI-powered tools",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
