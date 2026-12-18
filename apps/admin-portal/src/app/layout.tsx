import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DBES Audit & Administration — Restricted Oversight Portal (Demo)",
  description:
    "Restricted administrative and audit portal for election configuration, RBAC, audit integrity, corrections, and certification workflow.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
