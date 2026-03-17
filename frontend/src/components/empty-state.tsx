import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { motion } from "framer-motion";
import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import type { LucideIcon } from "lucide-react";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description?: string;
  action?: {
    label: string;
    onClick: () => void;
  };
  className?: string;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  className,
}: EmptyStateProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: MOTION_DURATION.slow, ease: MOTION_EASE.out }}
      className={cn(
        "paper-note mx-4 my-6 flex flex-col items-center justify-center gap-4 rounded-[2rem] px-5 py-10 text-center md:mx-6 md:my-8 md:px-8",
        className,
      )}
    >
      <Badge variant="outline">Workspace note</Badge>
      <div className="flex h-16 w-16 items-center justify-center rounded-[1.4rem] border border-paper-border/80 bg-gold-soft text-primary shadow-sm">
        <Icon className="size-8" />
      </div>
      <div className="max-w-md space-y-2">
        <h3 className="text-base font-semibold text-foreground">{title}</h3>
        {description && <p className="text-sm leading-6 text-muted-foreground">{description}</p>}
      </div>
      {action && (
        <Button variant="outline" size="sm" onClick={action.onClick}>
          {action.label}
        </Button>
      )}
    </motion.div>
  );
}
