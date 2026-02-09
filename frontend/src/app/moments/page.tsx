"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

/** Redirect /moments to /social (moments tab) */
export default function MomentsRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/social");
  }, [router]);
  return null;
}
