"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Eye, EyeOff, UserPlus } from "lucide-react";
import { motion, AnimatePresence, MotionConfig } from "framer-motion";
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
  } =
    useRegistrationStatus();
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

  return (
    <MotionConfig reducedMotion="user">
    <motion.div
      initial={{ opacity: 0, y: 16, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: MOTION_DURATION.slow, ease: MOTION_EASE.out }}
    >
    <Card className="glass-panel shadow-2xl shadow-black/20">
      <CardHeader className="text-center space-y-3 pb-2">
        <div className="flex justify-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10">
            <UserPlus className="size-6 text-primary" />
          </div>
        </div>
        <div>
          <CardTitle className="text-xl font-bold">
            {registrationStatusError
              ? t("registrationStatusUnavailableTitle")
              : allowPublicRegistration === false
              ? t("registrationClosedTitle")
              : t("register")}
          </CardTitle>
          <CardDescription className="mt-1">
            {registrationStatusError
              ? t("registrationStatusUnavailableDesc")
              : allowPublicRegistration === false
              ? t("registrationClosedDesc")
              : t("registerDesc")}
          </CardDescription>
        </div>
      </CardHeader>
      {registrationStatusLoading ? (
          <CardContent className="space-y-4 pt-2">
            <Skeleton className="h-11 w-full rounded-xl" />
            <Skeleton className="h-11 w-full rounded-xl" />
            <Skeleton className="h-11 w-full rounded-xl" />
          </CardContent>
      ) : registrationStatusError ? (
        <CardFooter className="flex flex-col gap-4 pt-2">
          <p className="text-center text-sm text-muted-foreground">
            {t("registrationStatusUnavailableNotice")}
          </p>
          <Button asChild className="w-full h-11 rounded-xl font-semibold shadow-sm">
            <Link href="/auth/login">{t("signIn")}</Link>
          </Button>
        </CardFooter>
      ) : allowPublicRegistration === false ? (
        <CardFooter className="flex flex-col gap-4 pt-2">
          <p className="text-center text-sm text-muted-foreground">
            {t("registrationClosedLoginHint")}
          </p>
          <Button asChild className="w-full h-11 rounded-xl font-semibold shadow-sm">
            <Link href="/auth/login">{t("signIn")}</Link>
          </Button>
        </CardFooter>
      ) : (
        <form onSubmit={handleSubmit}>
          <CardContent className="space-y-4 pt-2">
            <AnimatePresence>
              {error && (
                <motion.div
                  variants={collapseVariants}
                  initial="initial"
                  animate="animate"
                  exit="exit"
                  transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE.out }}
                  role="alert"
                  className="rounded-xl bg-destructive/10 border border-destructive/20 p-3 text-sm text-destructive"
                >
                  {error}
                </motion.div>
              )}
            </AnimatePresence>
            <div className="space-y-2">
              <Label htmlFor="email" className="text-sm font-medium">{t("email")}</Label>
              <Input
                id="email"
                type="email"
                placeholder={t("emailPlaceholder")}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="h-11 rounded-xl"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="username" className="text-sm font-medium">{t("username")}</Label>
              <Input
                id="username"
                type="text"
                placeholder={t("usernamePlaceholder")}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                maxLength={100}
                className="h-11 rounded-xl"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password" className="text-sm font-medium">{t("password")}</Label>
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
                  className="h-11 rounded-xl pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
            </div>
          </CardContent>
          <CardFooter className="flex flex-col gap-4 pt-2">
            <Button
              type="submit"
              className="w-full h-11 rounded-xl font-semibold shadow-sm"
              disabled={loading}
            >
              {loading ? t("creatingAccount") : t("createAccount")}
            </Button>
            <p className="text-sm text-muted-foreground">
              {t("hasAccount")}{" "}
              <Link href="/auth/login" className="text-primary font-medium hover:underline">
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
