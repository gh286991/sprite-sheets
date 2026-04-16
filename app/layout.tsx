import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Sprite Character Dashboard",
  description: "Manage character generations, image costs, and prompts.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <div className="shell">
          <header className="topbar">
            <div>
              <p className="eyebrow">Sprite Ops</p>
              <Link className="brand" href="/">
                Character Dashboard
              </Link>
            </div>
            <p className="topbar-note">
              Gemini-generated assets, grouped by character and cost.
            </p>
          </header>
          <main className="content">{children}</main>
        </div>
      </body>
    </html>
  );
}
