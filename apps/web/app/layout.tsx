import * as React from "react";
import type { Metadata } from "next";
import "@fontsource-variable/outfit";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";

export const metadata: Metadata = {
  title: "AdaptLink · 智能人才发展与就业服务平台",
  description: "面向学生、企业与高校的三端协同平台，支持能力模拟、简历优化与招聘分析。",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className="font-sans antialiased">
        {children}
      </body>
    </html>
  );
}
