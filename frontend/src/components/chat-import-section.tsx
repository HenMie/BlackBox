"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Upload } from "lucide-react";
import { api } from "@/lib/api";
import { useUserProfiles } from "@/hooks/use-user-profiles";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface ConversationItem {
  id: string;
  title: string;
}

interface ImportResult {
  imported_count: number;
  skipped_count: number;
}

const NEW_CONVERSATION = "__new__";

export function ChatImportSection({ characterId }: { characterId: string }) {
  const t = useTranslations("character");
  const tProfile = useTranslations("userProfile");
  const { profiles } = useUserProfiles();
  const [format, setFormat] = useState<"sillytavern" | "lobehub">("sillytavern");
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [targetId, setTargetId] = useState(NEW_CONVERSATION);
  const [importing, setImporting] = useState(false);
  const [result, setResult] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const fetchConversations = useCallback(async () => {
    try {
      const data = await api<ConversationItem[]>(
        `/v1/conversations?character_id=${characterId}`
      );
      setConversations(data);
    } catch {
      setConversations([]);
    }
  }, [characterId]);

  useEffect(() => {
    fetchConversations();
  }, [fetchConversations]);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    // Reset file input so the same file can be re-selected
    e.target.value = "";

    setImporting(true);
    setResult(null);

    try {
      let convId = targetId;

      // Create a new conversation if needed
      if (convId === NEW_CONVERSATION) {
        const defaultProfile = profiles.find((p) => p.is_default) ?? profiles[0];
        if (!defaultProfile) {
          setResult({
            type: "error",
            text: tProfile("noProfiles"),
          });
          return;
        }
        const created = await api<{ id: string }>("/v1/conversations", {
          method: "POST",
          body: JSON.stringify({
            character_id: characterId,
            user_profile_id: defaultProfile.id,
          }),
        });
        convId = created.id;
      }

      const formData = new FormData();
      formData.append("file", file);

      const res = await api<ImportResult>(
        `/v1/conversations/${convId}/import?format=${format}`,
        { method: "POST", body: formData }
      );

      setResult({
        type: "success",
        text: t("importSuccess", { count: res.imported_count, skipped: res.skipped_count }),
      });
      // Refresh conversation list after successful import
      fetchConversations();
    } catch (err) {
      setResult({
        type: "error",
        text: `${t("importFailed")}: ${err instanceof Error ? err.message : String(err)}`,
      });
    } finally {
      setImporting(false);
    }
  };

  const accept = format === "sillytavern" ? ".jsonl" : ".json";

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-sm">{t("chatImport")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-xs text-muted-foreground">{t("chatImportDesc")}</p>

        {/* Format */}
        <div className="space-y-1">
          <Label>{t("importFormat")}</Label>
          <Select value={format} onValueChange={(v) => setFormat(v as "sillytavern" | "lobehub")}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="sillytavern">SillyTavern (.jsonl)</SelectItem>
              <SelectItem value="lobehub">LobeHub (.json)</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {/* Target conversation */}
        <div className="space-y-1">
          <Label>{t("importTarget")}</Label>
          {conversations.length === 0 ? (
            <p className="text-xs text-muted-foreground">{t("importNoConversations")}</p>
          ) : (
            <Select value={targetId} onValueChange={setTargetId}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={NEW_CONVERSATION}>{t("importNewConversation")}</SelectItem>
                {conversations.map((c) => (
                  <SelectItem key={c.id} value={c.id}>
                    {c.title || c.id.slice(0, 8)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
        </div>

        {/* Upload */}
        <input
          ref={fileRef}
          type="file"
          accept={accept}
          className="hidden"
          onChange={handleFileChange}
        />
        <Button
          variant="outline"
          className="w-full"
          disabled={importing}
          onClick={() => fileRef.current?.click()}
        >
          <Upload className="size-4 mr-2" />
          {importing ? t("importUploading") : t("importSelectFile")}
        </Button>

        {result && (
          <p className={`text-sm ${result.type === "success" ? "text-green-600" : "text-destructive"}`}>
            {result.text}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
