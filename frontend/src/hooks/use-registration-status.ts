"use client";

import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";

export interface RegistrationStatus {
  allow_public_registration: boolean;
}

export function useRegistrationStatus() {
  const [allowPublicRegistration, setAllowPublicRegistration] =
    useState<boolean | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    (async () => {
      setError("");
      try {
        const response = await api<RegistrationStatus>(
          "/v1/auth/register-status",
          { skipAuth: true },
        );
        if (!active) return;
        setAllowPublicRegistration(response.allow_public_registration);
      } catch (err) {
        if (!active) return;
        setAllowPublicRegistration(null);
        if (err instanceof ApiError) {
          setError(err.message || "Request failed");
        } else if (err instanceof Error && err.message.trim()) {
          setError(err.message);
        } else {
          setError("Request failed");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    })();

    return () => {
      active = false;
    };
  }, []);

  return { allowPublicRegistration, loading, error };
}
