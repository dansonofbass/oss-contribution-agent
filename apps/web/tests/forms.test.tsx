import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProfileForm } from "@/components/profile-form";
import { Connections } from "@/components/connections";
import { Gate } from "@/components/ui";
const push = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
  useSearchParams: () => new URLSearchParams(),
}));

function wrapper() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return {
    client,
    Wrapper: ({ children }: { children: React.ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    ),
  };
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async (url: string) =>
        new Response(
          JSON.stringify(
            url.endsWith("/profiles")
              ? []
              : {
                  allow_online_public_code: false,
                  allow_paid_models: false,
                  github_write_enabled: false,
                  warning: "Explicit consent required",
                },
          ),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
    ),
  );
});

describe("profile editing", () => {
  it("preserves commas while editing a multi-value field", async () => {
    const { Wrapper } = wrapper();
    render(<ProfileForm expanded />, { wrapper: Wrapper });
    const input = screen.getByLabelText("Tools and technical skills");
    fireEvent.change(input, { target: { value: "Python," } });
    expect(input).toHaveValue("Python,");
    fireEvent.change(input, { target: { value: "Python, TypeScript" } });
    expect(input).toHaveValue("Python, TypeScript");
  });
  it("does not imply availability from a gate", () => {
    render(<Gate gate="NEEDS_REVIEW" />);
    expect(screen.getByText("Needs review")).toBeVisible();
    expect(screen.queryByText(/available/i)).toBeNull();
  });
});

describe("BYOK secret handling", () => {
  it("applies consent intent immediately and rolls back an API failure", async () => {
    let resolveRequest: (response: Response) => void = () => {};
    const pending = new Promise<Response>((resolve) => {
      resolveRequest = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url.endsWith("/settings/consent") && init?.method === "PUT")
          return pending;
        if (url.endsWith("/providers/status")) return Response.json([]);
        return Response.json({
          allow_online_public_code: false,
          allow_paid_models: false,
          github_write_enabled: false,
          warning: "Public data consent",
        });
      }),
    );
    const { Wrapper } = wrapper();
    render(<Connections />, { wrapper: Wrapper });
    const consent = await screen.findByLabelText(
      "Allow selected public evidence to leave this installation",
    );
    await waitFor(() => expect(consent).toBeEnabled());
    fireEvent.click(consent);
    expect(consent).toBeChecked();
    resolveRequest(Response.json({ error: "origin_denied" }, { status: 403 }));
    await waitFor(() => expect(consent).not.toBeChecked());
    await screen.findByRole("alert");
  });
  it("clears password entry and keeps submitted keys out of query caches and storage", async () => {
    let configured = false;
    const secret = "synthetic-private-key-for-ui-test";
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url.endsWith("/connections/openrouter") && init?.method === "PUT") {
          expect(JSON.parse(String(init.body)).credential).toBe(secret);
          configured = true;
          return Response.json({ status: "configured" });
        }
        if (url.endsWith("/providers/status"))
          return Response.json([
            {
              provider: "openrouter",
              connected: configured,
              storage: "session-memory",
              quota: null,
              health: {},
              free_eligibility: "unknown",
            },
          ]);
        return Response.json({ allow_online_public_code: false });
      }),
    );
    const { client, Wrapper } = wrapper();
    render(<Connections />, { wrapper: Wrapper });
    const input = await screen.findByLabelText("Your credential");
    expect(input).toHaveAttribute("type", "password");
    fireEvent.change(input, { target: { value: secret } });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));
    await screen.findByText(/Credential configured on the server/);
    await waitFor(() =>
      expect(screen.queryByLabelText("Your credential")).toBeNull(),
    );
    expect(
      JSON.stringify(
        client
          .getQueryCache()
          .getAll()
          .map((query) => query.state.data),
      ),
    ).not.toContain(secret);
    expect(
      JSON.stringify(
        client
          .getMutationCache()
          .getAll()
          .map((mutation) => mutation.state.variables),
      ),
    ).not.toContain(secret);
    expect(JSON.stringify(localStorage)).not.toContain(secret);
    expect(JSON.stringify(sessionStorage)).not.toContain(secret);
  });
});
