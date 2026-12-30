"use client";
import {
  AlertCircle,
  ArrowUpRight,
  Ban,
  Check,
  CircleHelp,
  LoaderCircle,
  ShieldAlert,
} from "lucide-react";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { errorMessage } from "@/lib/api";
import { gateLabels, safeSourceUrl, type Assessment } from "@/lib/types";

export function ErrorNotice({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  return (
    <div className="notice error-notice" role="alert">
      <AlertCircle size={18} />
      <div>
        <p>{errorMessage(error)}</p>
        {retry && (
          <button className="text-button" onClick={retry}>
            Retry connection
          </button>
        )}
      </div>
    </div>
  );
}
export function Loading({
  label = "Loading investigation…",
}: {
  label?: string;
}) {
  return (
    <div className="loading-state" role="status">
      <LoaderCircle className="spin" size={18} />
      {label}
    </div>
  );
}
export function Gate({ gate }: { gate: Assessment["gate"] }) {
  const Icon =
    gate === "BLOCKED"
      ? Ban
      : gate === "NEEDS_APPROVAL"
        ? ShieldAlert
        : gate === "NEEDS_REVIEW"
          ? CircleHelp
          : Check;
  return (
    <span className={`gate gate-${gate.toLowerCase()}`}>
      <Icon size={13} aria-hidden="true" />
      {gateLabels[gate]}
    </span>
  );
}
export function SourceLink({
  href,
  children,
  className,
}: {
  href: string;
  children: React.ReactNode;
  className?: string;
}) {
  const safe = safeSourceUrl(href);
  return safe ? (
    <a
      className={className ?? "source-link"}
      href={safe}
      target="_blank"
      rel="noopener noreferrer"
    >
      {children}
      <ArrowUpRight size={13} aria-label="opens external source" />
    </a>
  ) : (
    <span>{children}</span>
  );
}
export function EmptyState({
  title,
  children,
  icon: Icon = CircleHelp,
}: {
  title: string;
  children: React.ReactNode;
  icon?: typeof CircleHelp;
}) {
  return (
    <section className="empty-state">
      <span className="empty-icon">
        <Icon size={24} strokeWidth={1.4} />
      </span>
      <h2>{title}</h2>
      <div>{children}</div>
    </section>
  );
}
export const Tabs = TabsPrimitive.Root;
export function TabsList({
  children,
  label,
}: {
  children: React.ReactNode;
  label: string;
}) {
  return (
    <TabsPrimitive.List className="tabs-list" aria-label={label}>
      {children}
    </TabsPrimitive.List>
  );
}
export function TabsTrigger({
  value,
  children,
}: {
  value: string;
  children: React.ReactNode;
}) {
  return (
    <TabsPrimitive.Trigger className="tab-trigger" value={value}>
      {children}
    </TabsPrimitive.Trigger>
  );
}
export function TabsContent({
  value,
  children,
}: {
  value: string;
  children: React.ReactNode;
}) {
  return (
    <TabsPrimitive.Content className="tab-content" value={value}>
      {children}
    </TabsPrimitive.Content>
  );
}
