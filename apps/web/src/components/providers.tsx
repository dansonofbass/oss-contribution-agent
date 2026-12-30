"use client";
import { useState, useEffect } from "react";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { api } from "@/lib/api";
import { Loading } from "./ui";

function SessionBoundary({ children }: { children: React.ReactNode }) {
  const query = useQueryClient();
  const [expired, setExpired] = useState(false);
  // Establish one guest session before parallel data queries mount.
  const runtime = useQuery({
    queryKey: ["runtime"],
    queryFn: api.runtime,
    retry: false,
    enabled: !expired,
  });
  useEffect(() => {
    const end = () => {
      setExpired(true);
      void query.cancelQueries();
      query.clear();
    };
    window.addEventListener("fieldwork:session-expired", end);
    return () => window.removeEventListener("fieldwork:session-expired", end);
  }, [query]);
  if (expired)
    return (
      <main id="main">
        <section className="session-expired" role="alert">
          <h1>Session expired</h1>
          <p>
            Your private session is no longer valid. Reload to start a new
            session. Anonymous history from an expired session cannot be
            recovered.
          </p>
          <button
            className="button primary"
            onClick={() => window.location.reload()}
          >
            Start a new session
          </button>
        </section>
      </main>
    );
  if (runtime.isPending)
    return (
      <div className="session-expired">
        <h1>Fieldwork</h1>
        <Loading label="Opening your workspace..." />
      </div>
    );
  return children;
}

export function Providers({
  children,
  nonce,
}: {
  children: React.ReactNode;
  nonce?: string;
}) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            refetchOnWindowFocus: false,
            retry: false,
          },
          mutations: { retry: false },
        },
      }),
  );
  return (
    <ThemeProvider
      nonce={nonce}
      attribute="class"
      defaultTheme="system"
      enableSystem
      disableTransitionOnChange
    >
      <QueryClientProvider client={client}>
        <SessionBoundary>{children}</SessionBoundary>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
