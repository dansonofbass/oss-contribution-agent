import type { Assessment } from "./types";

export interface ResultFilters {
  query: string;
  gate: string;
  language: string;
  difficulty: string;
}
export function filterAssessments(
  rows: Assessment[],
  filters: ResultFilters,
): Assessment[] {
  const q = filters.query.trim().toLowerCase();
  return rows.filter(
    (row) =>
      (!q ||
        [
          row.repository,
          row.title,
          row.problem,
          ...(row.labels ?? []),
          ...row.skill_matches.map((s) => s.skill),
        ]
          .join(" ")
          .toLowerCase()
          .includes(q)) &&
      (!filters.gate || row.gate === filters.gate) &&
      (!filters.language || row.repository_language === filters.language) &&
      (!filters.difficulty ||
        (filters.difficulty === "unknown"
          ? row.difficulty === null
          : row.difficulty !== null &&
            row.difficulty <= Number(filters.difficulty))),
  );
}

export type SortKey =
  "title" | "repository" | "gate" | "fit" | "difficulty" | "updated";
const gates = { CANDIDATE: 0, NEEDS_APPROVAL: 1, NEEDS_REVIEW: 2, BLOCKED: 3 };
export function sortAssessments(
  rows: Assessment[],
  key: SortKey,
  descending: boolean,
): Assessment[] {
  function value(row: Assessment): string | number | null {
    if (key === "fit")
      return row.fit_score == null ? null : row.fit_score * row.fit_coverage;
    if (key === "difficulty") return row.difficulty;
    if (key === "updated")
      return row.updated_at ? Date.parse(row.updated_at) : null;
    if (key === "gate") return gates[row.gate];
    return row[key].toLowerCase();
  }
  return [...rows].sort((a, b) => {
    const left = value(a),
      right = value(b);
    if (left === null) return right === null ? a.issue_id - b.issue_id : 1;
    if (right === null) return -1;
    const result =
      typeof left === "string" && typeof right === "string"
        ? left.localeCompare(right)
        : Number(left) - Number(right);
    return (descending ? -result : result) || a.issue_id - b.issue_id;
  });
}
