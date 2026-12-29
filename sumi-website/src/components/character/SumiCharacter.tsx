"use client";

import { motion, AnimatePresence } from "framer-motion";

export type SumiPose =
  | "wave"
  | "laugh"
  | "sit"
  | "sleep"
  | "speak"
  | "listen"
  | "think"
  | "front"
  | "walk"
  | "back";

interface SumiCharacterProps {
  pose: SumiPose;
  className?: string;
  size?: "sm" | "md" | "lg" | "hero";
  facingLeft?: boolean;
  onClick?: () => void;
}

const SIZE_MAP = {
  sm: "h-44 w-36",
  md: "h-64 w-52",
  lg: "h-[360px] w-[300px]",
  hero: "h-[430px] w-[340px] sm:h-[500px] sm:w-[390px] lg:h-[540px] lg:w-[420px]",
};

export function SumiCharacter({
  pose,
  className = "",
  size = "lg",
  facingLeft = false,
  onClick,
}: SumiCharacterProps) {
  const isBed = pose === "sleep";
  const isChair = pose === "sit";
  const isWave = pose === "wave";

  const staticSprite =
    pose === "laugh"
      ? "/sumi/laugh.png"
      : pose === "listen"
      ? "/sumi/listen.png"
      : pose === "speak"
      ? "/sumi/speak.png"
      : pose === "think"
      ? "/sumi/think.png"
      : pose === "walk"
      ? "/sumi/walk_stride.png"
      : pose === "back"
      ? "/sumi/back.png"
      : "/sumi/front.png";

  return (
    <button
      type="button"
      onClick={onClick}
      aria-label="Interact with SUMI"
      className={`relative flex select-none items-end justify-center bg-transparent focus:outline-none ${SIZE_MAP[size]} ${
        onClick ? "cursor-pointer" : "cursor-default"
      } ${className}`}
    >
      {/* Ground contact shadow (no box, pure floating 3D toy feel) */}
      <motion.div
        animate={{
          width: isBed ? "86%" : isChair ? "58%" : "44%",
          opacity: isBed ? 0.42 : 0.3,
        }}
        transition={{ duration: 0.45 }}
        className="pointer-events-none absolute bottom-2 h-5 rounded-full bg-black blur-md"
      />

      {/* Cozy pastel-pink & cream chair rising under SUMI when sitting */}
      <AnimatePresence>
        {isChair && (
          <motion.div
            key="chair"
            initial={{ scaleY: 0, opacity: 0, y: 18 }}
            animate={{ scaleY: 1, opacity: 1, y: 0 }}
            exit={{ scaleY: 0, opacity: 0, y: 18 }}
            transition={{ type: "spring", stiffness: 260, damping: 22 }}
            style={{ transformOrigin: "bottom center" }}
            className="pointer-events-none absolute bottom-3 z-0 flex flex-col items-center"
          >
            {/* Backrest */}
            <div className="h-[118px] w-[148px] rounded-[34px] border-2 border-white/50 bg-gradient-to-b from-[#ffe0ea] via-[#f6bfd2] to-[#e49cb5] shadow-[0_14px_30px_rgba(0,0,0,0.35)]" />
            {/* Seat */}
            <div className="-mt-7 h-[32px] w-[158px] rounded-[18px] border border-white/60 bg-gradient-to-b from-[#fff0f5] to-[#ebb0c5] shadow-[0_8px_18px_rgba(0,0,0,0.35)]" />
            {/* Wooden legs */}
            <div className="flex w-[112px] justify-between px-2">
              <div className="h-[58px] w-[12px] rounded-b-md bg-gradient-to-r from-[#dfb993] to-[#b88f69]" />
              <div className="h-[58px] w-[12px] rounded-b-md bg-gradient-to-r from-[#dfb993] to-[#b88f69]" />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Character layers */}
      <AnimatePresence mode="wait">
        {isBed ? (
          <motion.div
            key="sleep-bed"
            initial={{ opacity: 0, y: 40, scale: 0.92 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 30, scale: 0.92 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className="relative z-10 flex w-full items-end justify-center pb-3"
          >
            {/* Drifting Zzz */}
            <div className="pointer-events-none absolute left-[42%] top-[6%] font-sans font-bold text-lavender-soft/90 drop-shadow-[0_2px_10px_rgba(196,181,253,0.65)]">
              <span className="zzz-float-1 absolute text-sm">z</span>
              <span className="zzz-float-2 absolute left-3 -top-2 text-lg">Z</span>
              <span className="zzz-float-3 absolute left-6 -top-5 text-2xl">Z</span>
            </div>

            <motion.img
              src="/sumi/sleep_bed.png"
              alt="SUMI sleeping peacefully in her cozy bed"
              draggable={false}
              animate={{ scaleY: [1, 1.028, 1], scaleX: [1, 1.008, 1] }}
              transition={{ duration: 4.0, repeat: Infinity, ease: "easeInOut" }}
              style={{ transformOrigin: "bottom center" }}
              className="w-[108%] max-w-none drop-shadow-[0_24px_40px_rgba(0,0,0,0.6)]"
            />
          </motion.div>
        ) : isWave ? (
          <motion.div
            key="wave-rig"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 10 }}
            transition={{ duration: 0.3 }}
            className="relative z-10 flex h-full w-full items-end justify-center"
          >
            {/* Exact 512:720 box so transformOrigin hits the true elbow pivot at every size */}
            <motion.div
              animate={{ scaleY: [1, 1.01, 1] }}
              transition={{ duration: 3.4, repeat: Infinity, ease: "easeInOut" }}
              style={{ transformOrigin: "bottom center" }}
              className="relative aspect-[512/720] h-full max-w-full"
            >
              <img
                src="/sumi/wave_body.png"
                alt="SUMI waving hello"
                draggable={false}
                className="pointer-events-none absolute inset-0 h-full w-full object-contain drop-shadow-[0_22px_38px_rgba(0,0,0,0.55)]"
              />
              <motion.img
                src="/sumi/wave_arm.png"
                alt=""
                aria-hidden="true"
                draggable={false}
                animate={{ rotate: [-14, 15, -14] }}
                transition={{ duration: 0.9, repeat: Infinity, ease: "easeInOut" }}
                style={{ transformOrigin: "26.56% 51.94%" }}
                className="pointer-events-none absolute inset-0 h-full w-full object-contain"
              />
            </motion.div>
          </motion.div>
        ) : (
          <motion.div
            key={pose}
            initial={{ opacity: 0, y: 10, scale: 0.97 }}
            animate={{
              opacity: 1,
              y: pose === "laugh" ? [0, -10, 0] : pose === "speak" ? [0, -5, 0] : isChair ? -18 : [0, -4, 0],
              rotate: pose === "laugh" ? [-2, 2, -2] : pose === "think" ? [-1.5, 1.5, -1.5] : pose === "listen" ? [-1, 2, -1] : 0,
              scaleX: facingLeft ? -1 : 1,
            }}
            exit={{ opacity: 0, y: 8 }}
            transition={
              pose === "laugh"
                ? { duration: 0.65, repeat: Infinity, ease: "easeInOut" }
                : pose === "speak"
                ? { duration: 0.55, repeat: Infinity, ease: "easeInOut" }
                : { duration: 3.2, repeat: Infinity, ease: "easeInOut" }
            }
            style={{ transformOrigin: "bottom center" }}
            className="relative z-10 h-full w-full"
          >
            <img
              src={staticSprite}
              alt={`SUMI ${pose}`}
              draggable={false}
              className="pointer-events-none h-full w-full object-contain object-bottom drop-shadow-[0_22px_38px_rgba(0,0,0,0.55)]"
            />
          </motion.div>
        )}
      </AnimatePresence>
    </button>
  );
}
