import styles from "./student-desktop.module.css";

// Layered iOS-style app icons inspired by Apple HIG & Ionicons 7.4.0 (MIT).
// See /student-desktop/THIRD_PARTY_NOTICES.txt.
const artwork = {
  courses: (
    <g fill="#fff">
      <path d="M48 94Q138 56 236 124V438Q144 370 48 408Z" />
      <path d="M464 94Q374 56 276 124V438Q368 370 464 408Z" opacity=".85" />
      <path d="M360 82V230L396 200L430 230V83Z" fill="currentColor" opacity=".76" />
    </g>
  ),
  report: (
    <>
      <rect x="99" y="57" width="314" height="398" rx="48" fill="#fff" />
      <rect x="170" y="33" width="172" height="70" rx="30" fill="#fff" stroke="currentColor" strokeWidth="15" />
      <g fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="25">
        <path d="M158 205L183 229L224 176M158 327L183 351L224 298"/>
        <path d="M277 204H352M277 326H352" opacity=".6"/>
      </g>
    </>
  ),
  publish: (
    <g stroke="#fff" strokeWidth="46" fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d="M157 168H115Q76 168 76 210V404Q76 446 118 446H394Q436 446 436 404V210Q436 168 395 168H355" opacity=".74"/>
      <path d="M256 311V48M159 143L256 48L353 143"/>
    </g>
  ),
  signals: (
    <>
      <path d="M66 355L192 217L279 295L444 112V428H66Z" fill="#fff" fillOpacity=".25" />
      <path d="M66 355L192 217L279 295L444 112M330 112H444V226" fill="none" stroke="#fff" strokeWidth="40" strokeLinecap="round" strokeLinejoin="round"/>
    </>
  ),
  settings: (
    <g fill="#fff">
      {Array.from({length:10}, (_,i) => <rect key={i} x="221" y="40" width="70" height="99" rx="20" transform={`rotate(${i*36} 256 256)`} />)}
      <circle cx="256" cy="256" r="171" />
      <circle cx="256" cy="256" r="112" fill="currentColor" />
      <circle cx="256" cy="256" r="70" stroke="#fff" strokeWidth="22" fill="none" />
    </g>
  ),
  overview: (
    <>
      <rect x="64" y="64" width="168" height="168" rx="44" fill="#fff" />
      <rect x="280" y="64" width="168" height="168" rx="44" fill="#fff" fillOpacity=".72" />
      <rect x="64" y="280" width="168" height="168" rx="44" fill="#fff" fillOpacity=".72" />
      <rect x="280" y="280" width="168" height="168" rx="44" fill="#fff" fillOpacity=".94" />
    </>
  ),
  ability: (
    <>
      <rect x="72" y="288" width="72" height="160" rx="28" fill="#fff" fillOpacity=".58" />
      <rect x="172" y="104" width="72" height="344" rx="28" fill="#fff" />
      <rect x="272" y="212" width="72" height="236" rx="28" fill="#fff" fillOpacity=".78" />
      <rect x="372" y="148" width="72" height="300" rx="28" fill="#fff" fillOpacity=".9" />
    </>
  ),
  card: (
    <>
      <rect x="92" y="48" width="328" height="416" rx="64" fill="#fff" fillOpacity=".26" />
      <path
        d="M356,56H156a56,56,0,0,0-56,56V400a56,56,0,0,0,56,56H356a56,56,0,0,0,56-56V112A56,56,0,0,0,356,56ZM204,104h104a16,16,0,0,1,0,32H204a16,16,0,0,1,0-32Z"
        fill="#fff"
        fillOpacity=".94"
      />
      <circle cx="256" cy="236" r="54" fill="currentColor" fillOpacity=".82" />
      <path
        d="M168,384c8-42,42-68,88-68s80,26,88,68a14,14,0,0,1-13.7,16.8H181.7A14,14,0,0,1,168,384Z"
        fill="currentColor"
        fillOpacity=".82"
      />
    </>
  ),
  growth: (
    <>
      <path
        d="M424,96C274,96,154,158,116,274c-18,55-12,116,18,154,54,28,128,22,190-18,76-48,122-136,122-278A36,36,0,0,0,424,96Z"
        fill="#fff"
        fillOpacity=".95"
      />
      <path
        d="M114,426c48-78,126-152,238-210"
        fill="none"
        stroke="currentColor"
        strokeWidth="28"
        strokeLinecap="round"
        strokeOpacity=".72"
      />
      <path
        d="M214,324l68-8M174,368l84-10"
        fill="none"
        stroke="currentColor"
        strokeWidth="20"
        strokeLinecap="round"
        strokeOpacity=".55"
      />
    </>
  ),
  interview: (
    <>
      <path
        d="M216,152c-84,0-152,58-152,130,0,32,14,62,38,85l-16,58a14,14,0,0,0,18,17l62-22a174,174,0,0,0,50,7c84,0,152-58,152-130S300,152,216,152Z"
        fill="#fff"
        fillOpacity=".62"
      />
      <path
        d="M296,88c-84,0-152,58-152,130s68,130,152,130a174,174,0,0,0,50-7l62,22a14,14,0,0,0,18-17l-16-58c24-23,38-53,38-85C448,146,380,88,296,88Z"
        fill="#fff"
      />
      <circle cx="242" cy="218" r="18" fill="currentColor" fillOpacity=".75" />
      <circle cx="296" cy="218" r="18" fill="currentColor" fillOpacity=".75" />
      <circle cx="350" cy="218" r="18" fill="currentColor" fillOpacity=".75" />
    </>
  ),
  lab: (
    <>
      <rect x="176" y="56" width="160" height="36" rx="18" fill="#fff" />
      <path
        d="M208,92v68a52,52,0,0,1-8,28L96,356a66,66,0,0,0,56,100H360a66,66,0,0,0,56-100L312,188a52,52,0,0,1-8-28V92Z"
        fill="#fff"
        fillOpacity=".34"
      />
      <path
        d="M148,296H364l42,68a48,48,0,0,1-41,73H147a48,48,0,0,1-41-73Z"
        fill="#fff"
        fillOpacity=".96"
      />
      <circle cx="222" cy="366" r="18" fill="currentColor" fillOpacity=".68" />
      <circle cx="288" cy="346" r="13" fill="currentColor" fillOpacity=".55" />
      <circle cx="268" cy="394" r="10" fill="currentColor" fillOpacity=".5" />
    </>
  ),
  history: (
    <>
      <circle cx="256" cy="256" r="196" fill="#1c1c1e" />
      <circle cx="256" cy="256" r="172" fill="#fff" />
      <line x1="256" y1="256" x2="256" y2="144" stroke="#1c1c1e" strokeWidth="26" strokeLinecap="round" />
      <line x1="256" y1="256" x2="342" y2="294" stroke="#1c1c1e" strokeWidth="22" strokeLinecap="round" />
      <line x1="256" y1="256" x2="188" y2="330" stroke="#ff3b30" strokeWidth="12" strokeLinecap="round" />
      <circle cx="256" cy="256" r="18" fill="#ff3b30" />
      <circle cx="256" cy="256" r="7" fill="#fff" />
    </>
  ),
  jobs: (
    <>
      <path
        d="M178,128V104a40,40,0,0,1,40-40h76a40,40,0,0,1,40,40v24"
        fill="none"
        stroke="#fff"
        strokeWidth="30"
        strokeLinecap="round"
        strokeOpacity=".88"
      />
      <rect x="64" y="132" width="384" height="304" rx="64" fill="#fff" fillOpacity=".88" />
      <path d="M64,196a64,64,0,0,1,64-64H384a64,64,0,0,1,64,64v52H64Z" fill="#fff" />
      <rect x="218" y="220" width="76" height="52" rx="18" fill="currentColor" fillOpacity=".85" />
    </>
  ),
  assistant: (
    <>
      <circle cx="256" cy="256" r="192" fill="#fff" fillOpacity=".18" />
      <path
        d="M210,336H158a80,80,0,0,1,0-160h52"
        fill="none"
        stroke="#fff"
        strokeWidth="44"
        strokeLinecap="round"
      />
      <path
        d="M302,176h52a80,80,0,0,1,0,160H302"
        fill="none"
        stroke="#fff"
        strokeWidth="44"
        strokeLinecap="round"
        strokeOpacity=".86"
      />
      <line x1="184" y1="256" x2="328" y2="256" stroke="#fff" strokeWidth="44" strokeLinecap="round" />
    </>
  ),
  applications: (
    <>
      <rect x="64" y="108" width="384" height="296" rx="56" fill="#fff" fillOpacity=".96" />
      <path
        d="M84,136,244,264a20,20,0,0,0,24,0L428,136"
        fill="none"
        stroke="currentColor"
        strokeWidth="30"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeOpacity=".78"
      />
    </>
  ),
  materials: (
    <>
      <path
        d="M96,92h94a36,36,0,0,1,27,12l24,28H416a48,48,0,0,1,48,48v24H48V140A48,48,0,0,1,96,92Z"
        fill="#fff"
        fillOpacity=".68"
      />
      <rect x="48" y="164" width="416" height="256" rx="52" fill="#fff" fillOpacity=".96" />
      <rect x="108" y="216" width="296" height="22" rx="11" fill="currentColor" fillOpacity=".24" />
    </>
  ),
};

export type StudentAppArt = keyof typeof artwork;

export function StudentAppIcon({ art }: { art: StudentAppArt }) {
  return (
    <span className={styles.icon} data-art={art} aria-hidden="true">
      <svg viewBox="0 0 512 512" fill="currentColor" focusable="false">
        {artwork[art]}
      </svg>
    </span>
  );
}
