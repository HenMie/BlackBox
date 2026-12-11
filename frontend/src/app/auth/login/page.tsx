"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Eye, EyeOff } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { MOTION_DURATION, MOTION_EASE, collapseVariants } from "@/components/motion";
import { api, ApiError } from "@/lib/api";
import {
  getTokenRole,
  getUserRole,
  isAuthenticated,
  logoutSession,
  revokeRefreshToken,
  setTokens,
} from "@/lib/auth";
import { resolveLoginErrorKey } from "@/lib/login-error";
import { AuthInlineAlert } from "@/components/auth-inline-alert";

export default function LoginPage() {
  const router = useRouter();
  const t = useTranslations("auth");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) return;
    if (getUserRole() === "admin") {
      router.replace("/admin");
    } else {
      void logoutSession();
    }
  }, [router]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const data = await api<{
        access_token: string;
        refresh_token: string;
      }>("/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
        skipAuth: true,
      });

      if (getTokenRole(data.access_token) !== "admin") {
        void revokeRefreshToken(data.refresh_token);
        setError(t("adminRoleRequired"));
        return;
      }

      setTokens(data.access_token, data.refresh_token);
      router.push("/admin");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(t(resolveLoginErrorKey(err)));
      } else {
        setError(t("loginFailed"));
      }
    } finally {
      setLoading(false);
    }
  }

  const passwordToggleLabel = showPassword ? t("hidePassword") : t("showPassword");

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: MOTION_DURATION.slow, ease: MOTION_EASE.out }}
    >
      <Card className="rounded-[1.75rem] border-paper-border/35 bg-paper shadow-none">
        <CardHeader className="space-y-3 pb-4 text-left">
          <div className="space-y-2">
            <CardTitle className="text-[1.65rem] font-semibold tracking-tight">{t("login")}</CardTitle>
            <CardDescription className="max-w-sm leading-6">{t("loginDesc")}</CardDescription>
          </div>
        </CardHeader>
        <form onSubmit={handleSubmit}>
          <CardContent className="space-y-5 pt-2">
            <AnimatePresence>
              {error ? (
                <motion.div
                  variants={collapseVariants}
                  initial="initial"
                  animate="animate"
                  exit="exit"
                  transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
                >
                  <AuthInlineAlert title={t("loginErrorTitle")} detail={error} />
                </motion.div>
              ) : null}
            </AnimatePresence>
            <div className="space-y-2">
              <Label htmlFor="email" className="text-sm font-medium text-foreground/90">
                {t("email")}
              </Label>
              <Input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                placeholder={t("emailPlaceholder")}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="h-11 rounded-[0.875rem]"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password" className="text-sm font-medium text-foreground/90">
                {t("password")}
              </Label>
              <div className="relative">
                <Input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                  className="h-11 rounded-[0.875rem] pr-12"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-1.5 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-gold-soft hover:text-foreground"
                  aria-label={passwordToggleLabel}
                  title={passwordToggleLabel}
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
            </div>
          </CardContent>
          <CardFooter className="flex flex-col items-start gap-3 pt-4">
            <Button
              type="submit"
              className={cn("h-11 w-full rounded-full text-sm font-semibold", loading && "opacity-90")}
              disabled={loading}
            >
              {loading ? t("signingIn") : t("signIn")}
            </Button>
            <p className="text-xs leading-6 text-muted-foreground">{t("adminOnlyNotice")}</p>
          </CardFooter>
        </form>
      </Card>
    </motion.div>
  );
}
