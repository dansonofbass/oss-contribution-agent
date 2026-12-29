"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, ChevronDown, Save, SlidersHorizontal } from "lucide-react";
import { api } from "@/lib/api";
import { defaultProfile, type Profile, type RunInput } from "@/lib/types";
import { TagInput } from "./tag-input";
import { ErrorNotice } from "./ui";

const commaFields = [
  ["task_types", "Preferred task types", "bug fix, tests, docs"],
  ["skills", "Skills", "Python, TypeScript, React"],
  ["frameworks", "Frameworks", "Node.js, FastAPI"],
  ["languages", "Languages", "Python, TypeScript"],
  ["interests", "Topics / interests", "payments, blockchain"],
  ["repositories", "Repositories", "owner/repository"],
  ["organizations", "Organizations", "Organization names"],
  ["labels", "Required issue labels", "good first issue"],
  ["licenses", "Allowed licenses", "MIT, Apache-2.0"],
  [
    "preferred_countries",
    "Preferred countries · advisory",
    "No location inference",
  ],
] as const;
const split = (value: string) =>
  value
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);

export function ProfileForm({ expanded = false }: { expanded?: boolean }) {
  const [profile, setProfile] = useState<Profile>(defaultProfile);
  const [fields, setFields] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      commaFields.map(([key]) => [key, defaultProfile[key].join(", ")]),
    ),
  );
  const [budget, setBudget] = useState(160);
  const [candidateLimit, setCandidateLimit] = useState(10);
  const [sampleSize, setSampleSize] = useState(3);
  const [useAI, setUseAI] = useState(false);
  const [notice, setNotice] = useState("");
  const query = useQueryClient();
  const router = useRouter();
  const settings = useQuery({ queryKey: ["settings"], queryFn: api.settings });
  const filters = useQuery({ queryKey: ["profiles"], queryFn: api.profiles });
  const model = query.getQueryData<string | null>(["preferred-model"]) ?? null;
  const save = useMutation({
    mutationFn: api.saveProfile,
    onSuccess: () => {
      void query.invalidateQueries({ queryKey: ["profiles"] });
      setNotice("Profile saved to this installation.");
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
    setProfile((current) => ({ ...current, [key]: value }));
  }
  function materialize(): Profile {
    const next = { ...profile };
    for (const [key] of commaFields) next[key] = split(fields[key]);
    return next;
  }
  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    const body: RunInput = {
      recheck_number: null,
      profile: materialize(),
      request_budget: budget,
      candidate_limit: candidateLimit,
      repository_limit: 3,
      pages: 1,
      window_days: 90,
      sample_size: sampleSize,
      use_ai: useAI && !!settings.data?.allow_online_public_code,
      public_data_consent: useAI && !!settings.data?.allow_online_public_code,
      model,
      max_llm_calls: 2,
      weights: [35, 25, 25, 15],
      fit_weights: [25, 25, 20, 15, 15],
    };
    start.mutate(body);
  }
  return (
    <form className="profile-form" onSubmit={submit}>
      <div className="search-row">
        <div className="search-field">
          <label htmlFor="search-request">
            What would you like to investigate?
          </label>
          <input
            id="search-request"
            required
            maxLength={500}
            value={profile.request}
            onChange={(event) => update("request", event.target.value)}
            placeholder="A task, language or area of interest"
          />
        </div>
        <button
          className="button primary start-button"
          disabled={start.isPending}
          type="submit"
        >
          {start.isPending ? "Starting…" : "Investigate"}
          <ArrowRight size={16} />
        </button>
      </div>
      <details className="profile-details" open={expanded || undefined}>
        <summary>
          <SlidersHorizontal size={15} />
          <span>Developer profile & advanced filters</span>
          <span className="filter-summary">
            Target ≤ {profile.max_difficulty}/10{" "}
            <span aria-hidden="true">·</span>{" "}
            {profile.languages.join(", ") || profile.language}
          </span>
          <ChevronDown size={14} />
        </summary>
        <div className="profile-body">
          <div className="profile-actions">
            <div>
              <h2>Your contribution brief</h2>
              <p>
                Comma-separated values. Filters narrow discovery; evidence
                determines eligibility.
              </p>
            </div>
            {!!filters.data?.length && (
              <label className="load-filter">
                Load saved profile
                <select
                  defaultValue=""
                  onChange={(event) => {
                    const saved = filters.data?.find(
                      (row) => row.id === event.target.value,
                    );
                    if (saved) {
                      setProfile(saved.profile);
                      setFields(
                        Object.fromEntries(
                          commaFields.map(([key]) => [
                            key,
                            saved.profile[key].join(", "),
                          ]),
                        ),
                      );
                      setNotice("Saved profile loaded.");
                    }
                  }}
                >
                  <option value="" disabled>
                    Choose a saved profile
                  </option>
                  {filters.data.map((row) => (
                    <option key={row.id} value={row.id}>
                      {row.profile.request} · {row.profile.languages.join(", ")}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <fieldset>
            <legend>Skills & search scope</legend>
            <div className="form-grid">
              {commaFields.map(([key, label, placeholder]) => (
                <label key={key}>
                  {label}
                  <TagInput
                    value={fields[key]}
                    placeholder={placeholder}
                    onChange={(value) =>
                      setFields((current) => ({ ...current, [key]: value }))
                    }
                  />
                </label>
              ))}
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
                  <option value="manual">Manual contribution</option>
                  <option value="allowed_only">
                    Require explicit AI permission
                  </option>
                </select>
              </label>
              {split(fields.languages)
                .slice(0, 10)
                .map((language) => (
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
              <label>
                Experience
                <select
                  value={profile.experience}
                  onChange={(event) =>
                    update(
                      "experience",
                      event.target.value as Profile["experience"],
                    )
                  }
                >
                  <option value="newcomer">Newcomer</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="experienced">Experienced</option>
                </select>
              </label>
            </div>
          </fieldset>
          <fieldset>
            <legend>Activity & effort</legend>
            <div className="form-grid">
              <label>
                Target difficulty · out of 10
                <input
                  type="number"
                  min={1}
                  max={10}
                  required
                  value={profile.max_difficulty}
                  onChange={(event) =>
                    update("max_difficulty", Number(event.target.value))
                  }
                />
              </label>
              <label>
                Minimum repository stars
                <input
                  type="number"
                  min={0}
                  max={10000000}
                  required
                  value={profile.min_stars}
                  onChange={(event) =>
                    update("min_stars", Number(event.target.value))
                  }
                />
              </label>
              <label>
                Maximum stars · optional
                <input
                  type="number"
                  min={profile.min_stars}
                  max={10000000}
                  value={profile.max_stars ?? ""}
                  onChange={(event) =>
                    update(
                      "max_stars",
                      event.target.value ? Number(event.target.value) : null,
                    )
                  }
                />
              </label>
              <label>
                Updated since · optional
                <input
                  type="date"
                  value={profile.updated_since ?? ""}
                  onChange={(event) =>
                    update("updated_since", event.target.value || null)
                  }
                />
              </label>
              <label>
                Candidate investigation limit
                <input
                  type="number"
                  min={1}
                  max={10}
                  required
                  value={candidateLimit}
                  onChange={(event) =>
                    setCandidateLimit(Number(event.target.value))
                  }
                />
              </label>
              <label>
                GitHub read budget
                <input
                  type="number"
                  min={5}
                  max={500}
                  required
                  value={budget}
                  onChange={(event) => setBudget(Number(event.target.value))}
                />
              </label>
              <label>
                Community sample size
                <input
                  type="number"
                  min={1}
                  max={30}
                  required
                  value={sampleSize}
                  onChange={(event) =>
                    setSampleSize(Number(event.target.value))
                  }
                />
              </label>
            </div>
            <p className="field-hint">
              One search page per query; 90-day community window. Unknown
              difficulty stays unknown. A target is not a verified effort
              estimate.
            </p>
          </fieldset>
          <fieldset>
            <legend>Contribution constraints</legend>
            <div className="checkbox-grid">
              {(
                [
                  ["allow_forks", "Include forks"],
                  ["allow_cla", "Consider repositories requiring a CLA"],
                  ["allow_dco", "Consider repositories requiring DCO sign-off"],
                  ["require_tests", "Require a discoverable test location"],
                ] as const
              ).map(([key, label]) => (
                <label className="check-label" key={key}>
                  <input
                    type="checkbox"
                    checked={profile[key]}
                    onChange={(event) => update(key, event.target.checked)}
                  />
                  {label}
                </label>
              ))}
            </div>
            <p className="field-hint">
              Considering a CLA or DCO does not sign an agreement, make a claim,
              or grant approval.
            </p>
          </fieldset>
          <div className="ai-consent">
            <label className="check-label">
              <input
                type="checkbox"
                disabled={!settings.data?.allow_online_public_code}
                checked={useAI && !!settings.data?.allow_online_public_code}
                onChange={(event) => setUseAI(event.target.checked)}
              />
              I consent to optional free-model analysis of selected public
              evidence for this run.
            </label>
            <p className="field-hint">
              {settings.data?.allow_online_public_code ? (
                "Only a catalog-verified zero-priced model is eligible. Structured generation may fail; deterministic evidence remains available."
              ) : (
                <>
                  Online public-data analysis is off. Enable installation
                  consent in <Link href="/settings">Connections</Link> first.
                </>
              )}
            </p>
          </div>
          <div className="form-footer">
            <button
              type="button"
              className="button"
              disabled={save.isPending}
              onClick={(event) => {
                if (event.currentTarget.form?.reportValidity())
                  save.mutate(materialize());
              }}
            >
              <Save size={15} />
              {save.isPending ? "Saving…" : "Save profile"}
            </button>
            <span className="field-hint">
              Local filters only. No GitHub write actions.
            </span>
          </div>
        </div>
      </details>
      {start.error && <ErrorNotice error={start.error} />}{" "}
      {save.error && <ErrorNotice error={save.error} />}
      {notice && (
        <p className="inline-status" role="status">
          {notice}
        </p>
      )}
    </form>
  );
}
