/* Read-only visual QA against the already persisted live investigation. No new jobs/inference. */
import { spawn } from "node:child_process";
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const root = path.resolve(web, "../..");
process.env.PLAYWRIGHT_BROWSERS_PATH ??= path.join(root, ".playwright");
const { chromium } = await import("@playwright/test");
const children = [];
let browser;
async function ready(url) {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) {
    try {
      if ((await fetch(url, { signal: AbortSignal.timeout(1000) })).ok) return;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error("Local visual-QA server unavailable");
}
function launch(executable, args, cwd, env = {}) {
  const child = spawn(executable, args, {
    cwd,
    env: { ...process.env, ...env },
    shell: false,
    windowsHide: true,
    stdio: ["ignore", "pipe", "pipe"],
  });
  children.push(child);
  child.stdout.on("data", (data) => process.stdout.write(data));
  child.stderr.on("data", (data) => process.stderr.write(data));
}
try {
  for (const url of ["http://127.0.0.1:8002/health", "http://127.0.0.1:3000"]) {
    let occupied = false;
    try {
      await fetch(url, { signal: AbortSignal.timeout(500) });
      occupied = true;
    } catch {}
    if (occupied)
      throw new Error(
        "Stop existing local servers explicitly before standalone visual QA",
      );
  }
  const live = JSON.parse(
    await fs.readFile(
      path.join(root, "docs/live-investigation-results.json"),
      "utf8",
    ),
  );
  assert.equal(live.status, "completed");
  launch(
    path.join(
      root,
      process.platform === "win32"
        ? ".venv/Scripts/python.exe"
        : ".venv/bin/python",
    ),
    [
      "-m",
      "uvicorn",
      "oss_agent.api:create_app",
      "--factory",
      "--host",
      "127.0.0.1",
      "--port",
      "8002",
      "--no-access-log",
    ],
    root,
  );
  await ready("http://127.0.0.1:8002/health");
  launch(
    process.execPath,
    ["node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1"],
    web,
    { OSS_API_ORIGIN: "http://127.0.0.1:8002", NEXT_TELEMETRY_DISABLED: "1" },
  );
  await ready("http://127.0.0.1:3000");
  browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.name));
  const screenshots = [];
  for (const width of [1440, 1024, 390, 360]) {
    await page.setViewportSize({ width, height: 1000 });
    await page.goto(`http://127.0.0.1:3000/?run=${live.run_id}`);
    await page
      .getByRole("heading", { name: "Investigation results" })
      .waitFor();
    await page
      .getByText(`View ${live.sse_events} progress events`, { exact: true })
      .waitFor();
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    );
    let target = path.join(
      root,
      `docs/screenshots/live-workspace-light-${width}.png`,
    );
    await page.screenshot({ path: target, fullPage: true });
    screenshots.push(path.relative(root, target));
    const issue = live.report.assessments[0];
    await page.getByRole("button", { name: issue.title, exact: true }).click();
    await page
      .getByRole("heading", { name: issue.title, exact: true })
      .waitFor();
    target = path.join(
      root,
      `docs/screenshots/live-inspector-light-${width}.png`,
    );
    await page.screenshot({ path: target, fullPage: true });
    screenshots.push(path.relative(root, target));
  }
  const response = await page.request.get(
    `http://127.0.0.1:3000/api/backend/runs/${live.run_id}/report`,
  );
  assert.equal(response.status(), 200);
  const report = await response.json();
  assert.equal(report.assessments.length, live.report.assessments.length);
  assert.equal(report.evidence.length, live.report.evidence.length);
  assert.deepEqual(errors, []);
  await fs.writeFile(
    path.join(root, "docs/live-browser-results.json"),
    JSON.stringify(
      {
        checked_at: new Date().toISOString(),
        run_id: live.run_id,
        http_status: response.status(),
        assessments: report.assessments.length,
        evidence_records: report.evidence.length,
        replayed_sse_events: live.sse_events,
        page_errors: errors,
        screenshots,
        external_operations: "None: only local reads of an existing report",
      },
      null,
      2,
    ),
  );
  console.log(
    JSON.stringify({
      real_report_http: response.status(),
      assessments: report.assessments.length,
      evidence_records: report.evidence.length,
      replayed_events: live.sse_events,
      page_errors: errors.length,
      screenshots: screenshots.length,
    }),
  );
} finally {
  if (browser) await browser.close();
  await Promise.all(
    children.map(
      (child) =>
        new Promise((resolve) => {
          if (child.exitCode !== null || child.signalCode !== null)
            return resolve();
          const timer = setTimeout(() => {
            if (child.exitCode === null && child.signalCode === null)
              child.kill("SIGKILL");
            resolve();
          }, 3000);
          child.once("exit", () => {
            clearTimeout(timer);
            resolve();
          });
          child.kill();
        }),
    ),
  );
}
