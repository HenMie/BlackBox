"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

type CollectionLoader<T> = () => Promise<T[]>;
type CollectionTransform<TSource, TItem> = (items: readonly TSource[]) => TItem[];

function resolveCollectionErrorMessage(error: unknown) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return "Request failed";
}

export function useSessionScopedCollection<TSource, TItem>(
  load: CollectionLoader<TSource>,
  transform: CollectionTransform<TSource, TItem>,
) {
  const [items, setItems] = useState<TItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const requestSeqRef = useRef(0);

  const refresh = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError("");
    try {
      const data = await load();
      if (requestSeqRef.current !== requestSeq) return;
      setItems(transform(data));
    } catch (requestError) {
      if (requestSeqRef.current !== requestSeq) return;
      setError(resolveCollectionErrorMessage(requestError));
    } finally {
      if (requestSeqRef.current === requestSeq) {
        setLoading(false);
      }
    }
  }, [load, transform]);

  useEffect(() => {
    const reset = () => {
      requestSeqRef.current += 1;
      setItems([]);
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
    () => ({ items, loading, error, refresh }),
    [items, loading, error, refresh],
  );
}
