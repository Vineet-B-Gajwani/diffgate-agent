"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";

const PipelineScene = dynamic(() => import("./PipelineScene"), { ssr: false });

export default function HeroScene() {
  const [ok, setOk] = useState(false);
  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setOk(!reduce && window.innerWidth >= 768);
  }, []);
  if (!ok) return null;
  return (
    <div className="hero-3d" aria-hidden>
      <PipelineScene />
    </div>
  );
}