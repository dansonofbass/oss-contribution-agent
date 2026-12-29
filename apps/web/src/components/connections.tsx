"use client";
import { ModelLab, GitHubAppConnection } from "./model-lab";
import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  KeyRound,
  Link2,
  LockKeyhole,
  RefreshCw,
  Unplug,
} from "lucide-react";
import { api, request } from "@/lib/api";
import {
  record,
  text,
  type ModelInfo,
  type Provider,
  type ProviderStatus,
  type Settings,
} from "@/lib/types";
import { EmptyState, ErrorNotice, Loading } from "./ui";

const providerDetails: Record<Provider, { name: string; purpose: string }> = {
  github: {
    name: "GitHub",
    purpose: "Public repository discovery · read-only",
  },
  openrouter: {
    name: "OpenRouter",
    purpose: "Optional structured analysis · verified free models only",
  },
  groq: {
    name: "Groq",
    purpose: "Metadata only · free-tier entitlement unverified",
  },
  gemini: {
    name: "Gemini",
    purpose: "Metadata only · free-tier entitlement unverified",
  },
};

function ConnectionEditor({ status }: { status: ProviderStatus }) {
  const provider = status.provider;
  const details = providerDetails[provider];
  const input = useRef<HTMLInputElement>(null);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [keyError, setKeyError] = useState<unknown>();
  const [notice, setNotice] = useState("");
  const query = useQueryClient();
  const test = useMutation({
    mutationFn: () => api.test(provider),
    onSuccess: (result) => {
      query.setQueryData(["models", provider], result.models);
      void query.invalidateQueries({ queryKey: ["providers"] });
      setNotice("Metadata endpoint reachable. No inference was performed.");
    },
  });
  const disconnect = useMutation({
    mutationFn: () => api.disconnect(provider),
    onSuccess: () => {
      void query.invalidateQueries({ queryKey: ["providers"] });
      query.removeQueries({ queryKey: ["models", provider] });
      setNotice(
        "Session credential removed. Remove the original environment variable to prevent reload on restart.",
      );
    },
  });
  async function connect(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setKeyError(undefined);
    setSaving(true);
    // Do not use a mutation cache, browser storage or a URL for credential payloads.
    try {
      await request(`connections/${provider}`, {
        method: "PUT",
        body: JSON.stringify({ credential: input.current?.value ?? "" }),
      });
      setEditing(false);
      setNotice(
        "Credential configured on the server. Test metadata to validate connectivity.",
      );
      query.removeQueries({ queryKey: ["models", provider] });
      void query.invalidateQueries({ queryKey: ["providers"] });
    } catch (error) {
      setKeyError(error);
    } finally {
      if (input.current) input.current.value = "";
      setSaving(false);
    }
  }
  const reported = record(status.health.reported);
  const remaining = reported["x-ratelimit-remaining"];
  return (
    <article className="connection-row">
      <div className="connection-heading">
        <span className="provider-monogram" aria-hidden="true">
          {provider === "github"
            ? "GH"
            : provider === "openrouter"
              ? "OR"
              : provider === "gemini"
                ? "G"
                : "gq"}
        </span>
        <div>
          <h2>{details.name}</h2>
          <p>{details.purpose}</p>
        </div>
        <span className="connection-label">
          {status.connected ? (
            <>
              <Check size={13} />
              Configured
            </>
          ) : (
            "Not configured"
          )}
        </span>
      </div>
      <div className="connection-body">
        <dl className="connection-facts">
          <div>
            <dt>Storage</dt>
            <dd>
              {status.storage === "encrypted-ttl"
                ? "Encrypted - expires after one hour"
                : "Session memory / environment"}
            </dd>
          </div>
          <div>
            <dt>Health</dt>
            <dd>
              {text(status.health.health, "Not tested this session").replaceAll(
                "_",
                " ",
              )}
            </dd>
          </div>
          <div>
            <dt>Reported quota</dt>
            <dd>
              {typeof remaining === "string"
                ? `${remaining} reads remaining in reported window`
                : "Unknown · not reported"}
            </dd>
          </div>
        </dl>
        {(!status.connected || editing) && (
          <form
            className="credential-form"
            autoComplete="off"
            onSubmit={connect}
          >
            <label htmlFor={`key-${provider}`}>
              {status.connected ? "Replacement credential" : "Your credential"}
              <input
                id={`key-${provider}`}
                ref={input}
                type="password"
                autoComplete="off"
                spellCheck={false}
                required
                minLength={1}
                maxLength={4096}
                placeholder="Enter a key for this installation"
              />
            </label>
            <button className="button primary" type="submit" disabled={saving}>
              {saving
                ? "Connecting…"
                : status.connected
                  ? "Replace credential"
                  : "Connect"}
            </button>
            {editing && (
              <button
                className="button"
                type="button"
                onClick={() => {
                  if (input.current) input.current.value = "";
                  setEditing(false);
                }}
              >
                Cancel
              </button>
            )}
          </form>
        )}
        {status.connected && (
          <div className="connection-actions">
            <button
              className="button small"
              disabled={test.isPending || saving}
              onClick={() => {
                setNotice("");
                test.mutate();
              }}
            >
              <Link2 size={14} />
              {test.isPending ? "Testing metadata…" : "Test connection"}
            </button>
            {!editing && (
              <button className="button small" onClick={() => setEditing(true)}>
                <RefreshCw size={13} />
                Replace
              </button>
            )}
            <button
              className="button small"
              disabled={disconnect.isPending}
              onClick={() => disconnect.mutate()}
            >
              <Unplug size={14} />
              Disconnect
            </button>
          </div>
        )}
        {(keyError || test.error || disconnect.error) && (
          <ErrorNotice error={keyError || test.error || disconnect.error} />
        )}
        {notice && (
          <p role="status" className="inline-status">
            {notice}
          </p>
        )}
      </div>
    </article>
  );
}

