import * as React from "react";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

export function FormField({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: React.ReactNode;
  children: React.ReactNode;
}) {
  const fieldId = React.useId();
  return (
    <div className="space-y-1.5">
      <label htmlFor={fieldId} className="text-sm font-medium text-white/85">{label}</label>
      {React.isValidElement<{ id?: string; "aria-describedby"?: string }>(children)
        ? React.cloneElement(children, { id: fieldId, "aria-describedby": hint ? `${fieldId}-hint` : undefined })
        : children}
      {hint ? <p id={`${fieldId}-hint`} className="text-xs leading-relaxed text-white/65">{hint}</p> : null}
    </div>
  );
}

export function AuthInput(props: React.ComponentProps<typeof Input>) {
  return <Input {...props} />;
}

export function AuthTextarea(props: React.ComponentProps<typeof Textarea>) {
  return <Textarea {...props} />;
}
