import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Research Copilot",
  description: "Multi-agent research workspace with retrieval memory and model routing.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
