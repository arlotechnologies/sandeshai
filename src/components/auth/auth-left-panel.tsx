"use client";

import React, { useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import LogoWhiteSmall from "@/public/images/logo/logo-white-small.svg";

const QUOTES = [
  { text: "The best sales outreach doesn't feel like a pitch — it starts a conversation.", author: "Sandesh AI" },
  { text: "AI amplifies human intelligence — it turns outreach into opportunity.", author: "Sandesh AI" },
  { text: "Data beats opinion. Precision targeting wins deals.", author: "Sandesh AI" },
  { text: "Scale your revenue pipeline without sacrificing personalization.", author: "Sandesh AI Copilot" },
  { text: "Move fast, qualify smarter, and build relationships people value.", author: "Sandesh AI" },
];

function QuoteRotator() {
  const [current, setCurrent] = useState(0);
  const [phase, setPhase] = useState<"in" | "out">("in");

  useEffect(() => {
    const interval = setInterval(() => {
      setPhase("out");
      setTimeout(() => {
        setCurrent((c) => (c + 1) % QUOTES.length);
        setPhase("in");
      }, 600);
    }, 4500);
    return () => clearInterval(interval);
  }, []);

  const q = QUOTES[current];

  return (
    <div
      className="transition-all duration-500"
      style={{
        opacity: phase === "in" ? 1 : 0,
        transform: phase === "in" ? "translateY(0px)" : "translateY(12px)",
      }}
    >
      <p className="text-xl sm:text-2xl text-white/90 font-light leading-relaxed italic mb-3">
        &ldquo;{q.text}&rdquo;
      </p>
      <p className="text-sm text-white/40 font-mono">— {q.author}</p>
    </div>
  );
}

export function AuthLeftPanel() {
  const filterImageHref =
    "data:image/svg+xml," +
    encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1 1' color-interpolation-filters='sRGB'>
      <g>
        <rect width='1' height='1' fill='black'/>
        <rect width='1' height='1' fill='url(#r)' style='mix-blend-mode:screen'/>
        <rect width='1' height='1' fill='url(#g)' style='mix-blend-mode:screen'/>
        <rect width='1' height='1' fill='url(#y)' style='mix-blend-mode:screen'/>
      </g>
      <defs>
        <radialGradient id='y' cx='0' cy='0' r='1'><stop stop-color='yellow'/><stop stop-color='yellow' offset='1' stop-opacity='0'/></radialGradient>
        <radialGradient id='g' cx='1' cy='0' r='1'><stop stop-color='green'/><stop stop-color='green' offset='1' stop-opacity='0'/></radialGradient>
        <radialGradient id='r' cx='0' cy='1' r='1'><stop stop-color='red'/><stop stop-color='red' offset='1' stop-opacity='0'/></radialGradient>
      </defs>
    </svg>`);

  return (
    <div className="relative w-full h-full flex flex-col overflow-hidden bg-[#04060d]">
      <style>{`
        @keyframes auroraScroll {
          from { background-position: 50% 50%, 50% 50%; }
          to   { background-position: 350% 50%, 350% 50%; }
        }
        @keyframes floatA { 0%,100%{transform:translateY(0) scale(1)} 50%{transform:translateY(-30px) scale(1.05)} }
        @keyframes floatB { 0%,100%{transform:translateY(0) scale(1)} 50%{transform:translateY(20px) scale(0.95)} }
        @keyframes floatC { 0%,100%{transform:translateY(0) rotate(0deg)} 50%{transform:translateY(-15px) rotate(5deg)} }
        .aurora-bg {
          position:absolute; inset:0;
          --stripes: repeating-linear-gradient(100deg,#000 0%,#000 7%,transparent 10%,transparent 12%,#000 16%);
          --rainbow: repeating-linear-gradient(100deg,#6366f1 10%,#a855f7 15%,#3b82f6 20%,#06b6d4 25%,#6366f1 30%);
          background-image:var(--stripes),var(--rainbow);
          background-size:300%,200%;
          background-position:50% 50%,50% 50%;
          filter:blur(10px) opacity(45%) saturate(250%);
          mask-image:radial-gradient(ellipse 120% 100% at 80% 50%, black 30%, transparent 75%);
          -webkit-mask-image:radial-gradient(ellipse 120% 100% at 80% 50%, black 30%, transparent 75%);
        }
        .aurora-bg::after {
          content:""; position:absolute; inset:0;
          background-image:var(--stripes),var(--rainbow);
          background-size:200%,100%;
          animation:auroraScroll 50s linear infinite;
          mix-blend-mode:difference;
        }
        .orb-a { animation:floatA 8s ease-in-out infinite; }
        .orb-b { animation:floatB 11s ease-in-out infinite; }
        .orb-c { animation:floatC 14s ease-in-out infinite; }
      `}</style>

      {/* Aurora animated background */}
      <div className="aurora-bg" />

      {/* Floating glow orbs */}
      <div className="orb-a absolute top-[12%] right-[15%] w-64 h-64 rounded-full opacity-20 pointer-events-none"
        style={{ background: "radial-gradient(circle, #6366f1 0%, transparent 70%)" }} />
      <div className="orb-b absolute top-[45%] left-[10%] w-48 h-48 rounded-full opacity-15 pointer-events-none"
        style={{ background: "radial-gradient(circle, #a855f7 0%, transparent 70%)" }} />
      <div className="orb-c absolute bottom-[15%] right-[25%] w-56 h-56 rounded-full opacity-15 pointer-events-none"
        style={{ background: "radial-gradient(circle, #06b6d4 0%, transparent 70%)" }} />

      {/* Dark gradient for readability at bottom */}
      <div className="absolute inset-0 bg-gradient-to-t from-[#04060d] via-[#04060d]/50 to-transparent pointer-events-none" />

      {/* Content */}
      <div className="relative z-10 flex flex-col h-full px-10 py-12 justify-between">

        {/* Top — Brand & Back to site */}
        <div className="flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-white/10 border border-white/15 backdrop-blur-md flex items-center justify-center group-hover:bg-white/20 transition-all">
              <Image src={LogoWhiteSmall} alt="Sandesh AI" width={20} height={20} />
            </div>
            <span className="font-bold text-white text-base tracking-tight group-hover:text-indigo-300 transition-colors">
              Sandesh AI
            </span>
          </Link>

          <Link
            href="/"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-mono text-white/70 hover:text-white transition-all backdrop-blur-sm"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M19 12H5M12 19l-7-7 7-7" />
            </svg>
            Back to site
          </Link>
        </div>

        {/* Middle — Hero heading + quote */}
        <div className="flex flex-col gap-8">
          {/* Eyebrow */}
          <div className="inline-flex items-center gap-2 bg-indigo-500/10 border border-indigo-500/25 rounded-full px-4 py-1.5 w-fit">
            <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-pulse" />
            <span className="text-indigo-300 text-xs font-mono tracking-widest uppercase">Sandesh AI — Autonomous Outreach</span>
          </div>

          {/* Main heading */}
          <div>
            <h1 className="text-5xl xl:text-6xl font-bold tracking-tight leading-[1.05] mb-4">
              <span className="text-white">Turn outreach</span>
              <br />
              <span className="bg-gradient-to-r from-indigo-400 via-purple-400 to-cyan-400 bg-clip-text text-transparent">
                into opportunity.
              </span>
            </h1>
            <div className="w-12 h-1 rounded-full bg-gradient-to-r from-indigo-500 to-purple-500" />
          </div>

          {/* Rotating quote */}
          <div className="border-l-2 border-indigo-500/40 pl-5 min-h-[90px]">
            <QuoteRotator />
          </div>
        </div>

        {/* Bottom — Features + stats & Footer */}
        <div className="flex flex-col gap-5">
          {/* Stats + trust */}
          <div className="flex items-center justify-between pt-4 border-t border-white/[0.08]">
            <div className="flex items-center gap-5">
              {[{ v: "12K+", l: "Users" }, { v: "98%", l: "CSAT" }, { v: "4.9★", l: "Rating" }].map((s) => (
                <div key={s.l}>
                  <p className="text-white font-bold text-lg leading-none">{s.v}</p>
                  <p className="text-white/35 text-[10px] font-mono mt-0.5">{s.l}</p>
                </div>
              ))}
            </div>
            <div className="flex items-center gap-1.5 bg-emerald-500/10 border border-emerald-500/20 rounded-full px-3 py-1">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              <span className="text-emerald-300 text-[10px] font-mono">SOC 2 · GDPR · SSL</span>
            </div>
          </div>

          {/* Footer copyright & links */}
          <div className="flex items-center justify-between pt-3 border-t border-white/[0.06] text-white/40 text-[11px] font-mono">
            <p>© {new Date().getFullYear()} Sandesh AI · All rights reserved</p>
            <div className="flex items-center gap-4">
              {['Privacy', 'Terms', 'Security'].map((item) => (
                <Link key={item} href="#" className="hover:text-white/80 transition-colors">
                  {item}
                </Link>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* SVG filter */}
      <svg style={{ position: "absolute", opacity: 0, height: 0, width: 0, pointerEvents: "none" }} aria-hidden>
        <filter id="fluted" primitiveUnits="objectBoundingBox">
          <feImage x="0" y="0" result="img0" href={filterImageHref} preserveAspectRatio="none meet" width=".03" height="1" />
          <feTile in="img0" result="tile0" />
          <feGaussianBlur stdDeviation=".0001" in="tile0" result="smooth" />
          <feDisplacementMap scale=".06" xChannelSelector="R" yChannelSelector="G" in="SourceGraphic" in2="smooth" />
        </filter>
      </svg>
    </div>
  );
}

export default AuthLeftPanel;
