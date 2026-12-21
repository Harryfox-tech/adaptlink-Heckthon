export type OrganizationScene = "overview" | "jobs" | "people" | "inbox" | "review" | "courses" | "projects" | "partnerships" | "reports" | "settings" | "science";

/** Decorative transparent line art, using the same drawing language as the student workspace. */
export function OrganizationIllustration({ scene, role = "enterprise" }: { scene: OrganizationScene; role?: "enterprise" | "school" }) {
  const person = (x: number, color: string) => <g transform={`translate(${x} 0)`}>
    <circle cx="0" cy="75" r="19" fill="#fff8ee" />
    <path d="M-19 71q0-30 25-22l13 18-12-7-26 13" fill="#344e6b" />
    <path d="M-17 98q17-10 34 0l14 61h-62z" fill={color} />
    <path d="m-20 112-26 30-24-7m90-23 24 28 28-21M-12 160l-8 40m31-40 13 40m-48 1h16m24 0h18" />
  </g>;
  return <svg viewBox="0 0 400 240" fill="none" stroke="#344e6b" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    <ellipse cx="255" cy="122" rx="107" ry="85" fill="#dfe8fb" stroke="none" />
    <path d="M49 207h299" stroke="#c7d4e9" />
    {scene === "overview" && <>
      {person(268, role === "school" ? "#bdded5" : "#aebffa")}
      <path d="M71 149h245M93 150v57m201-57v57m-209-59-11-52h79l14 52z" fill="#fff" />
      <path d="M96 78h91V36H96z" fill="#fff" /><path d="M111 60h13m9-9h13m9-5h16M187 149h39" />
    </>}
    {scene === "jobs" && <>
      <path d="M84 49h145v153H84z" fill="#fff" /><path d="M109 75h96m-96 22h73m-73 22h91m-91 22h65" />
      <path d="M207 143h113v57H207z" fill="#bdded5" /><path d="M245 143v-16h38v16m-76 21h113m-62-6h14v12h-14z" />
    </>}
    {scene === "people" && <>
      {person(122, "#bdded5")}{person(273, "#aebffa")}
      <path d="M157 56h76v40h-23l-12 12V96h-41z" fill="#fff" /><path d="M171 74h48" />
    </>}
    {scene === "inbox" && <>
      <path d="M84 111h174v91H84z" fill="#c7d7fa" /><path d="m84 111 87 55 87-55m-174 91 61-58m113 58-61-58" />
      <path d="M104 49h134v99l-67 44-67-44z" fill="#fff" /><path d="M125 75h90m-90 22h67m-67 22h79" />
      <circle cx="297" cy="99" r="32" fill="#bdded5" /><path d="m282 99 10 11 21-25" stroke="#287468" strokeWidth="4" />
    </>}
    {scene === "review" && <>
      {person(113, "#bdded5")}{person(280, "#aebffa")}
      <path d="M62 160h276M91 160v47m226-47v47M164 142h66v17h-66z" fill="#fff" />
      <path d="M155 46h87v55h-28l-16 15v-15h-43z" fill="#fff" /><path d="M172 67h53m-53 16h34" />
    </>}
    {scene === "courses" && <>
      <path d="M68 78q51-21 111 3v111q-57-25-111-3z" fill="#fff" /><path d="M179 81q60-24 115-3v111q-57-24-115 3z" fill="#c7d7fa" />
      <path d="M88 99q34-8 68 2m-68 18q34-8 68 2m45-22q33-8 69-1m-69 23q33-8 69-1" />
      <path d="M252 50h53v30h-53z" fill="#bdded5" /><path d="m263 65 8 8 19-22" />
    </>}
    {scene === "projects" && <>
      <path d="M74 62h158v132H74z" fill="#fff" /><path d="M97 87h50v33H97zm0 50h50v33H97zm65-50h48v33h-48zm0 50h48v33h-48z" fill="#c7d7fa" />
      {person(285, "#bdded5")}<path d="m266 137-43-17" />
    </>}
    {scene === "partnerships" && <>
      <path d="M58 121h84v83H58zm26-23h32v23M262 99h77v105h-77z" fill="#fff" />
      <path d="M71 145h12m20 0h12m-44 22h12m20 0h12m160-43h12m20 0h12m-44 22h12m20 0h12" />
      <path d="M140 143q59-57 124 0" stroke="#315ee8" strokeDasharray="5 7" /><path d="m239 133 25 10-12-24" stroke="#315ee8" />
      <path d="M180 66h39v34h-39z" fill="#bdded5" /><path d="m189 84 7 6 13-15" />
    </>}
    {scene === "reports" && <>
      <path d="M83 55h155v148H83z" fill="#c7d7fa" /><path d="M108 35h150v149H108z" fill="#fff" />
      <path d="M130 62h99m-99 21h68M129 154h107m-96 0v-29h20v29m15 0v-51h20v51m15 0v-70h20v70" fill="#bdded5" />
      <path d="m273 158 16 16 29-35" stroke="#287468" strokeWidth="4" />
    </>}
    {scene === "settings" && <>
      <path d="M76 64h247v124H76z" fill="#fff" /><path d="M98 93h160m-160 33h160m-160 33h160" stroke="#b1c4e6" />
      <circle cx="157" cy="93" r="10" fill="#aebffa" /><circle cx="214" cy="126" r="10" fill="#bdded5" /><circle cx="133" cy="159" r="10" fill="#aebffa" />
      <path d="M282 89h18m-18 37h18m-18 33h18" />
    </>}
    {scene === "science" && <>
      <path d="M98 48h65m-52 0v63l-40 67q-12 25 17 25h87q27 0 15-25l-39-67V48" fill="#fff" />
      <path d="M94 153h76l28 42H75z" fill="#bdded5" /><circle cx="118" cy="171" r="4" /><circle cx="147" cy="187" r="5" />
      <path d="M228 65h94v126h-94z" fill="#fff" /><path d="M245 88h60m-60 20h41m-41 23h60m-47 43 9 9 19-26" />
    </>}
    <path d="M333 45v12m-6-6h12M54 173v8m-4-4h8" stroke="#7895ce" />
  </svg>;
}
