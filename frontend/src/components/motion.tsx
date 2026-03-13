"use client";

import { type ReactNode, useEffect, useState, useCallback } from "react";
import { motion, AnimatePresence, useSpring, useMotionValue, type Variants } from "framer-motion";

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

// ── New Micro-interaction Components ────────────────────────────

// Animated number counter
export function CountUpNumber({
  value,
  duration = 0.8,
  className,
}: {
  value: number;
  duration?: number;
  className?: string;
}) {
  const motionValue = useMotionValue(0);
  const springValue = useSpring(motionValue, { duration: duration * 1000, bounce: 0 });
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    motionValue.set(value);
  }, [value, motionValue]);

  useEffect(() => {
    const unsubscribe = springValue.on("change", (v) => {
      setDisplay(Math.round(v));
    });
    return unsubscribe;
  }, [springValue]);

  return (
    <motion.span
      className={className}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: MOTION_DURATION.normal, ease: MOTION_EASE.out }}
    >
      {display}
    </motion.span>
  );
}

// Spring scale animation wrapper
export function SpringScale({
  children,
  trigger,
  className,
}: {
  children: ReactNode;
  trigger: boolean;
  className?: string;
}) {
  return (
    <motion.div
      animate={trigger ? { scale: [1, 1.2, 0.95, 1.05, 1] } : { scale: 1 }}
      transition={{ duration: 0.4, ease: MOTION_EASE.inOut }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

// Ripple button effect
export function RippleButton({
  children,
  onClick,
  className,
  disabled,
  type,
  ...props
}: React.ComponentProps<"button">) {
  const [ripples, setRipples] = useState<Array<{ x: number; y: number; id: number }>>([]);

  const handleClick = useCallback(
    (e: React.MouseEvent<HTMLButtonElement>) => {
      const rect = e.currentTarget.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      const id = Date.now();
      setRipples((prev) => [...prev, { x, y, id }]);
      setTimeout(() => setRipples((prev) => prev.filter((r) => r.id !== id)), 600);
      onClick?.(e);
    },
    [onClick],
  );

  return (
    <button
      onClick={handleClick}
      className={className}
      disabled={disabled}
      type={type}
      style={{ position: "relative", overflow: "hidden" }}
      {...props}
    >
      {children}
      {ripples.map((ripple) => (
        <motion.span
          key={ripple.id}
          initial={{ scale: 0, opacity: 0.35 }}
          animate={{ scale: 4, opacity: 0 }}
          transition={{ duration: 0.6, ease: "easeOut" }}
          style={{
            position: "absolute",
            left: ripple.x - 10,
            top: ripple.y - 10,
            width: 20,
            height: 20,
            borderRadius: "50%",
            background: "currentColor",
            pointerEvents: "none",
          }}
        />
      ))}
    </button>
  );
}
