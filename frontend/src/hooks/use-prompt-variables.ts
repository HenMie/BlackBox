"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

// --- Types ---

export interface VariableParameter {
  name: string;
  type: "int" | "str";
  default: string;
  description_key: string;
  min_value?: number | null;
  max_value?: number | null;
}

export interface Variable {
  key: string;
  full_key: string;
  description_key: string;
  scopes: string[];
  parameters: VariableParameter[] | null;
}

export interface VariableNamespace {
  namespace: string;
  description_key: string;
  variables: Variable[];
}

interface VariableCatalog {
  namespaces: VariableNamespace[];
}

// --- Hook ---

export function usePromptVariables(scope?: string) {
  const [namespaces, setNamespaces] = useState<VariableNamespace[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (scope) params.set("scope", scope);
      const qs = params.toString();
      const data = await api<VariableCatalog>(
        `/v1/prompts/variables${qs ? `?${qs}` : ""}`
      );
      setNamespaces(data.namespaces);
    } catch (e) {
      setError(e instanceof Error ? e : new Error("Failed to load variables"));
      setNamespaces([]);
    } finally {
      setLoading(false);
    }
  }, [scope]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { namespaces, loading, error, refresh };
}