export function Connections() {
  const [consentDraft, setConsentDraft] = useState<boolean | undefined>();
  const query = useQueryClient();
  const providers = useQuery({
    queryKey: ["providers"],
    queryFn: api.providers,
  });
  const settings = useQuery({ queryKey: ["settings"], queryFn: api.settings });
  const models = useQuery<ModelInfo[]>({
    queryKey: ["models", "openrouter"],
    queryFn: async () => [],
    enabled: false,
    initialData: [],
  });
  const preferred = useQuery<string | null>({
    queryKey: ["preferred-model"],
    queryFn: async () => null,
    enabled: false,
    initialData: null,
  });
  const consent = useMutation({
    mutationFn: api.consent,
    onMutate: (allowed) => {
      const previous = query.getQueryData<Settings>(["settings"]);
      if (previous)
        query.setQueryData(["settings"], {
          ...previous,
          allow_online_public_code: allowed,
        });
      return { previous };
    },
    onError: (_error, _allowed, context) => {
      if (context?.previous) query.setQueryData(["settings"], context.previous);
      setConsentDraft(context?.previous?.allow_online_public_code ?? false);
    },
    onSuccess: (value) => {
      query.setQueryData(["settings"], value);
      setConsentDraft(value.allow_online_public_code);
    },
  });
  const freeModels = models.data.filter(
    (model) => model.free_eligible && model.structured_output,
  );
  return (
    <div className="page-content settings-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">INSTALLATION SETTINGS</p>
          <h1>Connections</h1>
          <p>
            Your credentials. Your private workspace. No shared author keys.
          </p>
        </div>
        <span className="read-only-label">
          <LockKeyhole size={13} />
          FREE ONLY
        </span>
      </div>
      <div className="notice privacy-note">
        <KeyRound size={18} />
        <p>
          Local keys stay in backend memory or your environment. Hosted BYOK
          keys are encrypted with a one-hour expiry. Saved keys are never
          returned, cached in the browser, or added to a URL. Disconnecting a
          session does not edit your environment file.
        </p>
      </div>
      {providers.isPending && <Loading label="Loading connection metadata…" />}
      {providers.error && (
        <ErrorNotice
          error={providers.error}
          retry={() => void providers.refetch()}
        />
      )}
      {providers.data && (
        <div className="connections-list">
          {[...providers.data]
            .sort(
              (a, b) =>
                ["github", "openrouter", "groq", "gemini"].indexOf(a.provider) -
                ["github", "openrouter", "groq", "gemini"].indexOf(b.provider),
            )
            .map((status) => (
              <ConnectionEditor key={status.provider} status={status} />
            ))}
        </div>
      )}
      <GitHubAppConnection />
      <section className="consent-section">
        <p className="eyebrow">EXPLICIT DATA CONSENT</p>
        <h2>Optional online interpretation</h2>
        <p>
          Selected public evidence may be sent to a third-party provider.
          Retention and training terms vary. Groq and Gemini inference remain
          disabled until safe free-tier eligibility can be established.
        </p>
        {settings.error && <ErrorNotice error={settings.error} />}
        <label className="check-label">
          <input
            type="checkbox"
            checked={
              consentDraft ?? settings.data?.allow_online_public_code ?? false
            }
            disabled={
              settings.isPending || !!settings.error || consent.isPending
            }
            onChange={(event) => {
              setConsentDraft(event.target.checked);
              consent.mutate(event.target.checked);
            }}
          />
          Allow selected public evidence to leave this installation
        </label>
        <p className="field-hint">
          Each investigation still requires its own opt-in. No paid fallback,
          purchases or GitHub publishing are available.
        </p>
        {consent.error && <ErrorNotice error={consent.error} />}
        <label className="model-selector">
          Free structured-output model
          <select
            value={preferred.data ?? ""}
            onChange={(event) =>
              query.setQueryData(
                ["preferred-model"],
                event.target.value || null,
              )
            }
            disabled={!freeModels.length}
          >
            <option value="">
              Verify and select automatically at execution
            </option>
            {freeModels.map((model) => (
              <option key={model.id} value={model.id}>
                {model.id}
              </option>
            ))}
          </select>
        </label>
        <p className="field-hint">
          {freeModels.length
            ? `${freeModels.length} zero-priced structured models in the tested catalog. Selection applies to the next investigation this session.`
            : "Test the OpenRouter metadata connection to load a verified model catalog. No inference is performed by the test button."}
        </p>
        <div className="notice compact">
          <p>
            Free models may return empty or invalid structured output. Check
            per-run usage and fallback caveats; metadata connectivity does not
            verify inference.
          </p>
        </div>
      </section>
      <ModelLab />
      {!providers.isPending && !providers.data && !providers.error && (
        <EmptyState icon={KeyRound} title="No connection metadata">
          <p>Start your backend to manage this installation.</p>
        </EmptyState>
      )}
    </div>
  );
}
