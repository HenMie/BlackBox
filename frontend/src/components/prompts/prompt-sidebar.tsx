"use client";

import { type ReactNode, useId, useState } from "react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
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
  titleElement,
}: PromptSidebarProps & { onItemClick?: () => void; titleElement?: ReactNode }) {
  const t = useTranslations("prompts");
  const ts = useTranslations("prompts.sidebar");
  const tc = useTranslations("common");
  const sidebarTitle = ts("title");
  const createTemplateLabel = ts("createTemplate");
  const loadingTitleId = useId();
  const loadingDetailId = useId();
  const emptyTitleId = useId();
  const emptyDetailId = useId();

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between p-3 border-b">
        {titleElement ?? <h2 className="text-sm font-semibold">{sidebarTitle}</h2>}
        <Button
          variant="ghost"
          size="sm"
          onClick={onCreate}
          aria-label={createTemplateLabel}
          title={createTemplateLabel}
        >
          <Plus className="size-4" aria-hidden="true" />
        </Button>
      </div>

      {/* List */}
      <ScrollArea className="flex-1">
        {loading && (
          <div
            role="status"
            aria-live="polite"
            aria-busy="true"
            aria-labelledby={loadingTitleId}
            aria-describedby={loadingDetailId}
            className="space-y-1 p-3"
          >
            <p id={loadingTitleId} className="text-xs font-medium text-foreground">
              {ts("loading")}
            </p>
            <p id={loadingDetailId} className="text-xs text-muted-foreground">
              {ts("loadingDescription")}
            </p>
          </div>
        )}

        {!loading && templates.length === 0 && (
          <div
            role="status"
            aria-labelledby={emptyTitleId}
            aria-describedby={emptyDetailId}
            className="flex flex-col items-center justify-center gap-3 px-4 py-12 text-center"
          >
            <div className="space-y-1">
              <p id={emptyTitleId} className="text-sm font-medium text-foreground">
                {ts("empty")}
              </p>
              <p id={emptyDetailId} className="text-xs leading-5 text-muted-foreground">
                {ts("emptyDescription")}
              </p>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={onCreate}
              aria-label={createTemplateLabel}
              title={createTemplateLabel}
            >
              <Plus className="size-3.5" aria-hidden="true" />
              {createTemplateLabel}
            </Button>
          </div>
        )}

        <div className="p-1">
          {[...templates].sort((a, b) => {
            if (a.is_default !== b.is_default) return a.is_default ? -1 : 1;
            return 0;
          }).map((tpl) => {
            const selectTemplateLabel = ts("selectTemplateFor", { name: tpl.name });
            const selectedTemplateLabel = ts("selectedTemplateFor", { name: tpl.name });
            const templateActionsLabel = ts("templateActionsFor", { name: tpl.name });
            const duplicateTemplateLabel = ts("duplicateTemplateFor", { name: tpl.name });
            const deleteTemplateLabel = ts("deleteTemplateFor", { name: tpl.name });
            const templateButtonTitle = selectedId === tpl.id
              ? selectedTemplateLabel
              : selectTemplateLabel;
            const defaultTemplateReadonlyLabel = ts("defaultTemplateReadonlyFor", {
              name: tpl.name,
            });
            const scopeLabel = t(`scopes.${tpl.scope}`);
            const templateScopeLabel = ts("templateScopeFor", {
              name: tpl.name,
              scope: scopeLabel,
            });
            const defaultTemplateLabel = ts("defaultTemplateFor", { name: tpl.name });
            const boundCharactersLabel = ts("boundCharactersFor", {
              count: tpl.bound_character_count,
              name: tpl.name,
            });

            return (
              <div
                key={tpl.id}
                className={cn(
                  "group flex items-center gap-2 rounded-md px-2 py-2 text-sm transition-colors",
                  selectedId === tpl.id
                    ? "bg-accent text-accent-foreground"
                    : "hover:bg-muted"
                )}
              >
                <button
                  type="button"
                  className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-sm text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                  onClick={() => {
                    onSelect(tpl.id);
                    onItemClick?.();
                  }}
                  aria-current={selectedId === tpl.id ? "true" : undefined}
                  aria-label={selectTemplateLabel}
                  title={templateButtonTitle}
                >
                  <span className="min-w-0 flex-1 truncate">{tpl.name}</span>
                  {tpl.is_default && (
                    <span
                      role="img"
                      aria-label={defaultTemplateLabel}
                      title={defaultTemplateLabel}
                      className="inline-flex shrink-0 text-muted-foreground"
                    >
                      <Lock aria-hidden="true" className="size-3" />
                    </span>
                  )}
                  <Badge
                    variant="outline"
                    className="shrink-0 text-[10px]"
                    aria-label={templateScopeLabel}
                    title={templateScopeLabel}
                  >
                    {scopeLabel}
                  </Badge>
                  {tpl.bound_character_count > 0 && (
                    <span
                      role="img"
                      aria-label={boundCharactersLabel}
                      title={boundCharactersLabel}
                      className="flex shrink-0 items-center gap-0.5 text-[10px] text-muted-foreground"
                    >
                      <Users aria-hidden="true" className="size-3" />
                      {tpl.bound_character_count}
                    </span>
                  )}
                </button>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="size-6 shrink-0 p-0 opacity-100 sm:opacity-0 sm:group-hover:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100"
                      aria-label={templateActionsLabel}
                      title={templateActionsLabel}
                    >
                      <MoreHorizontal className="size-3.5" />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem
                      aria-label={duplicateTemplateLabel}
                      title={duplicateTemplateLabel}
                      onClick={() => onDuplicate(tpl.id)}
                    >
                      <Copy aria-hidden="true" className="mr-2 size-3.5" />
                      {t("duplicate")}
                    </DropdownMenuItem>
                    {tpl.is_default ? (
                      <DropdownMenuItem
                        disabled
                        aria-label={defaultTemplateReadonlyLabel}
                        title={defaultTemplateReadonlyLabel}
                      >
                        <Lock aria-hidden="true" className="mr-2 size-3.5" />
                        {t("defaultTemplateReadonly")}
                      </DropdownMenuItem>
                    ) : (
                      <DropdownMenuItem
                        variant="destructive"
                        aria-label={deleteTemplateLabel}
                        title={deleteTemplateLabel}
                        onClick={() => onDelete(tpl.id)}
                      >
                        <Trash2 aria-hidden="true" className="mr-2 size-3.5" />
                        {tc("delete")}
                      </DropdownMenuItem>
                    )}
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            );
          })}
        </div>
      </ScrollArea>
    </div>
  );
}

export function PromptSidebar(props: PromptSidebarProps) {
  const [sheetOpen, setSheetOpen] = useState(false);
  const ts = useTranslations("prompts.sidebar");
  const openSidebarLabel = ts("openSidebar");
  const sidebarTitle = ts("title");
  const sidebarDescription = ts("sheetDescription");

  return (
    <>
      {/* Desktop sidebar */}
      <div className="hidden md:flex flex-col w-60 border-r h-full shrink-0">
        <SidebarContent {...props} />
      </div>

      {/* Mobile sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetTrigger asChild className="md:hidden">
          <Button variant="ghost" size="sm" aria-label={openSidebarLabel} title={openSidebarLabel}>
            <Menu className="size-4" aria-hidden="true" />
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-72 p-0" showCloseButton={false}>
          <SidebarContent
            {...props}
            titleElement={
              <>
                <SheetTitle className="text-sm font-semibold">
                  {sidebarTitle}
                </SheetTitle>
                <SheetDescription className="sr-only">
                  {sidebarDescription}
                </SheetDescription>
              </>
            }
            onItemClick={() => setSheetOpen(false)}
          />
        </SheetContent>
      </Sheet>
    </>
  );
}
