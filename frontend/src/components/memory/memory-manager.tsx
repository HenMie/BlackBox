"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useCharacters } from "@/hooks/use-characters";
import { MEMORY_TABLES } from "@/hooks/use-memory";
import { MemoryTableView } from "@/components/memory/memory-table-view";
import { MemoryAuditLog } from "@/components/memory/memory-audit-log";
import { MemoryVisibilityConfig } from "@/components/memory/memory-visibility-config";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Separator } from "@/components/ui/separator";
import { Label } from "@/components/ui/label";
import { TableFillButton } from "@/components/memory/table-fill-button";

const TABLE_KEY_TO_I18N: Record<string, string> = {
  world_anchor: "worldAnchor",
  mental_state: "mentalState",
  characters: "characters",
  tasks: "tasks",
  chat_summaries: "chatSummaries",
  events: "events",
};

export function MemoryManager() {
  const t = useTranslations("memory");
  const tc = useTranslations("common");
  const { characters, loading: charsLoading } = useCharacters();
  const [selectedCharacterId, setSelectedCharacterId] = useState<string>("");

  return (
    <div className="space-y-6">
      {/* Description */}
      <p className="text-sm text-muted-foreground">{t("manageMemoryDesc")}</p>

      {/* Character selector */}
      <div className="space-y-1.5">
        <Label>{t("selectCharacter")}</Label>
        <Select value={selectedCharacterId} onValueChange={setSelectedCharacterId}>
          <SelectTrigger className="w-full sm:w-[280px]">
            <SelectValue placeholder={charsLoading ? tc("loading") : tc("select")} />
          </SelectTrigger>
          <SelectContent>
            {characters.map((char) => (
              <SelectItem key={char.id} value={char.id}>
                {char.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {!selectedCharacterId ? (
        <p className="text-sm text-muted-foreground py-4">{t("noCharacterSelected")}</p>
      ) : (
        <>
          <div className="flex items-center gap-2">
            <TableFillButton characterId={selectedCharacterId} />
          </div>

          {/* Memory tables tabs */}
          <Tabs defaultValue={MEMORY_TABLES[0].key}>
            <TabsList className="w-full flex-wrap">
              {MEMORY_TABLES.map((table) => (
                <TabsTrigger key={table.key} value={table.key}>
                  {t(TABLE_KEY_TO_I18N[table.key] ?? table.key)}
                </TabsTrigger>
              ))}
            </TabsList>

            {MEMORY_TABLES.map((table) => (
              <TabsContent key={table.key} value={table.key}>
                <MemoryTableView
                  tableName={table.key}
                  characterId={selectedCharacterId}
                />
              </TabsContent>
            ))}
          </Tabs>

          <Separator />

          {/* Audit Log section */}
          <section className="space-y-3">
            <h2 className="text-lg font-medium">{t("auditLog")}</h2>
            <MemoryAuditLog characterId={selectedCharacterId} />
          </section>

          <Separator />

          {/* Visibility Config section */}
          <section className="space-y-3">
            <h2 className="text-lg font-medium">{t("visibility")}</h2>
            <MemoryVisibilityConfig characterId={selectedCharacterId} />
          </section>
        </>
      )}
    </div>
  );
}
