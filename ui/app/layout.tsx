import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import Logo from "./components/Logo";
export const metadata: Metadata = {
  title: "DiffGate: an AI software engineer you stay in control of",
  description:
    "Give DiffGate a repo and a task. It plans, codes, tests in a sandbox and reviews itself. You approve every plan and every diff.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="bg" aria-hidden />
        <div className="bg-grid" aria-hidden />
        <header className="nav">
          <div className="nav-inner">
            <Link href="/">
              <Logo />
            </Link>
            <nav className="nav-links">
              <a href="/#how">How it works</a>
              <a href="/#features">Features</a>
              <a
                href="https://github.com/Vineet-B-Gajwani/diffgate-agent"
                target="_blank"
                rel="noopener noreferrer"
              >
                GitHub
              </a>
              <Link href="/app" className="btn btn-primary btn-sm">
                Open workspace
              </Link>
            </nav>
          </div>
        </header>
        {children}
        <footer className="footer">
          <div className="footer-inner">
            <span>▲ DiffGate</span>
            <span>Built with FastAPI, LangGraph, Docker and Next.js</span>
          </div>
        </footer>
      </body>
    </html>
  );
}