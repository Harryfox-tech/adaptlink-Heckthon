import type { Metadata } from "next";
import LandingPage from "@/components/home/landing-page";

export const metadata: Metadata = {
  title: "AdaptLink · 连接潜力，连接未来",
  description:
    "与链仔一起，把模拟训练、能力证据与职业机会连起来。探索 AdaptLink 学生、企业、高校三端平台。",
};

export default function HomePage() {
  return <LandingPage />;
}
