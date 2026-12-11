"use client";

import { type ReactNode, useEffect, useState } from "react";
import {
  motion,
  MotionConfig,
  useMotionValue,
  useReducedMotion,
  useSpring,
  type Variants,
} from "framer-motion";

export const MOTION_DURATION = {
  fast: 0.15,
  normal: 0.2,
  slow: 0.28,
  stagger: 0.035,
} as const;

export const MOTION_EASE = {
  out: [0.0, 0.0, 0.2, 1] as const,
  inOut: [0.4, 0.0, 0.2, 1] as const,
} as const;

export const collapseVariants: Variants = {
  initial: { height: 0, opacity: 0 },
  animate: { height: "auto", opacity: 1 },
  exit: { height: 0, opacity: 0 },
};

const staggerContainerVariants: Variants = {
  initial: {},
  animate: {
    transition: {
      staggerChildren: MOTION_DURATION.stagger,
    },
  },
};

const staggerItemVariants: Variants = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
};

export function MotionProvider({ children }: { children: ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}

export function StaggerContainer({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <motion.div
      variants={staggerContainerVariants}
      initial="initial"
      animate="animate"
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function StaggerItem({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <motion.div
      variants={staggerItemVariants}
      transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function CountUpNumber({
  value,
  duration = 0.6,
  className,
}: {
  value: number;
  duration?: number;
  className?: string;
}) {
  const reducedMotion = useReducedMotion();
  const motionValue = useMotionValue(value);
  const springValue = useSpring(motionValue, { duration: duration * 1000, bounce: 0 });
  const [display, setDisplay] = useState(value);

  useEffect(() => {
    if (reducedMotion) {
      return;
    }
    motionValue.set(value);
  }, [value, motionValue, reducedMotion]);

  useEffect(() => {
    if (reducedMotion) return;
    return springValue.on("change", (v) => {
      setDisplay(Math.round(v));
    });
  }, [springValue, reducedMotion]);

  return (
    <span className={className}>
      {reducedMotion ? value : display}
    </span>
  );
}
