import Link from "next/link";
import { FileX, UserX } from "lucide-react";
export function RecordError({
  title,
  description,
  backHref,
  retryHref,
  people = false,
}: {
  title: string;
  description: string;
  backHref: string;
  retryHref?: string;
  people?: boolean;
}) {
  const Icon = people ? UserX : FileX;
  return (
    <section className="organization-section py-16 text-center">
      <Icon
        size={56}
        strokeWidth={1}
        className="mx-auto mb-5 text-muted-foreground"
        aria-hidden="true"
      />
      <h1>{title}</h1>
      <p className="mx-auto mt-3 mb-6 max-w-xl text-sm text-muted-foreground">
        {description}
      </p>
      <div className="flex flex-wrap justify-center gap-3">
        <Link className="organization-secondary" href={backHref}>
          返回列表
        </Link>
        {retryHref && (
          <Link className="organization-primary" href={retryHref}>
            重新读取
          </Link>
        )}
      </div>
    </section>
  );
}
