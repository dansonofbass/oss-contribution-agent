"use client";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { dateLabel } from "@/lib/types";
import { EmptyState, ErrorNotice, Gate, Loading } from "./ui";

export function SavedIssues() {
  const query = useQueryClient();
  const saved = useQuery({ queryKey: ["saved"], queryFn: api.saved });
  const remove = useMutation({
    mutationFn: api.unsaveIssue,
    onSuccess: () => query.invalidateQueries({ queryKey: ["saved"] }),
  });
  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">YOUR REVIEW QUEUE</p>
          <h1>Saved issues</h1>
          <p>
            Local bookmarks preserve the investigation context. Saving does not
            claim an issue.
          </p>
        </div>
      </div>
      {saved.isPending && <Loading label="Loading saved issues…" />}
      {saved.error && (
        <ErrorNotice error={saved.error} retry={() => void saved.refetch()} />
      )}{" "}
      {remove.error && <ErrorNotice error={remove.error} />}
      {saved.data?.length === 0 && (
        <EmptyState icon={Bookmark} title="Keep useful leads close">
          <p>
            Save an issue from a completed report to return to its evidence and
            approval requirements.
          </p>
          <Link className="button" href="/">
            Browse investigations
          </Link>
        </EmptyState>
      )}
      <div className="saved-list">
        {saved.data?.map(({ assessment: a, run_id, saved_at }) => (
          <article className="saved-row" key={a.issue_id}>
            <div>
              <p className="eyebrow">
                {a.repository} <span className="mono">#{a.number}</span>
              </p>
              <Link
                className="history-title"
                href={`/?run=${run_id}&issue=${a.issue_id}`}
              >
                {a.title}
              </Link>
              <div className="saved-row-meta">
                <Gate gate={a.gate} />
                <span className="field-hint">Saved {dateLabel(saved_at)}</span>
              </div>
            </div>
            <button
              className="icon-button"
              disabled={remove.isPending}
              aria-label={`Remove saved issue ${a.number}`}
              onClick={() => remove.mutate(a.issue_id)}
            >
              <Trash2 size={16} />
            </button>
          </article>
        ))}
      </div>
    </div>
  );
}
