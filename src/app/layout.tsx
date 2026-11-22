import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "BlockTales Studio",
  description: "Private AI-assisted Roblox filmmaking studio",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-body antialiased">{children}</body>
    </html>
  );
}
