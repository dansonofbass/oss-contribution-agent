"use client";
export function TagInput({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
}) {
  const tags = value
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
  return (
    <span className="tag-input">
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        maxLength={2400}
      />
      {tags.length ? (
        <span className="tag-list">
          {tags.map((tag, index) => (
            <button
              key={`${tag}-${index}`}
              type="button"
              aria-label={`Remove ${tag}`}
              onClick={() =>
                onChange(tags.filter((_, i) => i !== index).join(", "))
              }
            >
              {tag}
              <span aria-hidden="true"> ×</span>
            </button>
          ))}
        </span>
      ) : null}
    </span>
  );
}
