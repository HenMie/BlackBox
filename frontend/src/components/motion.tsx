"use client";

import { type ReactNode } from "react";
import { motion, AnimatePresence, type Variants } from "framer-motion";

// ── Timing Constants ────────────────────────────────────────────

export const MOTION_DURATION = {
  fast: 0.15,
  normal: 0.2,
  slow: 0.3,
  stagger: 0.04,
} as const;

export const MOTION_EASE = {
  out: [0.0, 0.0, 0.2, 1] as const,
  inOut: [0.4, 0.0, 0.2, 1] as const,
  spring: { type: "spring" as const, stiffness: 400, damping: 30 },
  bounce: { type: "spring" as const, stiffness: 300, damping: 20 },
} as const;

// ── Shared Variants ──────────────────────────────────────────────

export const pageVariants: Variants = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -8 },
};

export const fadeVariants: Variants = {
  initial: { opacity: 0 },
  animate: { opacity: 1 },
  exit: { opacity: 0 },
};

export const slideRightVariants: Variants = {
  initial: { opacity: 0, x: -16 },
  animate: { opacity: 1, x: 0 },
  exit: { opacity: 0, x: 16 },
};

export const scaleRevealVariants: Variants = {
  initial: { opacity: 0, scale: 0.96, y: 8 },
  animate: { opacity: 1, scale: 1, y: 0 },
  exit: { opacity: 0, scale: 0.96, y: -8 },
};

export const collapseVariants: Variants = {
  initial: { height: 0, opacity: 0 },
  animate: { height: "auto", opacity: 1 },
  exit: { height: 0, opacity: 0 },
};

export const staggerContainerVariants: Variants = {
  initial: {},
  animate: {
    transition: {
      staggerChildren: MOTION_DURATION.stagger,
    },
  },
};

export const staggerItemVariants: Variants = {
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0 },
};

// ── Existing Components (updated with shared constants) ─────────

// Page transition wrapper
export function PageTransition({ children }: { children: ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
      className="h-full"
    >
      {children}
    </motion.div>
  );
}

// Message slide-in animation
export function MessageSlideIn({
  children,
  fromRight,
}: {
  children: ReactNode;
  fromRight?: boolean;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, x: fromRight ? 12 : -12 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
    >
      {children}
    </motion.div>
  );
}

// Card expand animation — whileInView for scroll-triggered reveal
export function CardReveal({
  children,
  delay = 0,
}: {
  children: ReactNode;
  delay?: number;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.97, y: 6 }}
      whileInView={{ opacity: 1, scale: 1, y: 0 }}
      viewport={{ once: true, margin: "-40px" }}
      transition={{ duration: MOTION_DURATION.slow, delay, ease: MOTION_EASE.out }}
    >
      {children}
    </motion.div>
  );
}

// Like bounce animation
export function LikeBounce({
  children,
  active,
}: {
  children: ReactNode;
  active: boolean;
}) {
  return (
    <motion.div
      animate={active ? { scale: [1, 1.3, 0.9, 1.1, 1] } : { scale: 1 }}
      transition={{ duration: 0.4, ease: MOTION_EASE.inOut }}
    >
      {children}
    </motion.div>
  );
}

// Fade-in for lists
export function FadeIn({
  children,
  delay = 0,
  className,
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: MOTION_DURATION.normal, delay }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

// ── New Components ───────────────────────────────────────────────

// Stagger container for lists/grids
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

// Stagger child item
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

// Scroll-triggered reveal
export function ScrollReveal({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }}
      transition={{ duration: MOTION_DURATION.slow, ease: MOTION_EASE.out }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

// Animated collapse/expand
export function AnimatedCollapse({
  open,
  children,
}: {
  open: boolean;
  children: ReactNode;
}) {
  return (
    <AnimatePresence initial={false}>
      {open && (
        <motion.div
          variants={collapseVariants}
          initial="initial"
          animate="animate"
          exit="exit"
          transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
          style={{ overflow: "hidden" }}
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>
  );
}

// Tab content cross-fade transition
export function TabTransition({
  id,
  children,
  className,
}: {
  id: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={id}
        variants={fadeVariants}
        initial="initial"
        animate="animate"
        exit="exit"
        transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
        className={className}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}
