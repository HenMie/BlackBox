"use client";

import type { ComponentProps } from "react";
import { CheckIcon } from "lucide-react";
import { CommandItem } from "@/components/ui/command";
import { cn } from "@/lib/utils";

export interface PickableModel {
  id: string;
  name: string;
  model: string;
  family: string;
  context: string;
  output: string;
  price: string;
  capabilities: readonly string[];
  disabled?: boolean;
}

export function ModelPicker({
  models,
  selectedId,
  onSelect,
  className,
  ...props
}: Omit<
  ComponentProps<"div">,
  "children" | "models" | "selectedId" | "onSelect"
> & {
  models: readonly PickableModel[];
  selectedId?: string;
  onSelect?: (id: string) => void;
}) {
  const families = [...new Set(models.map((model) => model.family))];

  return (
    <div
      data-slot="model-picker"
      className={cn(
        "flex w-full flex-col gap-1 p-1",
        className,
      )}
      role="listbox"
      {...props}
    >
      {families.map((family) => (
        <div key={family} className="flex flex-col">
          <span className="px-2.5 pb-1 pt-2 text-[11px] font-medium text-muted-foreground">
            {family}
          </span>
          {models
            .filter((model) => model.family === family)
            .map((model) => {
              const selected = model.id === selectedId;
              return (
                <CommandItem
                  key={model.id}
                  value={model.id}
                  keywords={[model.name, model.model, model.family]}
                  aria-selected={selected}
                  aria-label={model.name}
                  disabled={model.disabled}
                  onSelect={() => onSelect?.(model.id)}
                  className={cn(
                    "flex min-h-16 cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-start outline-none transition-colors data-[disabled=true]:cursor-not-allowed data-[disabled=true]:opacity-45",
                    selected
                      ? "bg-accent text-accent-foreground"
                      : "hover:bg-accent/65",
                  )}
                >
                  <span className="flex size-3.5 shrink-0 items-center justify-center">
                    {selected && (
                      <CheckIcon className="fade-in zoom-in-90 animate-in text-foreground/70 size-3.5 duration-200" />
                    )}
                  </span>

                  <span className="flex min-w-0 flex-1 flex-col gap-1.5">
                    <span className="min-w-0">
                      <span className="block truncate text-[13px] font-medium">{model.name}</span>
                      <span className="block truncate font-mono text-[10px] text-muted-foreground">{model.model}</span>
                    </span>
                    <span className="flex flex-wrap gap-1">
                      {model.capabilities.map((capability) => (
                        <span
                          key={capability}
                          className="rounded border border-border/65 bg-background/60 px-1 py-px font-mono text-[9px] leading-4 text-muted-foreground"
                        >
                          {capability}
                        </span>
                      ))}
                    </span>
                  </span>

                  <span className="flex shrink-0 flex-col items-end gap-1 font-mono text-[10px] tabular-nums text-muted-foreground">
                    <span>{model.context}</span>
                    <span>{model.output}</span>
                    <span className="text-muted-foreground/75">{model.price}</span>
                  </span>
                </CommandItem>
              );
            })}
        </div>
      ))}
    </div>
  );
}
