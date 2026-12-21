import {
  StudentIllustration,
  type StudentIllustrationKind,
} from "./student-illustration";
import type { ReactNode } from "react";

export function StudentPageHeader({
  title,
  description,
  image,
  children,
}: {
  title: string;
  description: string;
  image?: StudentIllustrationKind;
  children?: ReactNode;
}) {
  return (
    <header
      className={`student-page-header ${image ? "student-page-header-illustrated" : ""}`}
    >
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
        {children && <div className="student-header-actions">{children}</div>}
      </div>
      {image && (
        <div className="student-header-art">
          <StudentIllustration kind={image} />
        </div>
      )}
    </header>
  );
}
