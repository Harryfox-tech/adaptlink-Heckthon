import { notFound } from "next/navigation";
import { PixelLinkMascot, type MascotMood } from "@/components/agent";

const moods: { value: MascotMood; label: string }[] = [
  { value: "idle", label: "待命" }, { value: "listening", label: "聆听" },
  { value: "thinking", label: "思考" }, { value: "working", label: "执行" },
  { value: "waiting", label: "等待用户" }, { value: "success", label: "完成" },
  { value: "error", label: "遇到问题" },
];

export default function StyleGuidePage() {
  if (process.env.NODE_ENV === "production") notFound();
  return <main className="min-h-screen bg-[#eaf2f0] px-5 py-10 text-[#17364a] sm:px-10">
    <div className="mx-auto max-w-4xl">
      <p className="text-sm font-semibold">AdaptLink 组件样张</p>
      <h1 className="mt-2 text-4xl font-bold">链仔</h1>
      <p className="mt-2 max-w-xl">像素变色龙以链环尾巴表现 Link，胸前的 A 表现 Adapt。背部三枚节点对应学生、企业与高校。</p>
      <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {moods.map(mood => <section key={mood.value} className="flex min-h-40 flex-col items-center justify-center rounded-2xl border-2 border-[#90c9c2] bg-white p-4">
          <PixelLinkMascot mood={mood.value} size={78} />
          <h2 className="mt-2 text-sm font-semibold">{mood.label}</h2>
        </section>)}
      </div>
      <div className="mt-8 flex flex-wrap items-center gap-5 rounded-2xl bg-[#17364a] p-6 text-white">
        <PixelLinkMascot size={100} />
        <div><h2 className="text-2xl font-bold">告诉链仔，你想完成什么</h2><p className="mt-2 text-sm text-[#b4d8d4]">目标清楚时直接操作；需要你的材料或作答时再交还给你。</p></div>
      </div>
    </div>
  </main>;
}
