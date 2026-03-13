"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Eye, EyeOff, MessageSquare } from "lucide-react";
import { motion, AnimatePresence, MotionConfig } from "framer-motion";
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
import { setTokens } from "@/lib/auth";
import { useRegistrationStatus } from "@/hooks/use-registration-status";
import { resolveLoginErrorKey } from "@/lib/login-error";

export default function LoginPage() {
  const router = useRouter();
  const t = useTranslations("auth");
  const {
    allowPublicRegistration,
    loading: registrationStatusLoading,
    error: registrationStatusError,
  } =
    useRegistrationStatus();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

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

      setTokens(data.access_token, data.refresh_token);
      router.push("/");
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
            <MessageSquare className="size-6 text-primary" />
          </div>
        </div>
        <div>
          <CardTitle className="text-xl font-bold">{t("login")}</CardTitle>
          <CardDescription className="mt-1">{t("loginDesc")}</CardDescription>
        </div>
      </CardHeader>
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
                className="rounded-xl bg-destructive/10 border border-destructive/20 p-3 text-sm text-destructive animate-[shake_0.4s_ease-in-out]"
                style={{ animationIterationCount: 1 }}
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
              className="h-11 rounded-xl transition-all duration-200 focus:scale-[1.01]"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="password" className="text-sm font-medium">{t("password")}</Label>
            <div className="relative">
              <Input
                id="password"
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
                className="h-11 rounded-xl pr-10 transition-all duration-200 focus:scale-[1.01]"
              />
              <motion.button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors"
                aria-label={showPassword ? "Hide password" : "Show password"}
                whileTap={{ scale: 0.9, rotate: 15 }}
                transition={{ duration: 0.15 }}
              >
                {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
              </motion.button>
            </div>
          </div>
        </CardContent>
        <CardFooter className="flex flex-col gap-4 pt-2">
          <Button
            type="submit"
            className={cn("w-full h-11 rounded-xl font-semibold shadow-sm", loading && "animate-pulse")}
            disabled={loading}
          >
            {loading ? t("signingIn") : t("signIn")}
          </Button>
          {!registrationStatusLoading ? (
            registrationStatusError ? (
              <p className="text-sm text-muted-foreground">
                {t("registrationStatusUnavailableNotice")}
              </p>
            ) : allowPublicRegistration ? (
              <p className="text-sm text-muted-foreground">
                {t("noAccount")}{" "}
                <Link href="/auth/register" className="text-primary font-medium hover:underline">
                  {t("register")}
                </Link>
              </p>
            ) : (
              <p className="text-sm text-muted-foreground">
                {t("registrationClosedNotice")}
              </p>
            )
          ) : null}
        </CardFooter>
      </form>
    </Card>
    </motion.div>
    </MotionConfig>
  );
}
