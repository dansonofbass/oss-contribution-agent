const aliases: Record<string, string> = {
  py: "Python",
  python: "Python",
  js: "JavaScript",
  ts: "TypeScript",
  typescript: "TypeScript",
  golang: "Go",
  go: "Go",
  node: "Node.js",
  nodejs: "Node.js",
  reactjs: "React",
  k8s: "Kubernetes",
  postgres: "PostgreSQL",
};
export function normalizedTags(value: string): string[] {
  return [
    ...new Set(
      value
        .split(",")
        .map((v) => v.trim())
        .filter(Boolean)
        .map((v) => aliases[v.toLowerCase()] ?? v),
    ),
  ];
}
