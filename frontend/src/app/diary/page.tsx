"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

/** Redirect /diary to /social (diary tab) */
export default function DiaryRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/social");
  }, [router]);
  return null;
}
