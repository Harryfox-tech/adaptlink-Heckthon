import { Suspense } from "react";
import { EvidenceLab } from "@/components/simulator/evidence-lab";

export default function EvidenceLabPage() {
  return <Suspense fallback={null}><EvidenceLab /></Suspense>;
}
