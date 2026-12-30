"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FlaskConical, CheckCircle2, AlertCircle } from "lucide-react";
import { api, request } from "@/lib/api";
import { numeric, record, text, type ModelInfo } from "@/lib/types";
import { ErrorNotice } from "./ui";

export function ModelLab() {
  const [scenario, setScenario] = useState("visible");
  const [confirmation, setConfirmation] = useState(false);
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<Record<string, unknown>>();
  const [error, setError] = useState<unknown>();
  const model = useQuery<string | null>({
    queryKey: ["preferred-model"],
    queryFn: async () => null,
    enabled: false,
    initialData: null,
  });
  const models = useQuery<ModelInfo[]>({
    queryKey: ["models", "openrouter"],
    queryFn: async () => [],
    enabled: false,
    initialData: [],
  });
  const fresh = useQuery<boolean>({
    queryKey: ["model-lab-key-ready"],
    queryFn: async () => false,
    enabled: false,
    initialData: false,
  });
  const settings = useQuery({ queryKey: ["settings"], queryFn: api.settings });
  const eligible =
    !!model.data &&
    models.data.some(
      (m) => m.id === model.data && m.free_eligible && m.structured_output,
    );
  const allowed =
    eligible && !!fresh.data && !!settings.data?.allow_online_public_code;
  async function test() {
    if (!confirmation || !allowed) return;
    setConfirmation(false);
    setPending(true);
    setError(undefined);
    setResult(undefined);
    try {
      setResult(
        await request<Record<string, unknown>>("model-lab/test", {
          method: "POST",
          body: JSON.stringify({
            model: model.data,
            case: scenario,
            confirm_one_free_call: true,
            max_output_tokens: 1600,
          }),
        }),
      );
    } catch (e) {
      setError(e);
    } finally {
      setPending(false);
    }
  }
  const usage = record(result?.usage);
  return (
    <section
      className="consent-section"
      id="model-lab"
      aria-labelledby="model-lab-title"
    >
      <h2 id="model-lab-title">
        <FlaskConical size={16} style={{ display: "inline", marginRight: 6 }} />
        Model Lab
      </h2>
      <p>
        Check actual output validity, not just a successful HTTP response. Each
        test sends one synthetic case, with no retries or paid fallback.
      </p>
      <div className="lab-controls">
        <label>
          Test case
          <select
            value={scenario}
            disabled={pending}
            onChange={(e) => {
              setScenario(e.target.value);
              setResult(undefined);
              setConfirmation(false);
            }}
          >
            <option value="visible">Basic visible response - MODEL_OK</option>
            <option value="assigned_policy">
              Structured policy - assignment and approval
            </option>
            <option value="unknown_policy">
              Unknown policy - AI mention is not permission
            </option>
          </select>
        </label>
        <span className="field-hint">Maximum 1,600 output tokens</span>
      </div>
      <p className="field-hint">
        Model: <code>{model.data ?? "Select a verified free model above"}</code>
        . Reasoning tokens may use the output budget. Confirm account add-ons,
        paid credit purchases and top-ups are disabled.
      </p>
      {!fresh.data ? (
        <p className="notice">
          Supply a new OpenRouter key in Connections before running a real test.
        </p>
      ) : !allowed ? (
        <p className="notice">
          Test the model catalog, select a verified free model and enable
          public-data consent first.
        </p>
      ) : null}
      <label className="check-label">
        <input
          type="checkbox"
          checked={confirmation}
          disabled={!allowed || pending}
          onChange={(e) => setConfirmation(e.target.checked)}
        />
        I authorize exactly one free synthetic inference call
      </label>
      <button
        className="button"
        disabled={!confirmation || !allowed || pending}
        onClick={() => void test()}
      >
        {pending ? "Validating output..." : "Run selected test"}
      </button>
      {error ? <ErrorNotice error={error} /> : null}
      {result ? (
        <div role="status" className="lab-output">
          <h3
            className={
              result.status === "PASS" ? "lab-status pass" : "lab-status fail"
            }
          >
            {result.status === "PASS" ? (
              <CheckCircle2 size={16} />
            ) : (
              <AlertCircle size={16} />
            )}{" "}
            {text(result.status, "FAIL")} -{" "}
            {result.status === "PASS"
              ? "Output matches this test"
              : "Output did not pass validation"}
          </h3>
          {Array.isArray(result.reasons) && result.reasons.length ? (
            <ul className="simple-list">
              {result.reasons.map((reason, i) => (
                <li key={i}>{text(reason).replaceAll("_", " ")}</li>
              ))}
            </ul>
          ) : null}
          <div className="lab-summary">
            <div>
              Reported cost
              <strong>
                {numeric(result.reported_cost) === null
                  ? "Not reported"
                  : `$${result.reported_cost}`}
              </strong>
            </div>
            <div>
              Completion tokens
              <strong>
                {numeric(usage.completion_tokens) ?? "Not reported"}
              </strong>
            </div>
            <div>
              Reasoning tokens
              <strong>
                {numeric(result.reasoning_tokens) ?? "Not reported"}
              </strong>
            </div>
            <div>
              Finish reason
              <strong>{text(result.finish_reason, "Not reported")}</strong>
            </div>
            <div>
              Latency
              <strong>
                {numeric(result.latency_ms) === null
                  ? "Unknown"
                  : `${result.latency_ms} ms`}
              </strong>
            </div>
          </div>
          <details>
            <summary>Expected JSON, validated response and diagnostics</summary>
            <pre className="lab-result">{JSON.stringify(result, null, 2)}</pre>
          </details>
          <p className="field-hint">
            Visible text alone does not establish structured policy-analysis
            readiness.
          </p>
        </div>
      ) : null}
    </section>
  );
}
