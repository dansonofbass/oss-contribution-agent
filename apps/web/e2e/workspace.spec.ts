import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs/promises";
import path from "node:path";

test.beforeAll(async () => {
  await fs.mkdir(path.resolve("../../docs/screenshots"), { recursive: true });
});

async function fixtureRun(page: import("@playwright/test").Page) {
  const response = await page.request.get("/api/backend/runs");
  expect(response.ok()).toBeTruthy();
  const runs = await response.json();
  return runs.find((run: { status: string }) => run.status === "completed")
    .id as string;
}

test("actual API report, evidence, keyboard tabs, bookmark persistence and history", async ({
  page,
}) => {
  const run = await fixtureRun(page);
  await page.goto(`/?run=${run}`);
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "Skip to workspace" }),
  ).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await expect(
    page.getByRole("heading", { name: "Investigation results" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Synthetic Python parser test bug" })
    .click();
  const inspector = page.getByRole("complementary", {
    name: "Issue evidence inspector",
  });
  await expect(
    inspector.getByText("Confirmed blockers", { exact: true }),
  ).toBeVisible();
  await expect(
    inspector.locator("li").filter({ hasText: /Competing draft PR/ }),
  ).toBeVisible();
  const policy = page.getByRole("tab", { name: "Policy", exact: true });
  await policy.focus();
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("tab", { name: "Evidence", exact: true }),
  ).toHaveAttribute("data-state", "active");
  await expect(
    inspector.getByText("Coverage: complete", { exact: true }).first(),
  ).toBeVisible();
  await page.screenshot({
    path: path.resolve(
      "../../docs/screenshots/fixture-evidence-light-1440.png",
    ),
    fullPage: true,
  });
  await page.getByRole("tab", { name: "Policy", exact: true }).click();
  await expect(
    inspector.getByRole("heading", { name: "Contribution requirements" }),
  ).toBeVisible();
  await page.screenshot({
    path: path.resolve("../../docs/screenshots/fixture-policy-light-1440.png"),
    fullPage: true,
  });
  await page.getByRole("tab", { name: "Community", exact: true }).click();
  await expect(
    inspector.getByRole("heading", { name: "Community observations" }),
  ).toBeVisible();
  await expect(
    inspector.getByText("External merged / closed", { exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: path.resolve(
      "../../docs/screenshots/fixture-community-light-1440.png",
    ),
    fullPage: true,
  });
  await page.getByRole("button", { name: "Save issue", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Saved", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Saved", exact: true }).click();
  await expect(
    page.getByRole("link", { name: "Synthetic Python parser test bug" }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("link", { name: "Synthetic Python parser test bug" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Search history", exact: true }).click();
  await expect(
    page.getByText("Synthetic browser fixture", { exact: true }),
  ).toBeVisible();
});

test("profile controls start a real local job and support pause, resume, cancel and feed reconnect", async ({
  page,
}) => {
  await page.goto("/profile");
  await page
    .getByLabel("What would you like to investigate?")
    .fill("Synthetic browser interaction");
  await page.getByLabel("Minimum repository stars").fill("0");
  await page.getByRole("button", { name: "Investigate", exact: true }).click();
  await expect(page).toHaveURL(/run=/);
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Resume", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Disconnect live feed" }).click();
  await page.getByRole("button", { name: "Reconnect live feed" }).click();
  await page.getByRole("button", { name: "Resume", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Cancel", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(
    page.getByText("cancelled", { exact: true }).first(),
  ).toBeVisible();
  const status = await page.request.get(
    `/api/backend/runs/${new URL(page.url()).searchParams.get("run")}`,
  );
  expect((await status.json()).status).toBe("cancelled");
});

test("BYOK uses transient password input, metadata-only testing and explicit consent", async ({
  page,
}) => {
  await page.goto("/settings");
  const section = page.locator("article.connection-row").filter({
    has: page.getByRole("heading", { name: "OpenRouter", exact: true }),
  });
  const key = "synthetic-browser-key-never-real";
  await section.getByLabel("Your credential").fill(key);
  await section.getByRole("button", { name: "Connect", exact: true }).click();
  await expect(section.getByText("Configured", { exact: true })).toBeVisible();
  await section.getByRole("button", { name: "Test connection" }).click();
  await expect(section.getByText(/Metadata endpoint reachable/)).toBeVisible();
  await expect(page.getByLabel("Free structured-output model")).toBeEnabled();
  const storage = await page.evaluate(() =>
    JSON.stringify({
      local: { ...localStorage },
      session: { ...sessionStorage },
    }),
  );
  expect(storage).not.toContain(key);
  const statuses = await page.request.get("/api/backend/providers/status");
  expect(await statuses.text()).not.toContain(key);
  await page
    .getByLabel("Allow selected public evidence to leave this installation")
    .check();
  await page
    .getByLabel("Allow selected public evidence to leave this installation")
    .uncheck();
  await section
    .getByRole("button", { name: "Disconnect", exact: true })
    .click();
  await expect(section.getByLabel("Your credential")).toHaveValue("");
});

test("empty, offline, validation and local-origin protections are actionable", async ({
  page,
}) => {
  await page.route("**/api/backend/runs", (route) =>
    route.fulfill({ json: [] }),
  );
  await page.goto("/");
  await expect(
    page.getByRole("heading", {
      name: "A good contribution starts with a clear brief",
    }),
  ).toBeVisible();
  await page.unroute("**/api/backend/runs");
  await page.screenshot({
    path: path.resolve("../../docs/screenshots/fixture-empty-light-1440.png"),
    fullPage: true,
  });
  await page.route("**/api/backend/runs", (route) =>
    route.fulfill({ status: 503, json: { error: "backend_offline" } }),
  );
  await page.reload();
  await expect(
    page.getByRole("alert").filter({ hasText: "Backend offline" }),
  ).toBeVisible();
  await page.screenshot({
    path: path.resolve("../../docs/screenshots/fixture-offline-light-1440.png"),
    fullPage: true,
  });
  const denied = await page.request.post("/api/backend/settings/consent", {
    headers: { Origin: "https://evil.test", "X-OSS-Agent": "local" },
    data: { allow_online_public_code: true },
  });
  expect(denied.status()).toBe(403);
  const invalid = await page.request.post("/api/backend/runs", {
    headers: { "X-OSS-Agent": "local" },
    data: { profile: { request: "" } },
  });
  expect(invalid.status()).toBe(422);
});

for (const width of [1440, 1024, 390, 360]) {
  test(`responsive evidence workspace and visual capture at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 1000 });
    const run = await fixtureRun(page);
    await page.goto(`/?run=${run}`);
    await expect(
      page.getByRole("heading", { name: "Investigation results" }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    const dir = path.resolve("../../docs/screenshots");
    await fs.mkdir(dir, { recursive: true });
    await page.screenshot({
      path: path.join(dir, `fixture-workspace-light-${width}.png`),
      fullPage: true,
    });
    await page
      .getByRole("button", { name: "Synthetic Python parser test bug" })
      .click();
    await expect(
      page.getByRole("heading", {
        name: "Synthetic Python parser test bug",
        exact: true,
      }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    const accessibility = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(accessibility.violations).toEqual([]);
    await page.screenshot({
      path: path.join(dir, `fixture-inspector-light-${width}.png`),
      fullPage: true,
    });
    await page.getByRole("button", { name: "Toggle color theme" }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    const darkAccessibility = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(darkAccessibility.violations).toEqual([]);
    await page.screenshot({
      path: path.join(dir, `fixture-inspector-dark-${width}.png`),
      fullPage: true,
    });
    if (width < 1280) {
      await page.getByRole("button", { name: "Back to results" }).click();
      await expect(
        page.getByRole("button", { name: "Synthetic Python parser test bug" }),
      ).toBeFocused();
    }
    await page.getByRole("link", { name: "Settings", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "Connections", exact: true }),
    ).toBeVisible();
    await expect(page.locator("article.connection-row")).toHaveCount(4);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: path.join(dir, `fixture-settings-dark-${width}.png`),
      fullPage: true,
    });
  });
}

test("saved profiles, report comparison and all supporting screens are accessible", async ({
  page,
}) => {
  await page.goto("/profile");
  await page
    .getByLabel("What would you like to investigate?")
    .fill("Synthetic saved FinTech profile");
  await page.getByLabel("Minimum repository stars").fill("0");
  await page.getByRole("button", { name: "Save profile", exact: true }).click();
  await expect(
    page.getByText("Profile saved to this installation."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Investigate", exact: true }).click();
  await expect(page).toHaveURL(/run=/);
  const selectedRun = new URL(page.url()).searchParams.get("run");
  await expect
    .poll(
      async () => {
        const response = await page.request.get(
          `/api/backend/runs/${selectedRun}`,
        );
        return (await response.json()).status;
      },
      { timeout: 20000 },
    )
    .toBe("completed");
  await expect(
    page.getByRole("heading", { name: "Investigation results" }),
  ).toBeVisible({ timeout: 20_000 });
  await page.getByRole("link", { name: "Search history", exact: true }).click();
  const boxes = page.locator('input[type="checkbox"]:enabled');
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await expect(
    page.getByRole("heading", { name: "Report comparison" }),
  ).toBeVisible();
  await expect(
    page.getByText("Synthetic saved FinTech profile", { exact: true }).last(),
  ).toBeVisible();
  const dir = path.resolve("../../docs/screenshots");
  await page.screenshot({
    path: path.join(dir, "fixture-history-comparison-1440.png"),
    fullPage: true,
  });
  for (const route of ["/profile", "/settings", "/saved"]) {
    await page.setViewportSize({ width: 360, height: 1000 });
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(results.violations).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: path.join(dir, `fixture-${route.slice(1)}-light-360.png`),
      fullPage: true,
    });
  }
});

test("loading state is visible before a delayed local API response", async ({
  page,
}) => {
  let release: () => void = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/backend/runs", async (route) => {
    await held;
    await route.fulfill({ json: [] });
  });
  await page.goto("/", { waitUntil: "domcontentloaded" });
  try {
    await expect(
      page.getByText("Loading investigation…", { exact: true }),
    ).toBeVisible();
    await page.screenshot({
      path: path.resolve(
        "../../docs/screenshots/fixture-loading-light-1440.png",
      ),
      fullPage: true,
    });
  } finally {
    release();
  }
  await expect(
    page.getByRole("heading", {
      name: "A good contribution starts with a clear brief",
    }),
  ).toBeVisible();
});

test("deferred GitHub App and three separately confirmed synthetic Model Lab cases", async ({
  page,
}) => {
  await page.goto("/settings");
  await expect(
    page.getByRole("button", { name: "Connect GitHub", exact: true }),
  ).toBeDisabled();
  await expect(page.getByText(/Not configured yet\. The owner/)).toBeVisible();
  const section = page.locator("article.connection-row").filter({
    has: page.getByRole("heading", { name: "OpenRouter", exact: true }),
  });
  await section.getByLabel("Your credential").fill("synthetic-lab-key");
  await section.getByRole("button", { name: "Connect", exact: true }).click();
  await section.getByRole("button", { name: "Test connection" }).click();
  await page
    .getByLabel("Free structured-output model")
    .selectOption("synthetic/model:free");
  await page
    .getByLabel("Allow selected public evidence to leave this installation")
    .check();
  for (const scenario of ["visible", "assigned_policy", "unknown_policy"]) {
    await page.getByLabel("Test case").selectOption(scenario);
    await page
      .getByLabel("I authorize exactly one free synthetic inference call")
      .check();
    await page
      .getByRole("button", { name: "Run selected test", exact: true })
      .click();
    await expect(page.locator("pre.lab-result")).toContainText(
      `"case": "${scenario}"`,
    );
    await expect(
      page.getByRole("heading", { name: "PASS", exact: true }),
    ).toBeVisible();
    await expect(
      page.getByLabel("I authorize exactly one free synthetic inference call"),
    ).not.toBeChecked();
  }
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: path.resolve("../../docs/screenshots/final-model-lab-1440.png"),
    fullPage: true,
  });
  await expect(
    page.getByRole("button", { name: "Run selected test", exact: true }),
  ).toBeDisabled();
});

test("production scripts use distinct per-request CSP nonces", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const one = await page.goto("/");
  const csp = one!.headers()["content-security-policy"];
  expect(csp).toContain("'nonce-");
  expect(csp.split("style-src")[0]).not.toContain("unsafe-inline");
  expect(csp).not.toContain("unsafe-eval");
  const two = await page.request.get("/");
  expect(two.headers()["content-security-policy"]).not.toBe(csp);
  await expect(
    page.getByRole("heading", { name: "Explore", exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});
