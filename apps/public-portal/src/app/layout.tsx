import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DBES Public — Digital Bar Election Information Portal (Demo)",
  description:
    "Public information portal for Ghaziabad Bar Association & Bar Council of Uttar Pradesh (Fictional Demonstration).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
