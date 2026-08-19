"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { BookOpen, Images } from "lucide-react";
import { motion } from "framer-motion";

import { MOTION_DURATION, MOTION_EASE } from "@/components/motion";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";

export type DiscoveryMode = "moments" | "journal";

const DISCOVERY_ITEMS = [
  { value: "moments" as const, href: "/social", icon: Images, labelKey: "moments" as const },
  { value: "journal" as const, href: "/social/diary", icon: BookOpen, labelKey: "diary" as const },
] as const;

interface DiscoverySubnavProps {
  readonly activeMode: DiscoveryMode | null;
}

export function DiscoverySubnav({ activeMode }: DiscoverySubnavProps) {
  const router = useRouter();
  const t = useTranslations("social");

  return (
    <aside
      aria-label={t("discoveryNavigation")}
      className="app-middle-panel discovery-subnav flex h-full flex-col shadow-none"
      style={{ boxShadow: "none" }}
    >
      <div className="app-middle-panel-header flex items-center px-6">
        <h2 className="app-middle-panel-title text-xl font-semibold text-foreground">{t("discoveryTitle")}</h2>
      </div>
      <nav className="flex flex-col gap-1 px-3 py-5">
        {DISCOVERY_ITEMS.map((item) => {
          const isActive = activeMode === item.value;
          return (
            <motion.button
              key={item.value}
              type="button"
              aria-current={isActive ? "page" : undefined}
              onClick={() => router.push(item.href)}
              whileTap={{ scale: 0.98 }}
              transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
              className={cn(
                "flex h-11 w-full items-center gap-3 rounded-lg px-3 text-left text-sm transition-colors",
                isActive
                  ? "discovery-subnav-item-active font-medium text-foreground"
                  : "text-muted-foreground hover:bg-[color:var(--discovery-hover)] hover:text-foreground",
              )}
            >
              <item.icon aria-hidden="true" className="size-[18px] shrink-0" />
              <span>{t(item.labelKey)}</span>
            </motion.button>
          );
        })}
      </nav>
    </aside>
  );
}

interface DiscoveryMobileTabsProps {
  readonly activeMode: DiscoveryMode;
}

export function DiscoveryMobileTabs({ activeMode }: DiscoveryMobileTabsProps) {
  const router = useRouter();
  const t = useTranslations("social");

  return (
    <Tabs
      value={activeMode}
      onValueChange={(value) => {
        const item = DISCOVERY_ITEMS.find((candidate) => candidate.value === value);
        if (item) router.push(item.href);
      }}
      className="lg:hidden"
    >
      <TabsList className="discovery-mobile-tabs grid h-10 w-full grid-cols-2 rounded-lg p-1">
        {DISCOVERY_ITEMS.map((item) => (
          <TabsTrigger
            key={item.value}
            value={item.value}
            className="h-8 rounded-md text-sm data-[state=active]:shadow-none"
          >
            <item.icon aria-hidden="true" className="size-4" />
            {t(item.labelKey)}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  );
}
