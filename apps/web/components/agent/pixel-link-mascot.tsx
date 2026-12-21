import styles from "./pixel-link-mascot.module.css";

const sprite = "/adaptlink-home-assets/linkzi.svg";

export type MascotMood = "idle" | "listening" | "thinking" | "working" | "waiting" | "success" | "error";

export function PixelLinkMascot({ mood = "idle", size = 64, className = "" }: { mood?: MascotMood; size?: number; className?: string }) {
  return (
    <svg
      className={`${styles.mascot} ${styles[mood]} ${className}`}
      width={size}
      height={size}
      viewBox="0 0 40 40"
      shapeRendering="crispEdges"
      role="img"
      aria-label={`AdaptLink 像素吉祥物链仔，${({ idle: "待命", listening: "聆听", thinking: "思考", working: "执行", waiting: "等待", success: "完成", error: "遇到问题" } as const)[mood]}`}
    >
      <use className={styles.tail} href={`${sprite}#linkzi-tail`} />
      <use href={`${sprite}#linkzi-body`} />
      <use className={styles.eye} href={`${sprite}#linkzi-eye`} />
      {mood === "thinking" && <path fill="#FBCB72" d="M34 4h2v3h-2zM32 6h6v2h-6z" />}
      {mood === "waiting" && <path fill="#FBCB72" d="M33 3h2v2h-2zM36 5h2v2h-2z" />}
      {mood === "success" && <path fill="#FBCB72" d="M32 3h2v2h-2zM30 5h2v2h-2zM34 5h3v2h-3z" />}
      {mood === "error" && <path fill="#F58D85" d="M35 4h2v5h-2zM35 11h2v2h-2z" />}
    </svg>
  );
}
