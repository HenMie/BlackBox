"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { AlertCircle, Eye, EyeOff, Sparkles } from "lucide-react";
import { motion, AnimatePresence, MotionConfig } from "framer-motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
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
import { setTokens } from "@/lib/auth";
import { useRegistrationStatus } from "@/hooks/use-registration-status";
import { resolveRegisterErrorKey } from "@/lib/login-error";

export default function RegisterPage() {
  const router = useRouter();
  const t = useTranslations("auth");
  const {
    allowPublicRegistration,
    loading: registrationStatusLoading,
    error: registrationStatusError,
  } = useRegistrationStatus();
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (allowPublicRegistration === false) {
      setError(t("registrationDisabled"));
      return;
    }
    setError("");
    setLoading(true);

    try {
      const data = await api<{
        access_token: string;
        refresh_token: string;
      }>("/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          username,
        }),
        skipAuth: true,
      });

      setTokens(data.access_token, data.refresh_token);
      router.push("/");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(t(resolveRegisterErrorKey(err)));
      } else {
        setError(t("registerFailed"));
      }
    } finally {
      setLoading(false);
    }
  }

  const title = registrationStatusError
    ? t("registrationStatusUnavailableTitle")
    : allowPublicRegistration === false
      ? t("registrationClosedTitle")
      : t("register");
  const description = registrationStatusError
    ? t("registrationStatusUnavailableDesc")
    : allowPublicRegistration === false
      ? t("registrationClosedDesc")
      : t("registerDesc");
  const badgeVariant = registrationStatusError
    ? "destructive"
    : allowPublicRegistration === false
      ? "secondary"
      : "default";
  const badgeLabel = registrationStatusError
    ? "Unavailable"
    : allowPublicRegistration === false
      ? "Closed"
      : "Open";

  return (
    <MotionConfig reducedMotion="user">
      <motion.div
        initial={{ opacity: 0, y: 16, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: MOTION_DURATION.slow, ease: MOTION_EASE.out }}
      >
        <Card className="rounded-[2rem] border-paper-border/80 bg-paper/96 shadow-[0_24px_56px_oklch(0.31_0.03_55/0.12)]">
          <CardHeader className="space-y-4 border-b border-paper-border/65 pb-5 text-left">
            <div className="flex items-start justify-between gap-3">
              <div className="space-y-2">
                <div className="flex items-center gap-2">
                  <Badge variant={badgeVariant}>{badgeLabel}</Badge>
                  <span className="paper-eyebrow text-[10px] font-medium">Auth / Register</span>
                </div>
                <CardTitle className="text-2xl font-semibold">{title}</CardTitle>
                <CardDescription className="max-w-sm leading-6">{description}</CardDescription>
              </div>
              <div className="flex h-11 w-11 items-center justify-center rounded-[1rem] border border-paper-border/80 bg-primary/10 text-primary shadow-sm">
                <Sparkles className="size-5" />
              </div>
            </div>
            <div className="paper-note rounded-[1.4rem] px-4 py-3 text-sm leading-6 text-muted-foreground">
              {t("registerDesc")}
            </div>
          </CardHeader>
          {registrationStatusLoading ? (
            <CardContent className="space-y-4 pt-5">
              <Skeleton className="h-12 w-full rounded-[1.2rem]" />
              <Skeleton className="h-12 w-full rounded-[1.2rem]" />
              <Skeleton className="h-12 w-full rounded-[1.2rem]" />
            </CardContent>
          ) : registrationStatusError ? (
            <CardFooter className="flex flex-col gap-4 pt-5">
              <div className="space-y-1 text-center text-sm leading-6 text-muted-foreground">
                <p>{t("registerDesc")}</p>
                <p>{t("registrationStatusUnavailableNotice")}</p>
              </div>
              <Button asChild className="h-12 w-full text-sm font-semibold">
                <Link href="/auth/login">{t("signIn")}</Link>
              </Button>
            </CardFooter>
          ) : allowPublicRegistration === false ? (
            <CardFooter className="flex flex-col gap-4 pt-5">
              <div className="space-y-1 text-center text-sm leading-6 text-muted-foreground">
                <p>{t("registerDesc")}</p>
                <p>{t("registrationClosedLoginHint")}</p>
              </div>
              <Button asChild className="h-12 w-full text-sm font-semibold">
                <Link href="/auth/login">{t("signIn")}</Link>
              </Button>
            </CardFooter>
          ) : (
            <form onSubmit={handleSubmit}>
              <CardContent className="space-y-5 pt-5">
                <AnimatePresence>
                  {error && (
                    <motion.div
                      variants={collapseVariants}
                      initial="initial"
                      animate="animate"
                      exit="exit"
                      transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
                      role="alert"
                      className="rounded-[1.4rem] border border-destructive/25 bg-destructive/10 px-4 py-3 text-sm text-destructive shadow-[inset_0_1px_0_oklch(1_0_0/0.3)]"
                    >
                      <div className="flex items-start gap-2.5">
                        <AlertCircle className="mt-0.5 size-4 shrink-0" />
                        <span>{error}</span>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
                <div className="space-y-2.5">
                  <Label htmlFor="email" className="text-sm font-medium text-foreground/90">
                    {t("email")}
                  </Label>
                  <Input
                    id="email"
                    type="email"
                    placeholder={t("emailPlaceholder")}
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    className="h-12 rounded-[1.2rem]"
                  />
                </div>
                <div className="space-y-2.5">
                  <Label htmlFor="username" className="text-sm font-medium text-foreground/90">
                    {t("username")}
                  </Label>
                  <Input
                    id="username"
                    type="text"
                    placeholder={t("usernamePlaceholder")}
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    required
                    maxLength={100}
                    className="h-12 rounded-[1.2rem]"
                  />
                </div>
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-3">
                    <Label htmlFor="password" className="text-sm font-medium text-foreground/90">
                      {t("password")}
                    </Label>
                    <span className="text-xs text-muted-foreground">{showPassword ? "Hide password" : "Show password"}</span>
                  </div>
                  <div className="relative">
                    <Input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      placeholder={t("passwordHint")}
                      minLength={8}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      autoComplete="new-password"
                      className="h-12 rounded-[1.2rem] pr-12"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full p-2 text-muted-foreground transition-colors hover:bg-gold-soft hover:text-foreground"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                    </button>
                  </div>
                </div>
              </CardContent>
              <CardFooter className="flex flex-col gap-4 border-t border-paper-border/65 pt-5">
                <Button
                  type="submit"
                  className="h-12 w-full text-sm font-semibold tracking-[0.02em]"
                  disabled={loading}
                >
                  {loading ? t("creatingAccount") : t("createAccount")}
                </Button>
                <p className="text-sm leading-6 text-muted-foreground">
                  {t("hasAccount")}{" "}
                  <Link href="/auth/login" className="font-medium text-primary hover:underline">
                    {t("signIn")}
                  </Link>
                </p>
              </CardFooter>
            </form>
          )}
        </Card>
      </motion.div>
    </MotionConfig>
  );
}
