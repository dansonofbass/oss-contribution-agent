"use client";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "@/lib/api";
import { ErrorNotice } from "./ui";

export function ModelLab() {
  const query = useQueryClient();
  const [scenario, setScenario] = useState("visible");
  const [confirmation, setConfirmation] = useState(false);
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<Record<string, unknown>>();
  const [error, setError] = useState<unknown>();
  const model = query.getQueryData<string | null>(["preferred-model"]);
  async function test() {
    if (!confirmation || !model) return;
    setConfirmation(false);
    setPending(true);
    setError(undefined);
    setResult(undefined);
    try {
      setResult(
        await request<Record<string, unknown>>("model-lab/test", {
          method: "POST",
          body: JSON.stringify({
            model,
            case: scenario,
            confirm_one_free_call: true,
            max_output_tokens: 1600,
          }),
        }),
      );
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }
  return (
    <section className="consent-section">
      <h2>Model Lab</h2>
      <p>
        Three independent checks. Visible text alone does not establish
        structured policy readiness. Each confirmation sends one synthetic case,
        up to 1,600 output tokens. No retry or paid fallback.
      </p>
      <p className="field-hint">
        Before testing, confirm account-side paid add-ons, credit purchase and
        top-ups are disabled. Catalog pricing cannot prove account settings.
        Reasoning tokens can consume the output budget.
      </p>
      <label>
        Test case
        <select value={scenario} onChange={(e) => setScenario(e.target.value)}>
          <option value="visible">Visible text · MODEL_OK</option>
          <option value="assigned_policy">
            Structured · assignment and approval required
          </option>
          <option value="unknown_policy">
            Structured · AI mention is not permission
          </option>
        </select>
      </label>
      <p>
        Selected model:{" "}
        <span className="mono">
          {model ?? "Choose a verified free model above"}
        </span>
      </p>
      <label className="checkbox-label">
        <input
          type="checkbox"
          checked={confirmation}
          onChange={(e) => setConfirmation(e.target.checked)}
        />
        I authorize exactly one free synthetic inference call
      </label>
      <button
        className="button"
        disabled={pending || !confirmation || !model}
        onClick={() => void test()}
      >
        {pending ? "Testing one call…" : "Run selected test"}
      </button>
      {error ? <ErrorNotice error={error} /> : null}
      {result ? (
        <div role="status">
          <h3>{String(result.status)}</h3>
          <pre className="lab-result">{JSON.stringify(result, null, 2)}</pre>
        </div>
      ) : null}
    </section>
  );
}

export function GitHubAppConnection() {
  const runtime = useQuery({
    queryKey: ["runtime"],
    queryFn: () =>
      request<{ mode: string; github_app_configured: boolean }>("runtime"),
    retry: false,
  });
  const [error, setError] = useState<unknown>();
  const [pending, setPending] = useState(false);
  async function connect() {
    setPending(true);
    setError(undefined);
    try {
      const result = await request<{ authorization_url: string }>(
        "auth/github/start",
        { method: "POST" },
      );
      const target = new URL(result.authorization_url);
      if (
        target.origin !== "https://github.com" ||
        target.pathname !== "/login/oauth/authorize"
      )
        throw new Error("invalid_authorization_url");
      window.location.assign(target.href);
    } catch (failure) {
      setError(failure);
      setPending(false);
    }
  }
  return (
    <section className="consent-section">
      <h2>Connect GitHub</h2>
      <p>
        {runtime.data?.github_app_configured
          ? "Read-only public discovery. Your identity is verified by GitHub; tokens stay on the server."
          : "Not configured yet. The owner will register the GitHub App after the production URL is known. Guest public reads and your optional public-read PAT work without it."}
      </p>
      <button
        className="button"
        disabled={!runtime.data?.github_app_configured || pending}
        onClick={() => void connect()}
      >
        Connect GitHub
      </button>
      {runtime.data?.mode === "hosted" ? (
        <button
          className="text-button"
          onClick={() =>
            void request("session/logout", { method: "POST" })
              .then(() => window.location.reload())
              .catch(setError)
          }
        >
          End session and delete saved credentials
        </button>
      ) : null}
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}
