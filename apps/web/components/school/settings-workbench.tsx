"use client";
import { useRouter } from "next/navigation";
import { saveSchoolSettingsData } from "@/lib/api/client";
import { SettingsEditor, type OrganizationSettings } from "@/components/organization/settings-editor";

export function SchoolSettingsWorkbench({ initialData }: { initialData: OrganizationSettings }) {
  const router = useRouter();
  return <SettingsEditor initialData={initialData} role="school" onSave={async input => {
    const result = await saveSchoolSettingsData(input);
    if (result.saved) router.refresh();
    return result;
  }} />;
}
