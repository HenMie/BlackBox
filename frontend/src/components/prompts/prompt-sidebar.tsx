"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Plus,
  MoreHorizontal,
  Trash2,
  Copy,
  Menu,
  Users,
  Lock,
} from "lucide-react";
import { type PromptTemplate } from "@/hooks/use-prompts";

interface PromptSidebarProps {
  templates: PromptTemplate[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onCreate: () => void;
  onDelete: (id: string) => void;
  onDuplicate: (id: string) => void;
  loading: boolean;
}

function SidebarContent({
  templates,
  selectedId,
  onSelect,
  onCreate,
  onDelete,
  onDuplicate,
  loading,
  onItemClick,
}: PromptSidebarProps & { onItemClick?: () => void }) {
  const t = useTranslations("prompts");
  const ts = useTranslations("prompts.sidebar");
  const tc = useTranslations("common");

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between p-3 border-b">
        <h2 className="text-sm font-semibold">{ts("title")}</h2>
        <Button variant="ghost" size="sm" onClick={onCreate}>
          <Plus className="size-4" />
        </Button>
      </div>

      {/* List */}
      <ScrollArea className="flex-1">
        {loading && (
          <p className="text-xs text-muted-foreground p-3">{tc("loading")}</p>
        )}

        {!loading && templates.length === 0 && (
          <div className="flex flex-col items-center justify-center py-12 px-4">
            <p className="text-sm text-muted-foreground text-center">
              {ts("empty")}
            </p>
          </div>
        )}

        <div className="p-1">
          {[...templates].sort((a, b) => {
            if (a.is_default !== b.is_default) return a.is_default ? -1 : 1;
            return 0;
          }).map((tpl) => (
            <div
              key={tpl.id}
              className={cn(
                "group flex items-center gap-2 rounded-md px-2 py-2 cursor-pointer text-sm transition-colors",
                selectedId === tpl.id
                  ? "bg-accent text-accent-foreground"
                  : "hover:bg-muted"
              )}
              onClick={() => {
                onSelect(tpl.id);
                onItemClick?.();
              }}
            >
              <span className="flex-1 truncate">{tpl.name}</span>
              {tpl.is_default && (
                <Lock className="size-3 text-muted-foreground shrink-0" />
              )}
              <Badge variant="outline" className="text-[10px] shrink-0">
                {t(`scopes.${tpl.scope}`)}
              </Badge>
              {tpl.bound_character_count > 0 && (
                <span className="flex items-center gap-0.5 text-[10px] text-muted-foreground shrink-0">
                  <Users className="size-3" />
                  {tpl.bound_character_count}
                </span>
              )}
              <DropdownMenu>
                <DropdownMenuTrigger
                  asChild
                  onClick={(e) => e.stopPropagation()}
                >
                  <Button
                    variant="ghost"
                    size="sm"
                    className="size-6 p-0 opacity-0 group-hover:opacity-100 shrink-0"
                  >
                    <MoreHorizontal className="size-3.5" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    onClick={(e) => {
                      e.stopPropagation();
                      onDuplicate(tpl.id);
                    }}
                  >
                    <Copy className="size-3.5 mr-2" />
                    {t("duplicate")}
                  </DropdownMenuItem>
                  {!tpl.is_default && (
                    <DropdownMenuItem
                      variant="destructive"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDelete(tpl.id);
                      }}
                    >
                      <Trash2 className="size-3.5 mr-2" />
                      {tc("delete")}
                    </DropdownMenuItem>
                  )}
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          ))}
        </div>
      </ScrollArea>
    </div>
  );
}

export function PromptSidebar(props: PromptSidebarProps) {
  const [sheetOpen, setSheetOpen] = useState(false);

  return (
    <>
      {/* Desktop sidebar */}
      <div className="hidden md:flex flex-col w-60 border-r h-full shrink-0">
        <SidebarContent {...props} />
      </div>

      {/* Mobile sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetTrigger asChild className="md:hidden">
          <Button variant="ghost" size="sm">
            <Menu className="size-4" />
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-72 p-0" showCloseButton={false}>
          <SidebarContent
            {...props}
            onItemClick={() => setSheetOpen(false)}
          />
        </SheetContent>
      </Sheet>
    </>
  );
}
