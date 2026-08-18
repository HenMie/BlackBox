"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { api, ApiError } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

export type HindsightCredentialStatus = "configured" | "missing";

export interface HindsightModelDisplayConfig {
  enabled: boolean;
  provider: string;
  model: string | null;
  base_url: string | null;
  credential_status: HindsightCredentialStatus;
}

export interface AdminHindsightConfig {
  version: string;
  configuration_source: "environment";
  changes_require_restart: boolean;
  fail_on_extraction_errors: boolean;
  runtime_status: string;
  llm: HindsightModelDisplayConfig;
  embeddings: HindsightModelDisplayConfig;
  reranker: HindsightModelDisplayConfig;
}

function errorMessage(error: unknown) {
  if (error instanceof ApiError || error instanceof Error) {
    return error.message || "Request failed";
  }
  return "Request failed";
}

export function useAdminHindsightConfig() {
  const [config, setConfig] = useState<AdminHindsightConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const requestSeqRef = useRef(0);

  const refresh = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError("");
    try {
      const next = await api<AdminHindsightConfig>("/v1/admin/hindsight-config");
      if (requestSeqRef.current === requestSeq) {
        setConfig(next);
      }
    } catch (requestError) {
      if (requestSeqRef.current === requestSeq) {
        setError(errorMessage(requestError));
      }
    } finally {
      if (requestSeqRef.current === requestSeq) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const reset = () => {
      requestSeqRef.current += 1;
      setConfig(null);
      setError("");
      if (getAccessToken()) {
        void refresh();
      } else {
        setLoading(false);
      }
    };
    const unregister = registerSessionReset(reset);
    void refresh();

    return () => {
      requestSeqRef.current += 1;
      unregister();
    };
  }, [refresh]);

  return useMemo(
    () => ({ config, loading, error, refresh }),
    [config, loading, error, refresh],
  );
}
