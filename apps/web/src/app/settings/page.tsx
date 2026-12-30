import { Suspense } from "react";
import { Connections } from "@/components/connections";
export default function Page() {
  return (
    <Suspense
      fallback={<div className="loading-state">Loading settings...</div>}
    >
      <Connections />
    </Suspense>
  );
}
