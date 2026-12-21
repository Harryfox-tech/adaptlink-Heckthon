"use client";
import { useRouter } from "next/navigation";
import { saveEnterpriseSettingsData } from "@/lib/api/client";
import { SettingsEditor, type OrganizationSettings } from "@/components/organization/settings-editor";

export function EnterpriseSettingsWorkbench({ initialData }: { initialData: OrganizationSettings }) {
  const router = useRouter();
  return <SettingsEditor initialData={initialData} role="enterprise" onSave={async input => {
    const result = await saveEnterpriseSettingsData(null, input);
    if (result.saved) router.refresh();
    return result;
  }} />;
}
