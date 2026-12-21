import { Suspense } from "react";
import { DesktopMetrics, LoadingMetrics } from "@/components/organization/desktop-metrics";

export default function Dashboard() {
  return <Suspense fallback={<LoadingMetrics />}>
    <DesktopMetrics role="enterprise" />
  </Suspense>;
}
