"use client";

import { CheckIcon } from "lucide-react";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export interface PickableModel {
  id: string;
  name: string;
  family: string;
  context: string;
  price: string;
  capabilities: readonly string[];
  disabled?: boolean;
}

/**
 * assistant-ui Elements model-picker adapted to the BlackBox design tokens.
 *
 * `selectedId` is deliberately draft-only in the chat surface. The parent
 * persists it together with generation_config when the user presses Apply.
 */
export function ModelPicker({
  models,
  selectedId,
  onSelect,
  className,
  ...props
}: Omit<ComponentProps<"div">, "children" | "models" | "selectedId" | "onSelect"> & {
  models: readonly PickableModel[];
  selectedId: string;
  onSelect?: (id: string) => void;
}) {
  const families = [...new Set(models.map((model) => model.family))];

  return (
    <div
      data-slot="model-picker"
      className={cn(
        "bg-card text-card-foreground border-border/70 flex w-full flex-col gap-1 rounded-lg border p-2 shadow-sm",
        className,
      )}
      {...props}
    >
      {families.map((family) => (
        <div key={family} className="flex flex-col">
          <span className="text-muted-foreground px-2 pt-2 pb-1 font-mono text-[11px] tracking-tight">
            {family}
          </span>
          {models
            .filter((model) => model.family === family)
            .map((model) => {
              const selected = model.id === selectedId;
              return (
                <button
                  key={model.id}
                  type="button"
                  aria-pressed={selected}
                  aria-disabled={model.disabled || undefined}
                  disabled={model.disabled}
                  onClick={() => {
                    if (!model.disabled) onSelect?.(model.id);
                  }}
                  className={cn(
                    "flex items-center gap-2.5 rounded-lg px-2 py-2 text-start transition-colors outline-none focus-visible:ring-1 focus-visible:ring-ring",
                    selected ? "bg-accent" : "hover:bg-accent/60",
                    model.disabled && "cursor-not-allowed opacity-45",
                  )}
                >
                  <span className="flex size-3.5 shrink-0 items-center justify-center">
                    {selected ? (
                      <CheckIcon className="text-foreground/70 size-3.5" aria-hidden="true" />
                    ) : null}
                  </span>

                  <span className="flex min-w-0 flex-1 flex-col gap-1">
                    <span className="truncate text-[13.5px]">{model.name}</span>
                    <span className="flex flex-wrap gap-1">
                      {model.capabilities.map((capability) => (
                        <span
                          key={capability}
                          className="bg-muted text-muted-foreground rounded px-1 py-px font-mono text-[10px]"
                        >
                          {capability}
                        </span>
                      ))}
                    </span>
                  </span>

                  <span className="flex shrink-0 flex-col items-end gap-1">
                    <span className="text-muted-foreground font-mono text-[10px] tabular-nums">
                      {model.context}
                    </span>
                    <span className="text-muted-foreground/70 font-mono text-[10px] tabular-nums">
                      {model.price}
                    </span>
                  </span>
                </button>
              );
            })}
        </div>
      ))}
    </div>
  );
}
