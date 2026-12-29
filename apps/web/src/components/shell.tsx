"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { useQuery } from "@tanstack/react-query";
import {
  Bookmark,
  Compass,
  KeyRound,
  Moon,
  Search,
  ShieldCheck,
  Sun,
  UserRound,
} from "lucide-react";
import { api } from "@/lib/api";

const links = [
  { href: "/", title: "Explore", icon: Search },
  { href: "/profile", title: "Profile", icon: UserRound },
  { href: "/saved", title: "Saved", icon: Bookmark },
  { href: "/settings", title: "Settings", icon: KeyRound },
];
export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 30_000,
    retry: false,
  });
  return (
    <div className="app-shell">
      <a href="#main" className="skip-link">
        Skip to workspace
      </a>
      <aside className="sidebar" aria-label="Application navigation">
        <Link href="/" className="brand">
          <span className="brand-mark">
            <Compass size={21} strokeWidth={1.6} />
          </span>
          <span>
            Fieldwork<small>OPEN SOURCE DESK</small>
          </span>
        </Link>
        <p className="nav-label">WORKSPACE</p>
        <nav>
          {links.map(({ href, title, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className={path === href ? "nav-link active" : "nav-link"}
            >
              <Icon size={17} aria-hidden="true" />
              {title}
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="local-note">
            <ShieldCheck size={16} aria-hidden="true" />
            <div>
              Read-only workspace<small>GitHub writes disabled</small>
            </div>
          </div>
          <div className="sidebar-controls">
            <span className="connection-state">
              <span
                className={
                  health.isSuccess ? "status-dot online" : "status-dot"
                }
              />
              {health.isPending
                ? "Connecting"
                : health.isSuccess
                  ? "API connected"
                  : "API offline"}
            </span>
            <button
              className="icon-button"
              aria-label="Toggle color theme"
              onClick={() =>
                setTheme(resolvedTheme === "dark" ? "light" : "dark")
              }
            >
              <Moon className="theme-moon" size={16} />
              <Sun className="theme-sun" size={16} />
            </button>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <span className="topbar-label">CONTRIBUTION INTELLIGENCE</span>
          <Link href="/history" className="text-button">
            Search history
          </Link>
          <span className="topbar-right">
            Public evidence <span aria-hidden="true">/</span> Human decisions
          </span>
        </header>
        <main id="main" tabIndex={-1}>
          {children}
        </main>
      </div>
    </div>
  );
}
