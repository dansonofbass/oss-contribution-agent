"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Search, Save, SlidersHorizontal } from "lucide-react";
import { api } from "@/lib/api";
import { defaultProfile, type Profile, type RunInput } from "@/lib/types";
import { normalizedTags } from "@/lib/profile";
import { TagInput } from "./tag-input";
import { ErrorNotice } from "./ui";

const listFields = [
  ["languages", "Programming languages", "Python, Go, TypeScript"],
  ["frameworks", "Frameworks", "FastAPI, Django, React"],
  ["skills", "Tools and technical skills", "Pytest, Docker, PostgreSQL"],
  ["interests", "Areas of interest", "payments, infrastructure"],
  ["task_types", "Preferred task types", "bug fix, tests, docs"],
  ["repositories", "Repositories", "owner/repository"],
  ["organizations", "Organizations", "Organization names"],
  ["labels", "Required issue labels", "good first issue"],
  ["licenses", "Allowed licenses", "MIT, Apache-2.0"],
  [
    "preferred_countries",
    "Country preference - advisory",
    "No location inference",
  ],
] as const;
type ListKey = (typeof listFields)[number][0];

export function ProfileForm({ expanded = false }: { expanded?: boolean }) {
  const query = useQueryClient();
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>(
    () => query.getQueryData<Profile>(["active-profile"]) ?? defaultProfile,
  );
  const [fields, setFields] = useState<Record<ListKey, string>>(
    () =>
      Object.fromEntries(
        listFields.map(([key]) => [
          key,
          (query.getQueryData<Profile>(["active-profile"]) ?? defaultProfile)[
            key
          ].join(", "),
        ]),
      ) as Record<ListKey, string>,
  );
  const [budget, setBudget] = useState(160);
  const [limit, setLimit] = useState(10);
  const [sample, setSample] = useState(3);
  const [useAI, setUseAI] = useState(false);
  const [notice, setNotice] = useState("");
  const settings = useQuery({ queryKey: ["settings"], queryFn: api.settings });
  const runtime = useQuery({
    queryKey: ["runtime"],
    queryFn: api.runtime,
    retry: false,
  });
  const profiles = useQuery({ queryKey: ["profiles"], queryFn: api.profiles });
  const maxBudget = runtime.data?.mode === "hosted" ? 180 : 500;
  const maxSample = runtime.data?.mode === "hosted" ? 10 : 30;
  const save = useMutation({
    mutationFn: api.saveProfile,
    onSuccess: (_result, value) => {
      query.setQueryData(["active-profile"], value);
      void query.invalidateQueries({ queryKey: ["profiles"] });
      setNotice("Profile saved. It will be used when you return to Explore.");
    },
  });
  const start = useMutation({
    mutationFn: api.start,
    onSuccess: (run) => {
      void query.invalidateQueries({ queryKey: ["runs"] });
      router.push(`/?run=${run.id}`);
    },
  });
  function update<K extends keyof Profile>(key: K, value: Profile[K]) {
    setProfile((p) => ({ ...p, [key]: value }));
  }
  function materialize(): Profile {
    const next = { ...profile };
    for (const [key] of listFields) next[key] = normalizedTags(fields[key]);
    next.proficiency = Object.fromEntries(
      Object.entries(profile.proficiency).map(([key, value]) => [
        normalizedTags(key)[0] ?? key,
        value,
      ]),
    );
    return next;
  }
  function load(id: string) {
    const entry = profiles.data?.find((p) => p.id === id);
    if (!entry) return;
    setProfile(entry.profile);
    setFields(
      Object.fromEntries(
        listFields.map(([key]) => [key, entry.profile[key].join(", ")]),
      ) as Record<ListKey, string>,
    );
    query.setQueryData(["active-profile"], entry.profile);
    setNotice("Saved profile loaded.");
  }
  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    const next = materialize();
    if (
      (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") ===
      "save"
    ) {
      save.mutate(next);
      return;
    }
    query.setQueryData(["active-profile"], next);
    const body: RunInput = {
      profile: next,
      recheck_number: null,
      request_budget: budget,
      candidate_limit: limit,
      repository_limit: 3,
      pages: 1,
      window_days: 90,
      sample_size: sample,
      use_ai: useAI && !!settings.data?.allow_online_public_code,
      public_data_consent: useAI && !!settings.data?.allow_online_public_code,
      model: query.getQueryData<string | null>(["preferred-model"]) ?? null,
      max_llm_calls: 2,
      weights: [35, 25, 25, 15],
      fit_weights: [25, 25, 20, 15, 15],
    };
    start.mutate(body);
  }
  function tags(key: ListKey) {
    const row = listFields.find((r) => r[0] === key)!;
    return (
      <label key={key}>
        {row[1]}
        <TagInput
          label={row[1]}
          value={fields[key]}
          placeholder={row[2]}
          onChange={(value) => setFields((f) => ({ ...f, [key]: value }))}
        />
      </label>
    );
  }
  const busy = start.isPending || save.isPending;
  return (
    <form className="profile-form" onSubmit={submit}>
      <div className="search-row">
        <div className="search-field">
          <label htmlFor="search-request">Keywords and interests</label>
          <input
            id="search-request"
            aria-label="Keywords and interests"
            required
            maxLength={500}
            value={profile.request}
            onChange={(e) => update("request", e.target.value)}
            placeholder="e.g. small payment API fixes or test improvements"
          />
        </div>
        <button
          className="button primary"
          name="action"
          value={expanded ? "save" : "find"}
          type="submit"
          disabled={busy}
        >
          {expanded ? <Save size={15} /> : <Search size={15} />}
          {expanded
            ? save.isPending
              ? "Saving..."
              : "Save profile"
            : start.isPending
              ? "Starting search..."
              : "Find Issues"}
        </button>
      </div>
      {!expanded ? (
        <div className="quick-filters">
          {tags("languages")}
          <label>
            Maximum difficulty
            <select
              value={profile.max_difficulty}
              onChange={(e) => update("max_difficulty", Number(e.target.value))}
            >
              {Array.from({ length: 10 }, (_, i) => (
                <option key={i + 1} value={i + 1}>
                  {i + 1}/10 or less
                </option>
              ))}
            </select>
          </label>
          <label>
            Result limit
            <select
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
            >
              {[3, 5, 10].map((v) => (
                <option key={v} value={v}>
                  Up to {v}
                </option>
              ))}
            </select>
          </label>
        </div>
      ) : null}
      <details className="profile-details" open={expanded || undefined}>
        <summary>
          <SlidersHorizontal size={14} />
          <span>Advanced filters and developer profile</span>
          <span className="filter-summary">
            {normalizedTags(fields.skills).length || "No"} skills specified
          </span>
        </summary>
        <div className="profile-body">
          <div className="profile-actions">
            <div>
              <h2>
                {expanded ? "Your developer profile" : "Refine your search"}
              </h2>
              <p>
                Use comma-separated skills. Only evidence-backed matches count.
              </p>
            </div>
            {!!profiles.data?.length && (
              <label className="load-filter">
                Load saved profile
                <select defaultValue="" onChange={(e) => load(e.target.value)}>
                  <option value="" disabled>
                    Choose a saved profile
                  </option>
                  {profiles.data.map((p) => (
                    <option value={p.id} key={p.id}>
                      {p.profile.request}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <fieldset>
            <legend>Skills and experience</legend>
            <div className="form-grid">
              {expanded && tags("languages")}
              {tags("frameworks")}
              {tags("skills")}
              {tags("interests")}
              {tags("task_types")}
              <label>
                Professional experience
                <select
                  value={profile.experience}
                  onChange={(e) =>
                    update(
                      "experience",
                      e.target.value as Profile["experience"],
                    )
                  }
                >
                  <option value="newcomer">Beginner / newcomer</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="experienced">Experienced</option>
                </select>
              </label>
              <label>
                Years of experience - optional
                <input
                  type="number"
                  min={0}
                  max={60}
                  value={profile.years_experience ?? ""}
                  onChange={(e) =>
                    update(
                      "years_experience",
                      e.target.value ? Number(e.target.value) : null,
                    )
                  }
                />
              </label>
              {normalizedTags(fields.languages).map((language) => (
                <label key={language}>
                  {language} proficiency
                  <select
                    value={profile.proficiency[language] ?? ""}
                    onChange={(e) =>
                      update("proficiency", {
                        ...profile.proficiency,
                        [language]: e.target.value as
                          "beginner" | "intermediate" | "advanced",
                      })
                    }
                  >
                    <option value="" disabled>
                      Choose proficiency
                    </option>
                    <option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced</option>
                  </select>
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend>Repository scope and reputation</legend>
            <div className="form-grid">
              {tags("repositories")}
              {tags("organizations")}
              {tags("labels")}
              {tags("licenses")}
              <label>
                Minimum repository stars
                <input
                  type="number"
                  min={0}
                  max={10000000}
                  required
                  value={profile.min_stars}
                  onChange={(e) => update("min_stars", Number(e.target.value))}
                />
              </label>
              <label>
                Maximum stars - optional
                <input
                  type="number"
                  min={profile.min_stars}
                  max={10000000}
                  value={profile.max_stars ?? ""}
                  onChange={(e) =>
                    update(
                      "max_stars",
                      e.target.value ? Number(e.target.value) : null,
                    )
                  }
                />
              </label>
              <label>
                Active since - optional
                <input
                  type="date"
                  value={profile.updated_since ?? ""}
                  onChange={(e) =>
                    update("updated_since", e.target.value || null)
                  }
                />
              </label>
            </div>
          </fieldset>
          <fieldset>
            <legend>Effort and contribution preferences</legend>
            <div className="form-grid">
              {expanded && (
                <label>
                  Maximum difficulty
                  <input
                    type="number"
                    min={1}
                    max={10}
                    required
                    value={profile.max_difficulty}
                    onChange={(e) =>
                      update("max_difficulty", Number(e.target.value))
                    }
                  />
                </label>
              )}
              <label>
                Time budget in hours - optional
                <input
                  type="number"
                  min={1}
                  max={200}
                  value={profile.time_budget_hours ?? ""}
                  onChange={(e) =>
                    update(
                      "time_budget_hours",
                      e.target.value ? Number(e.target.value) : null,
                    )
                  }
                />
              </label>
              <label>
                AI contribution preference
                <select
                  value={profile.ai_policy_preference}
                  onChange={(e) =>
                    update(
                      "ai_policy_preference",
                      e.target.value as Profile["ai_policy_preference"],
                    )
                  }
                >
                  <option value="review">Review repository policy</option>
                  <option value="manual">Manual contributions</option>
                  <option value="allowed_only">
                    Explicit AI permission only
                  </option>
                </select>
              </label>
              {expanded && (
                <label>
                  Result limit
                  <select
                    value={limit}
                    onChange={(e) => setLimit(Number(e.target.value))}
                  >
                    {[3, 5, 10].map((v) => (
                      <option key={v} value={v}>
                        Up to {v}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
            <div className="checkbox-grid" style={{ marginTop: 16 }}>
              {(
                [
                  ["allow_forks", "Include forked repositories"],
                  ["allow_cla", "Consider repositories requiring a CLA"],
                  ["allow_dco", "Consider repositories requiring DCO sign-off"],
                  ["require_tests", "Require a discoverable test location"],
                ] as const
              ).map(([key, label]) => (
                <label key={key} className="check-label">
                  <input
                    type="checkbox"
                    checked={profile[key]}
                    onChange={(e) => update(key, e.target.checked)}
                  />
                  {label}
                </label>
              ))}
            </div>
            <p className="field-hint" style={{ marginTop: 10 }}>
              Considering an agreement never signs it or grants maintainer
              approval.
            </p>
          </fieldset>
          <details className="form-section" style={{ marginTop: 20 }}>
            <summary>Read budgets and additional preferences</summary>
            <div className="form-grid">
              <label>
                GitHub read budget
                <input
                  type="number"
                  min={5}
                  max={maxBudget}
                  value={budget}
                  required
                  onChange={(e) => setBudget(Number(e.target.value))}
                />
              </label>
              <label>
                Community sample size
                <input
                  type="number"
                  min={1}
                  max={maxSample}
                  value={sample}
                  required
                  onChange={(e) => setSample(Number(e.target.value))}
                />
              </label>
              {tags("preferred_countries")}
            </div>
            <p className="field-hint">
              One search page per query, a 90-day sample window. Hosted limits
              are enforced on the server.
            </p>
          </details>
          <div className="ai-consent">
            <label className="check-label">
              <input
                type="checkbox"
                disabled={!settings.data?.allow_online_public_code}
                checked={useAI && !!settings.data?.allow_online_public_code}
                onChange={(e) => setUseAI(e.target.checked)}
              />
              Use optional verified-free AI to interpret selected public
              evidence for this search
            </label>
            <p className="field-hint">
              {settings.data?.allow_online_public_code ? (
                "No paid fallback. The search still works if AI fails."
              ) : (
                <>
                  AI is off. Manage public-data consent in{" "}
                  <Link href="/settings#ai">Settings</Link>.
                </>
              )}
            </p>
          </div>
          <div className="form-actions">
            <button
              className="button"
              name="action"
              value={expanded ? "find" : "save"}
              type="submit"
              disabled={busy}
            >
              {expanded ? <Search size={14} /> : <Save size={14} />}
              {expanded
                ? start.isPending
                  ? "Starting search..."
                  : "Find Issues"
                : save.isPending
                  ? "Saving..."
                  : "Save profile"}
            </button>
            <span>No GitHub write actions.</span>
          </div>
        </div>
      </details>
      {notice && (
        <p className="inline-status profile-notice" role="status">
          {notice}
        </p>
      )}
      {(start.error || save.error || profiles.error) && (
        <ErrorNotice error={start.error || save.error || profiles.error} />
      )}
    </form>
  );
}
