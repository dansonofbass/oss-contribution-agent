"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bookmark, Check, FileText } from "lucide-react";
import { api } from "@/lib/api";
import {
  dateLabel,
  numeric,
  record,
  text,
  repositoryUrl,
  type Assessment,
  type Report,
} from "@/lib/types";
import {
  ErrorNotice,
  Gate,
  Loading,
  SourceLink,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "./ui";

export function IssueInspector({
  assessment: a,
  report,
  runId,
  saved,
  completed,
  close,
}: {
  assessment: Assessment;
  report?: Report;
  runId: string;
  saved: boolean;
  completed: boolean;
  close: () => void;
}) {
  const [tab, setTab] = useState("overview");
  const query = useQueryClient();
  const mutation = useMutation({
    mutationFn: () =>
      saved ? api.unsaveIssue(a.issue_id) : api.saveIssue(runId, a.issue_id),
    onSuccess: () => query.invalidateQueries({ queryKey: ["saved"] }),
  });
  const sources = useQuery({
    queryKey: ["evidence", runId, a.issue_id],
    queryFn: () => api.evidence(runId, a.issue_id),
    enabled: tab === "evidence",
    initialData: report?.evidence.filter((source) =>
      a.evidence_ids.includes(source.id),
    ),
  });
  const community = a.community;
  const responseSamples = numeric(community.maintainer_response_samples);
  const ratio = numeric(community.external_merged_closed_ratio);
  const ai = record(a.ai),
    analysis = record(ai.analysis);
  return (
    <aside className="inspector-pane" aria-label="Issue evidence inspector">
      <div className="inspector-navigation">
        <button className="text-button back-button" onClick={close}>
          <ArrowLeft size={14} />
          Back to results
        </button>
        <button
          className="button small"
          disabled={!completed || mutation.isPending}
          title={
            !completed
              ? "Saving is available after the report is complete"
              : undefined
          }
          onClick={() => mutation.mutate()}
        >
          {saved ? <Check size={14} /> : <Bookmark size={14} />}{" "}
          {saved ? "Saved" : "Save issue"}
        </button>
      </div>
      <header className="inspector-header">
        <p className="eyebrow">
          {a.repository} <span className="mono">#{a.number}</span>
        </p>
        <h2 tabIndex={-1}>{a.title}</h2>
        <div className="inspector-meta">
          <Gate gate={a.gate} />
          <span className="field-hint">Checked {dateLabel(a.checked_at)}</span>
        </div>
      </header>
      <div className="inspector-actions">
        <SourceLink href={a.url} className="button primary small">
          Open Issue on GitHub
        </SourceLink>
        <SourceLink
          href={repositoryUrl(a.repository) ?? ""}
          className="button small"
        >
          Open Repository
        </SourceLink>
        <SourceLink
          href={repositoryUrl(a.repository, true) ?? ""}
          className="button small"
        >
          Fork on GitHub
        </SourceLink>
      </div>
      {mutation.error && <ErrorNotice error={mutation.error} />}
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList label="Issue investigation details">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="policy">Policy</TabsTrigger>
          <TabsTrigger value="evidence">Evidence</TabsTrigger>
          <TabsTrigger value="community">Community</TabsTrigger>
        </TabsList>
        <TabsContent value="overview">
          <section className="inspector-section">
            <h3>Problem & next action</h3>
            <p>{a.problem || a.title}</p>
            <p>{a.recommendation}</p>
            <h3>Decision conditions</h3>
            {a.blockers.length > 0 && (
              <div className="condition-list blocked">
                <h4>Confirmed blockers</h4>
                <ul>
                  {a.blockers.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {a.approvals.length > 0 && (
              <div className="condition-list approval">
                <h4>Action or approval required</h4>
                <ul>
                  {a.approvals.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {a.unknowns.length > 0 && (
              <div className="condition-list uncertain">
                <h4>Residual uncertainty</h4>
                <ul>
                  {a.unknowns.slice(0, 2).map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
                {a.unknowns.length > 2 && (
                  <details>
                    <summary>
                      {a.unknowns.length - 2} more coverage limitations
                    </summary>
                    <ul>
                      {a.unknowns.slice(2).map((item, index) => (
                        <li key={index}>{item}</li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            )}
            {!a.blockers.length && !a.approvals.length && (
              <p>
                No confirmed blocker was recorded in the checked evidence. This
                does not confirm that the issue is available.
              </p>
            )}
          </section>
          <section className="inspector-section">
            <h3>Task & skill fit</h3>
            <p>
              Provisional fit{" "}
              {a.fit_score == null ? "Unknown" : `${a.fit_score}/100`} -
              evidence coverage {Math.round((a.fit_coverage ?? 0) * 100)}%
            </p>
            <details className="evidence-technical">
              <summary>Fit factors and evidence coverage</summary>
              <ul className="simple-list">
                {a.fit_factors?.map((factor, index) => (
                  <li key={index}>
                    {String(factor.factor).replaceAll("_", " ")}:{" "}
                    {String(factor.status)} - {String(factor.weight)}% weight
                  </li>
                ))}
              </ul>
            </details>
            <p>Difficulty confidence: {a.difficulty_confidence ?? "unknown"}</p>
            {a.source_areas?.length ? (
              <ul className="simple-list">
                {a.source_areas.map((area) => (
                  <li key={area.path}>
                    <code>{area.path}</code> - pinned {area.sha.slice(0, 8)}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="field-hint">
                No narrowly relevant source excerpt verified.
              </p>
            )}
            <dl className="detail-list">
              <div>
                <dt>Difficulty estimate</dt>
                <dd>
                  {a.difficulty === null ? "Unknown" : `${a.difficulty}/10`}
                  {a.above_difficulty_threshold && " · above your target"}
                </dd>
              </div>
            </dl>
            <p className="field-hint">{a.difficulty_basis}</p>
            {a.skill_matches.length ? (
              <ul className="simple-list">
                {a.skill_matches.map((match) => (
                  <li key={match.skill}>
                    <strong>{match.skill}</strong> · {match.basis}
                  </li>
                ))}
              </ul>
            ) : (
              <p>
                No explicit skill mention was matched in the selected issue
                evidence.
              </p>
            )}
          </section>
          <section className="inspector-section">
            <h3>Related pull requests</h3>
            {a.related_prs.length ? (
              <ul className="related-list">
                {a.related_prs.map((pr) => (
                  <li key={pr.number}>
                    <SourceLink href={pr.url}>
                      #{pr.number} {pr.title}
                    </SourceLink>
                    <small>
                      {pr.merged ? "Merged" : pr.state}
                      {pr.draft ? " · draft" : ""} ·{" "}
                      {pr.relation.replaceAll("_", " ")}
                    </small>
                    {pr.relation === "keyword_only" && (
                      <p>
                        Possible relationship only; not a confirmed competing
                        fix.
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p>
                No related PR was found in the bounded checks. Unlinked work may
                still exist.
              </p>
            )}
          </section>
          {a.claims.length > 0 && (
            <section className="inspector-section">
              <h3>Observed claims</h3>
              <ul className="simple-list">
                {a.claims.map((claim, i) => (
                  <li key={i}>
                    {text(claim.actor)} ·{" "}
                    {claim.active ? "Unreleased claim" : "Claim released"} ·
                    comment {String(claim.comment_id ?? "unknown")}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section className="inspector-section">
            <h3>Optional AI interpretation</h3>
            {ai.status === "ok" ? (
              <>
                <p>{text(analysis.summary)}</p>
                <p className="field-hint">
                  {text(ai.model)} · shared batch interpretation, not an
                  eligibility decision.
                </p>
              </>
            ) : (
              <p className="field-hint">
                {text(ai.reason, "No model interpretation was used.")}{" "}
                Deterministic evidence remains the basis of this report.
              </p>
            )}
          </section>
        </TabsContent>
        <TabsContent value="policy">
          <section className="inspector-section">
            <h3>Contribution requirements</h3>
            <p className="field-hint">
              No agreements were signed, issues claimed or approvals granted by
              this application.
            </p>
            <ul className="policy-list">
              {a.policies.map((policy, index) => (
                <li key={`${policy.rule}-${index}`}>
                  <div>
                    <strong>
                      {policy.rule === "ai"
                        ? "AI contributions"
                        : policy.rule.toUpperCase()}
                    </strong>
                    <span className={`policy-status policy-${policy.status}`}>
                      {policy.status.replaceAll("_", " ")}
                    </span>
                  </div>
                  <p>{policy.detail}</p>
                  {policy.evidence_ids.length > 0 && (
                    <button
                      className="text-button"
                      onClick={() => setTab("evidence")}
                    >
                      <FileText size={13} />
                      {policy.evidence_ids.length} cited source
                      {policy.evidence_ids.length === 1 ? "" : "s"}
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </section>
        </TabsContent>
        <TabsContent value="evidence">
          <section className="inspector-section">
            <h3>
              Fetched evidence{" "}
              <span className="muted">{sources.data?.length ?? 0}</span>
            </h3>
            <p className="field-hint">
              Timestamps and coverage describe the fetched snapshot. Source text
              is untrusted.
            </p>
            {sources.isPending && <Loading label="Loading evidence…" />}
            {sources.error && (
              <ErrorNotice
                error={sources.error}
                retry={() => void sources.refetch()}
              />
            )}
            <ul className="evidence-list">
              {sources.data?.map((source) => (
                <li key={source.id}>
                  <SourceLink href={source.source_url}>
                    {source.path ?? source.kind.replaceAll("_", " ")}
                  </SourceLink>
                  <div className="evidence-meta">
                    <span>Coverage: {source.coverage}</span>
                    <time dateTime={source.fetched_at}>
                      {dateLabel(source.fetched_at)}
                    </time>
                  </div>
                  <code className="evidence-id">{source.id}</code>
                  {source.sha && (
                    <small className="mono">
                      SHA {source.sha.slice(0, 12)}
                    </small>
                  )}
                  {source.excerpt && (
                    <details>
                      <summary>
                        Read excerpt
                        {source.excerpt_truncated ? " · truncated" : ""}
                      </summary>
                      <pre>{source.excerpt}</pre>
                    </details>
                  )}
                </li>
              ))}
            </ul>
          </section>
        </TabsContent>
        <TabsContent value="community">
          <section className="inspector-section">
            <h3>Community observations</h3>
            <p className="field-hint">
              {numeric(community.window_days) ?? "Unknown"}-day window ·{" "}
              {numeric(community.sampled_prs) ?? "Unknown"} PRs and{" "}
              {numeric(community.sampled_issues) ?? "Unknown"} issues sampled.
            </p>
            <dl className="community-list">
              <div>
                <dt>Maintainer proxy response</dt>
                <dd>
                  {numeric(
                    community.median_maintainer_proxy_response_hours,
                  )?.toFixed(1) ?? "Unknown"}
                  {numeric(community.median_maintainer_proxy_response_hours) !==
                    null && " h"}
                  <small>
                    {responseSamples ?? "Unknown"} reply samples /{" "}
                    {numeric(community.response_checked_issues) ?? "Unknown"}{" "}
                    checked issues
                  </small>
                </dd>
              </div>
              <div>
                <dt>External merged / closed</dt>
                <dd>
                  {ratio === null ? "Unknown" : `${Math.round(ratio * 100)}%`}
                  <small>
                    {numeric(community.external_merged) ?? "Unknown"} merged /{" "}
                    {numeric(community.external_closed_denominator) ??
                      "Unknown"}{" "}
                    external closed PRs
                  </small>
                </dd>
              </div>
              <div>
                <dt>Median merge wait</dt>
                <dd>
                  {numeric(community.median_merge_wait_days)?.toFixed(1) ??
                    "Unknown"}
                  {numeric(community.median_merge_wait_days) !== null &&
                    " days"}
                  <small>
                    {numeric(community.merge_wait_samples) ?? "Unknown"} merge
                    samples
                  </small>
                </dd>
              </div>
              <div>
                <dt>Unanswered in sample</dt>
                <dd>
                  {numeric(community.unanswered_in_checked_sample) ?? "Unknown"}
                  <small>
                    Among{" "}
                    {numeric(community.response_checked_issues) ?? "Unknown"}{" "}
                    checked issues
                  </small>
                </dd>
              </div>
              <div>
                <dt>Stale open PRs</dt>
                <dd>
                  {numeric(community.stale_open_in_sample) ?? "Unknown"}
                  <small>
                    Of{" "}
                    {numeric(community.open_pr_sample_denominator) ?? "Unknown"}{" "}
                    sampled open PRs
                  </small>
                </dd>
              </div>
              <div>
                <dt>Last push</dt>
                <dd>{dateLabel(community.last_push)}</dd>
              </div>
              <div>
                <dt>Last release</dt>
                <dd>{dateLabel(community.last_release)}</dd>
              </div>
            </dl>
            <p className="field-hint">
              Coverage: {text(community.coverage)}. Author association is a
              maintainer proxy. Missing observations are unknown, never zero.
            </p>
            {Array.isArray(community.caveats) && (
              <ul className="simple-list">
                {community.caveats.map((c, i) => (
                  <li key={i}>{text(c)}</li>
                ))}
              </ul>
            )}
          </section>
        </TabsContent>
      </Tabs>
    </aside>
  );
}
