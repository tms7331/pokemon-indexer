import type { Metadata } from "next";
import Link from "next/link";

import "./globals.css";


export const metadata: Metadata = {
  title: "Pokemon Index",
  description: "Proof-of-concept dashboard for graded Pokemon card market data."
};


export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <div className="app-shell">
          <header className="topbar">
            <div className="topbar-brand">
              <div className="topbar-logo">P</div>
              <h1>Pokemon Index</h1>
            </div>
            <nav className="topnav">
              <Link href="/">Dashboard</Link>
              <Link href="/review">Review Queue</Link>
            </nav>
          </header>
          {children}
        </div>
      </body>
    </html>
  );
}
