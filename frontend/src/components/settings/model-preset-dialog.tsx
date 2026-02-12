"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Eye, EyeOff } from "lucide-react";
import {
  type ModelPreset,
  type ModelPresetCreate,
  type ModelPresetUpdate,
  createModelPreset,
  updateModelPreset,
  decryptPresetKey,
} from "@/hooks/use-model-presets";

const PROVIDERS = [
  { key: "openai", label: "OpenAI" },
  { key: "gemini", label: "Gemini" },
  { key: "claude", label: "Claude" },
  { key: "novelai", label: "NovelAI" },
] as const;

const PRESET_TYPES = [
  { key: "text", labelKey: "typeText" },
  { key: "embedding", labelKey: "typeEmbedding" },
  { key: "image_generation", labelKey: "typeImageGeneration" },
] as const;

interface ModelPresetDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  preset: ModelPreset | null;
  onSaved: () => void;
}

export function ModelPresetDialog({
  open,
  onOpenChange,
  preset,
  onSaved,
}: ModelPresetDialogProps) {
  const t = useTranslations("modelPresets");
  const tc = useTranslations("common");

  const [name, setName] = useState("");
  const [provider, setProvider] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [modelName, setModelName] = useState("");
  const [presetType, setPresetType] = useState("text");
  const [showKey, setShowKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [decrypted, setDecrypted] = useState(false);

  useEffect(() => {
    if (open) {
      setName(preset?.name ?? "");
      setProvider(preset?.provider ?? "");
      setBaseUrl(preset?.base_url ?? "");
      setApiKey("");
      setModelName(preset?.model_name ?? "");
      setPresetType(preset?.preset_type ?? "text");
      setShowKey(false);
      setError("");
      setDecrypted(false);
    }
  }, [open, preset]);

  function handleOpenChange(next: boolean) {
    onOpenChange(next);
  }

  async function handleDecrypt() {
    if (!preset) return;
    try {
      const result = await decryptPresetKey(preset.id);
      setApiKey(result.api_key);
      setShowKey(true);
      setDecrypted(true);
    } catch {
      // ignore
    }
  }

  async function handleSave() {
    if (!name || !provider || !modelName) return;
    setError("");
    setSaving(true);
    try {
      if (preset) {
        const body: ModelPresetUpdate = { name, provider, model_name: modelName, preset_type: presetType };
        if (baseUrl.trim()) body.base_url = baseUrl.trim();
        if (apiKey) body.api_key = apiKey;
        await updateModelPreset(preset.id, body);
      } else {
        if (!apiKey) return;
        const body: ModelPresetCreate = { name, provider, api_key: apiKey, model_name: modelName, preset_type: presetType };
        if (baseUrl.trim()) body.base_url = baseUrl.trim();
        await createModelPreset(body);
      }
      onSaved();
      onOpenChange(false);
    } catch {
      setError(preset ? t("updateFailed") : t("createFailed"));
    } finally {
      setSaving(false);
    }
  }

  const isEdit = !!preset;
  const canSave = name && provider && modelName && (isEdit || apiKey);

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{isEdit ? t("edit") : t("add")}</DialogTitle>
        </DialogHeader>

        <div className="space-y-4">
          <div className="space-y-1">
            <Label className="text-xs">{t("name")}</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} />
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("provider")}</Label>
            <Select value={provider} onValueChange={setProvider}>
              <SelectTrigger>
                <SelectValue placeholder={tc("select")} />
              </SelectTrigger>
              <SelectContent>
                {PROVIDERS.map((p) => (
                  <SelectItem key={p.key} value={p.key}>
                    {p.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("baseUrl")}</Label>
            <Input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://..."
            />
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("apiKey")}</Label>
            <div className="flex gap-2">
              <Input
                type={showKey ? "text" : "password"}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={isEdit && !decrypted ? (preset.key_hint ?? "") : "sk-..."}
                className="flex-1"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={isEdit && !decrypted ? handleDecrypt : () => setShowKey(!showKey)}
                title={showKey ? t("hideKey") : t("showKey")}
              >
                {showKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
              </Button>
            </div>
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("modelName")}</Label>
            <Input value={modelName} onChange={(e) => setModelName(e.target.value)} />
          </div>

          <div className="space-y-1">
            <Label className="text-xs">{t("type")}</Label>
            <Select value={presetType} onValueChange={setPresetType}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {PRESET_TYPES.map((pt) => (
                  <SelectItem key={pt.key} value={pt.key}>
                    {t(pt.labelKey)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {error && <p className="text-xs text-destructive">{error}</p>}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {tc("cancel")}
          </Button>
          <Button onClick={handleSave} disabled={saving || !canSave}>
            {saving ? tc("saving") : tc("save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
