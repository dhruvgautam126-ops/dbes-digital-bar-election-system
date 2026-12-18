import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DBES Scrutiny — Restricted Verification Workbench (Demo)",
  description:
    "Authorized Scrutiny Officer portal for advocate verification, eligibility review, objections, and appeals.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
