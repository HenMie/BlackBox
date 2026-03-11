"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export interface RegistrationStatus {
  allow_public_registration: boolean;
}

export function useRegistrationStatus() {
  const [allowPublicRegistration, setAllowPublicRegistration] =
    useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    (async () => {
      try {
        const response = await api<RegistrationStatus>(
          "/v1/auth/register-status",
          { skipAuth: true },
        );
        if (!active) return;
        setAllowPublicRegistration(response.allow_public_registration);
      } catch {
        if (!active) return;
        setAllowPublicRegistration(true);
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

  return { allowPublicRegistration, loading };
}
