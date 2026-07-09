"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { TriangleAlert } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

interface ConfirmDeleteDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  name: string;
  onConfirm: () => void | Promise<void>;
  loading?: boolean;
}

export function ConfirmDeleteDialog({
  open,
  onOpenChange,
  name,
  onConfirm,
  loading = false,
}: ConfirmDeleteDialogProps) {
  const t = useTranslations("character");
  const tc = useTranslations("common");
  const [typedName, setTypedName] = useState("");

  const isMatch = typedName === name;
  const confirmLabel = loading ? tc("deleting") : t("confirmDeleteFor", { name });

  function handleOpenChange(nextOpen: boolean) {
    if (!nextOpen && loading) return;
    if (!nextOpen) {
      setTypedName("");
    }
    onOpenChange(nextOpen);
  }

  return (
    <AlertDialog open={open} onOpenChange={handleOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <div className="mx-auto flex size-12 items-center justify-center rounded-full bg-destructive/10 mb-2">
            <TriangleAlert aria-hidden="true" className="size-6 text-destructive" />
          </div>
          <AlertDialogTitle className="text-center">
            {t("deleteCharacterFor", { name })}
          </AlertDialogTitle>
          <AlertDialogDescription className="text-center">
            {t("deleteConfirmDetail", { name })}
          </AlertDialogDescription>
        </AlertDialogHeader>

        <div className="space-y-2 py-2">
          <Label htmlFor="confirm-name" className="text-sm text-muted-foreground">
            {t("typeNameToConfirm", { name })}
          </Label>
          <Input
            id="confirm-name"
            value={typedName}
            onChange={(e) => setTypedName(e.target.value)}
            placeholder={name}
            autoComplete="off"
            autoFocus
            disabled={loading}
          />
        </div>

        <AlertDialogFooter>
          <AlertDialogCancel type="button" disabled={loading} title={tc("cancel")}>
            {tc("cancel")}
          </AlertDialogCancel>
          <Button
            type="button"
            variant="destructive"
            onClick={onConfirm}
            disabled={!isMatch || loading}
            aria-busy={loading}
            title={confirmLabel}
          >
            {confirmLabel}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
