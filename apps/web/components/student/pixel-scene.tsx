"use client";

import { useState } from "react";

export type CharacterAction =
  | "idle"
  | "typing"
  | "speaking"
  | "thinking"
  | "celebrate"
  | "listening";
const labels: Record<CharacterAction, string> = {
  idle: "准备好了",
  typing: "正在组织回答",
  speaking: "正在交流",
  thinking: "正在思考",
  celebrate: "练习完成",
  listening: "认真倾听",
};
const positions: Record<CharacterAction, string> = {
  idle: "0% 0%",
  typing: "50% 0%",
  speaking: "100% 0%",
  thinking: "0% 100%",
  celebrate: "50% 100%",
  listening: "100% 100%",
};

export function PixelScene({
  npcName = "剧情伙伴",
  playerAction = "idle",
  npcAction = "idle",
  message = "每一次选择，都是一次新的尝试。",
  compact = false,
}: {
  npcName?: string;
  playerAction?: CharacterAction;
  npcAction?: CharacterAction;
  message?: string;
  compact?: boolean;
}) {
  const [paused, setPaused] = useState(false);
  return (
    <section
      className={`pixel-scene ${compact ? "pixel-scene-compact" : ""} ${paused ? "pixel-paused" : ""}`}
      aria-label="剧情角色"
    >
      <div className="pixel-scene-caption">
        <span>一起进入情境</span>
        <button
          type="button"
          onClick={() => setPaused(!paused)}
          aria-pressed={paused}
        >
          {paused ? "开启动画" : "暂停动画"}
        </button>
      </div>
      <div className="pixel-stage">
        <div className="pixel-actor">
          <div
            aria-hidden="true"
            className={`pixel-sprite pixel-${npcAction}`}
            style={{
              backgroundImage: "url('/images/student/npc-sprites.png')",
              backgroundPosition: positions[npcAction],
            }}
          />
          <strong>{npcName}</strong>
          <span>{labels[npcAction]}</span>
        </div>
        <p className="pixel-scene-message">{message}</p>
        <div className="pixel-actor">
          <div
            aria-hidden="true"
            className={`pixel-sprite pixel-${playerAction}`}
            style={{
              backgroundImage: "url('/images/student/player-sprites.png')",
              backgroundPosition: positions[playerAction],
            }}
          />
          <strong>你</strong>
          <span>{labels[playerAction]}</span>
        </div>
      </div>
    </section>
  );
}
