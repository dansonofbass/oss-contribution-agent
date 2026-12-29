"use client";
export default function ErrorBoundary({ reset }: { reset: () => void }) {
  return (
    <section className="page-content">
      <h1>Workspace interrupted</h1>
      <p>The current view could not load. Existing reports are preserved.</p>
      <button className="button primary" onClick={reset}>
        Reload this view
      </button>
    </section>
  );
}
