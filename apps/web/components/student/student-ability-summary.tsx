import type { AbilityDimension } from "@/lib/types";

export function StudentAbilitySummary({
  abilities,
}: {
  abilities: AbilityDimension[];
}) {
  return (
    <div className="student-ability-list">
      {abilities.map((item) => (
        <div className="student-ability-item" key={item.key}>
          <div>
            <span>{item.label}</span>
            <strong>
              {item.score} <span className="text-xs font-normal">/ 100</span>
            </strong>
          </div>
          <div
            className="student-ability-track"
            role="meter"
            aria-label={item.label}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.max(0, Math.min(100, item.score))}
          >
            <span
              style={{ width: `${Math.max(0, Math.min(100, item.score))}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
