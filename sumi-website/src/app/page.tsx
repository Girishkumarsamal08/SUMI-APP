"use client";

import { MotionConfig } from "framer-motion";
import { Navbar } from "@/components/navigation/Navbar";
import { AmbientParticles } from "@/components/hero/AmbientParticles";
import { HeroSection } from "@/components/hero/HeroSection";
import { InteractiveStage } from "@/components/character/InteractiveStage";
import { ExperienceStorytelling } from "@/components/experience/ExperienceStorytelling";
import { ConversationSimulator } from "@/components/conversations/ConversationSimulator";
import { FeatureGrid } from "@/components/features/FeatureGrid";
import { ArchitectureSection } from "@/components/architecture/ArchitectureSection";
import { PrivacySection } from "@/components/privacy/PrivacySection";
import { ClosingAndFooter } from "@/components/footer/ClosingAndFooter";

export default function HomePage() {
  return (
    <MotionConfig reducedMotion="user">
      <div className="relative min-h-screen bg-midnight text-cream">
        <div className="noise-overlay" aria-hidden="true" />
        <AmbientParticles />
        <Navbar />
        <main className="relative z-10">
          <HeroSection />
          <InteractiveStage />
          <ExperienceStorytelling />
          <ConversationSimulator />
          <FeatureGrid />
          <ArchitectureSection />
          <PrivacySection />
          <ClosingAndFooter />
        </main>
      </div>
    </MotionConfig>
  );
}
