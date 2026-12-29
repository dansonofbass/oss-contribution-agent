import { spawn, type ChildProcess } from "node:child_process";
import path from "node:path";

export default async function setup() {
  const root = path.resolve(__dirname, "../../..");
  const web = path.join(root, "apps/web");
  const children: ChildProcess[] = [];
  const stop = async () => {
    for (const child of children) {
      if (child.exitCode === null) child.kill();
    }
    await Promise.all(
      children.map(
        (child) =>
          new Promise<void>((resolve) => {
            if (child.exitCode !== null) return resolve();
            child.once("exit", () => resolve());
            setTimeout(() => {
              child.kill("SIGKILL");
              resolve();
            }, 3000).unref();
          }),
      ),
    );
  };
  async function ready(url: string) {
    const deadline = Date.now() + 120_000;
    while (Date.now() < deadline) {
      try {
        if ((await fetch(url, { signal: AbortSignal.timeout(1000) })).ok)
          return;
      } catch {
        /* Await only these owned test servers. */
      }
      await new Promise((resolve) => setTimeout(resolve, 300));
    }
    throw new Error("Owned browser-test server did not become ready");
  }
  function launch(
    executable: string,
    args: string[],
    cwd: string,
    overrides: Record<string, string> = {},
  ) {
    const child = spawn(executable, args, {
      cwd,
      env: { ...process.env, ...overrides },
      shell: false,
      windowsHide: true,
      stdio: ["ignore", "pipe", "pipe"],
    });
    children.push(child);
    child.stdout?.on("data", (data) => process.stdout.write(data));
    child.stderr?.on("data", (data) => process.stderr.write(data));
    return child;
  }
  try {
    for (const url of [
      "http://127.0.0.1:8001/health",
      "http://127.0.0.1:3000",
    ]) {
      let occupied = false;
      try {
        await fetch(url, { signal: AbortSignal.timeout(500) });
        occupied = true;
      } catch {
        /* No listening test server. */
      }
      if (occupied)
        throw new Error(
          "A browser-test port is already occupied; stop that server explicitly first.",
        );
    }
    const python = path.join(
      root,
      process.platform === "win32"
        ? ".venv/Scripts/python.exe"
        : ".venv/bin/python",
    );
    launch(python, ["-m", "scripts.browser_fixture_server"], root);
    await ready("http://127.0.0.1:8001/health");
    launch(
      process.execPath,
      ["node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1"],
      web,
      { OSS_API_ORIGIN: "http://127.0.0.1:8001", NEXT_TELEMETRY_DISABLED: "1" },
    );
    await ready("http://127.0.0.1:3000");
    return stop;
  } catch (error) {
    await stop();
    throw error;
  }
}
