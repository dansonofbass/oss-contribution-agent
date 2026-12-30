"use client";
import Image from "next/image";
import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, UserRound, Unplug } from "lucide-react";
import { api, request } from "@/lib/api";
import { dateLabel } from "@/lib/types";
import { ErrorNotice, Loading } from "./ui";

export function GitHubAppConnection() {
  const query = useQueryClient();
  const params = useSearchParams();
  const runtime = useQuery({
    queryKey: ["runtime"],
    queryFn: api.runtime,
    retry: false,
  });
  const identity = useQuery({
    queryKey: ["github-identity"],
    queryFn: api.githubIdentity,
    retry: false,
  });
  const [error, setError] = useState<unknown>();
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState("");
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
    } catch (e) {
      setError(e);
      setPending(false);
    }
  }
  async function disconnect() {
    setPending(true);
    setError(undefined);
    try {
      await request("auth/github/disconnect", { method: "DELETE" });
      await query.invalidateQueries({ queryKey: ["github-identity"] });
      await query.invalidateQueries({ queryKey: ["providers"] });
      setNotice(
        "GitHub disconnected. Revoke the App grant in GitHub Settings if you also want provider-side revocation.",
      );
    } catch (e) {
      setError(e);
    } finally {
      setPending(false);
    }
  }
  const configured =
    identity.data?.app_configured ?? runtime.data?.github_app_configured;
  return (
    <section
      id="github"
      className="settings-section"
      aria-labelledby="github-title"
    >
      <h2 id="github-title">GitHub account</h2>
      {identity.isPending ? (
        <Loading label="Checking GitHub connection..." />
      ) : (
        <div className="account-panel">
          {identity.data?.avatar_url && identity.data.login ? (
            <Image
              unoptimized
              src={identity.data.avatar_url}
              alt=""
              width={36}
              height={36}
              className="account-avatar"
            />
          ) : (
            <span className="provider-monogram">
              <UserRound size={19} />
            </span>
          )}
          <div>
            <strong>
              {identity.data?.login
                ? `@${identity.data.login}`
                : identity.data?.connected
                  ? "Public-read key configured"
                  : "Guest public discovery"}
            </strong>
            <p>
              {identity.data?.login
                ? `Identity verified by GitHub. Checked ${dateLabel(identity.data.verified_at)}.`
                : "No verified GitHub identity is being displayed. Public repositories can still be explored within anonymous limits."}
            </p>
          </div>
        </div>
      )}
      {params.get("authorization") === "failed" && (
        <p role="alert" className="notice error-notice">
          GitHub sign-in failed, was denied or expired. Try connecting again. No
          successful authentication is assumed.
        </p>
      )}
      {params.get("authorization") === "connected" && !identity.data?.login && (
        <p className="notice">
          The callback returned. Confirming your account requires a current
          identity response from the backend.
        </p>
      )}
      {!configured && !runtime.isPending ? (
        <p className="notice">
          Not configured yet. GitHub App sign-in is disabled for this
          deployment. Guest discovery and your own public-read key work
          independently.
        </p>
      ) : (
        <p className="field-hint">
          Read-only public access. Authorization returns to this
          application&apos;s fixed GitHub callback. Credentials stay on the
          server.
        </p>
      )}
      <div className="auth-actions">
        {!identity.data?.login && (
          <button
            className="button"
            disabled={!configured || pending}
            onClick={() => void connect()}
          >
            <GitBranch size={14} />
            {pending ? "Connecting..." : "Connect GitHub"}
          </button>
        )}
        {identity.data?.connected && (
          <button
            className="button"
            disabled={pending}
            onClick={() => void disconnect()}
          >
            <Unplug size={14} />
            Disconnect GitHub
          </button>
        )}
        {runtime.data?.mode === "hosted" && (
          <button
            className="text-button danger-button"
            disabled={pending}
            onClick={() =>
              void request("session/logout", { method: "POST" })
                .then(() => {
                  query.clear();
                  window.location.reload();
                })
                .catch(setError)
            }
          >
            End session and delete credentials
          </button>
        )}
      </div>
      {notice && (
        <p className="inline-status" role="status">
          {notice}
        </p>
      )}
      {error || identity.error ? (
        <ErrorNotice
          error={error ?? identity.error}
          retry={() => void identity.refetch()}
        />
      ) : null}
    </section>
  );
}
