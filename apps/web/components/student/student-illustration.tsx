export type StudentIllustrationKind =
  | "learning"
  | "profile"
  | "growth"
  | "career"
  | "history"
  | "recommendations"
  | "applications"
  | "assistant";

/** Transparent, intentionally quiet line drawings; decorative, never a source of data. */
export function StudentIllustration({
  kind,
  className,
}: {
  kind: StudentIllustrationKind;
  className?: string;
}) {
  const person = (
    <g>
      <circle cx="270" cy="72" r="23" fill="#fff8ee" />
      <path d="M248 68q-3-34 27-23 22-2 19 29l-13-17-32 13" fill="#28405a" />
      <path d="M252 98q20-10 36 0l17 64h-69z" fill="#aebffa" />
      <path d="m246 115-24 33-35-11m98-22 27 32 21-22M252 164l-7 39m35-39 13 39m-62 1h23m31 0h24" />
    </g>
  );
  return (
    <svg
      className={className}
      viewBox="0 0 400 240"
      fill="none"
      aria-hidden="true"
      focusable="false"
      stroke="#344e6b"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M54 208h294" stroke="#c7d4e9" />
      <circle cx="289" cy="112" r="91" fill="#e0e9fb" stroke="none" />
      {kind === "learning" && (
        <>
          <path d="M74 150h217M96 151v56m175-56v56" />
          {person}
          <path d="m98 149-13-54h82l14 54z" fill="#f8fbff" />
          <path d="M134 120h1m45 29h38" />
          <path d="M62 129h18v21H62z" fill="#c6e7df" />
        </>
      )}
      {kind === "profile" && (
        <>
          <path d="M75 65h60l17 17h109v109H75z" fill="#c6d5fb" />
          <path d="M95 47h142v126H95z" fill="#fff" />
          <circle cx="125" cy="84" r="14" fill="#c6e7df" />
          <path d="M151 77h60m-60 14h37m-92 28h109m-109 17h86" />
          <path d="m74 111 30 81h159l-22-81z" fill="#c6d5fb" />
          <path d="m284 155 13 14 30-37" stroke="#328975" strokeWidth="5" />
        </>
      )}
      {kind === "growth" && (
        <>
          {person}
          <circle cx="112" cy="80" r="22" fill="#fff8ee" />
          <path d="M89 74q4-35 34-16l10 20-23-13z" fill="#344e6b" />
          <path d="M91 110q20-11 42 0l17 65H77z" fill="#b9ded4" />
          <path d="m132 121 40 27 31-13M91 124l-24 30m31 22-9 29m37-29 13 29" />
          <path d="M159 178h32v29h-32zm36-24h32v53h-32z" fill="#fff" />
          <path d="m166 79 17-14 17 14m-17-13v42" stroke="#6583d4" />
        </>
      )}
      {kind === "career" && (
        <>
          {person}
          <path d="M72 161h267M97 161v46m219-46v46" />
          <circle cx="111" cy="74" r="23" fill="#fff8ee" />
          <path d="M86 72q0-30 27-27l22 25m-47 3h19m5 0h20" />
          <path d="M94 100h36l18 60H78z" fill="#b9ded4" />
          <path d="m130 119 29 26 32-11M99 162v43m24-43 9 43" />
          <path d="M177 141h47v18h-47z" fill="#fff" />
        </>
      )}
      {kind === "history" && (
        <>
          <path d="M100 48h145v153H100z" fill="#fff" />
          <path d="M90 67h19m-19 27h19m-19 27h19m-19 27h19m-19 27h19M132 78h83m-83 23h64m-64 23h79" />
          <circle cx="261" cy="157" r="45" fill="#c6e7df" />
          <path d="M261 130v28l20 12m-133-19 9 9 18-22" />
        </>
      )}
      {kind === "recommendations" && (
        <>
          <path d="M76 66h149v120H76z" fill="#fff" />
          <path d="M94 93h96m-96 22h75m-75 22h49" />
          <circle cx="239" cy="111" r="47" fill="#d8e4ff" />
          <circle cx="239" cy="111" r="30" fill="#fff" />
          <path d="m271 146 44 44" strokeWidth="13" stroke="#7593dc" />
          <path d="m224 111 11 11 20-24" stroke="#328975" />
        </>
      )}
      {kind === "applications" && (
        <>
          <path d="M86 110h160v92H86z" fill="#c7d7fa" />
          <path d="m86 110 80 57 80-57m-160 92 54-58m106 58-55-58" />
          <path d="M104 58h124v94l-62 43-62-43z" fill="#fff" />
          <path d="M125 83h79m-79 20h63m-63 20h73" />
          <path d="m259 79 86-32-28 86-20-35z" fill="#b9ded4" />
          <path d="m297 98 48-51m-79 89q-12 39-47 32" strokeDasharray="5 8" />
        </>
      )}
      {kind === "assistant" && (
        <>
          {person}
          <path d="M60 48h156v88h-77l-30 22v-22H60z" fill="#fff" />
          <path d="M85 74h101m-101 21h72" />
          <circle cx="86" cy="116" r="3" fill="#6583d4" />
          <circle cx="103" cy="116" r="3" fill="#6583d4" />
          <circle cx="120" cy="116" r="3" fill="#6583d4" />
        </>
      )}
      <path d="M326 57v12m-6-6h12M58 179v8m-4-4h8" stroke="#7895ce" />
    </svg>
  );
}
