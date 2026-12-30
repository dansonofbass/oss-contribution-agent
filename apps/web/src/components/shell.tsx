"use client";
import Link from "next/link";
import Image from "next/image";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { useQuery } from "@tanstack/react-query";
import {
  Bookmark,
  Compass,
  History,
  Moon,
  Search,
  Settings2,
  ShieldCheck,
  Sun,
  UserRound,
  GitBranch,
} from "lucide-react";
import { api } from "@/lib/api";

const links = [
  { href: "/", title: "Explore", icon: Search },
  { href: "/saved", title: "Saved", icon: Bookmark },
  { href: "/history", title: "History", icon: History },
  { href: "/profile", title: "Profile", icon: UserRound },
  { href: "/settings", title: "Settings", icon: Settings2 },
];
export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 60000,
    retry: false,
  });
  const github = useQuery({
    queryKey: ["github-identity"],
    queryFn: api.githubIdentity,
    refetchInterval: 60000,
    retry: false,
  });
  const identity = github.data;
  return (
    <div className="app-shell">
      <a
        className="skip-link"
        href="#main"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("main")?.focus();
        }}
      >
        Skip to workspace
      </a>
      <header className="app-header">
        <div className="header-inner">
          <Link href="/" className="brand" aria-label="Fieldwork home">
            <span className="brand-mark">
              <Compass size={20} strokeWidth={1.7} />
            </span>
            <span>Fieldwork</span>
            <span className="brand-caption">open source, in focus</span>
          </Link>
          <div className="header-tools">
            <Link
              href="/settings#github"
              className="account-status"
              title={
                github.error
                  ? "Account status unavailable"
                  : identity?.connected
                    ? "Manage GitHub connection"
                    : "Connect GitHub or use guest discovery"
              }
            >
              {identity?.login && identity.avatar_url ? (
                <Image
                  unoptimized
                  src={identity.avatar_url}
                  width={24}
                  height={24}
                  alt=""
                  className="account-avatar"
                />
              ) : (
                <GitBranch size={16} aria-hidden="true" />
              )}
              <span>
                {identity?.login
                  ? `@${identity.login}`
                  : identity?.connected
                    ? "Read key configured"
                    : github.isPending
                      ? "Checking GitHub"
                      : github.error
                        ? "Account unavailable"
                        : "Connect GitHub"}
              </span>
              {identity?.login ? (
                <span
                  className="connection-dot"
                  aria-label="Verified GitHub identity"
                />
              ) : null}
            </Link>
            <button
              className="icon-button theme-toggle"
              aria-label="Toggle color theme"
              onClick={() =>
                setTheme(resolvedTheme === "dark" ? "light" : "dark")
              }
            >
              <Moon className="theme-moon" size={17} />
              <Sun className="theme-sun" size={17} />
            </button>
          </div>
          <nav aria-label="Application navigation" className="primary-nav">
            {links.map(({ href, title, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                className={path === href ? "nav-link active" : "nav-link"}
                aria-current={path === href ? "page" : undefined}
              >
                <Icon size={15} aria-hidden="true" />
                {title}
              </Link>
            ))}
          </nav>
        </div>
      </header>
      <main id="main" tabIndex={-1}>
        {children}
      </main>
      <footer className="app-footer">
        <span>
          <ShieldCheck size={14} />
          Read-only GitHub access
        </span>
        <span>
          <span
            className={
              health.isSuccess ? "connection-dot" : "connection-dot offline"
            }
          />
          {health.isPending
            ? "Connecting to API"
            : health.isSuccess
              ? "API connected"
              : "API unavailable"}
        </span>
        <span>Evidence informs. You decide.</span>
      </footer>
    </div>
  );
}
