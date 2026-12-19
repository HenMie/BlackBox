"use client";

import { Suspense, useCallback, useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";
import {
  Plus,
  Search,
  MoreHorizontal,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Eye,
  EyeOff,
  RefreshCw,
  Check,
  CheckCircle2,
  Ban,
  Copy,
  LogOut,
  FileWarning,
  ScrollText,
  X,
} from "lucide-react";
import { PublicRegistrationCard } from "@/components/admin/public-registration-card";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  useAdminUsers,
  adminCreateUser,
  adminUpdateUser,
  adminResetUserPassword,
  adminDeleteUser,
  adminRevokeUserSessions,
  useAdminSystemSettings,
  updateAdminSystemSettings,
  type AdminUser,
} from "@/hooks/use-admin";
import { getSessionSubject } from "@/lib/auth";
import { registerSessionReset } from "@/lib/session-reset";

const EMPTY_CREATE_FORM = { email: "", password: "", username: "", role: "user" };

function AdminUserInlineAlert({
  title,
  detail,
}: {
  title: string;
  detail: string;
}) {
  const titleId = useId();
  const detailId = useId();

  return (
    <div
      role="alert"
      aria-labelledby={titleId}
      aria-describedby={detailId}
      className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
    >
      <p id={titleId} className="sr-only">
        {title}
      </p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

function formatTimestamp(value: string | null, locale: string): string {
  if (!value) return "-";
  return new Date(value).toLocaleString(locale);
}

function resolveAdminUserActionError(error: unknown, fallback: string) {
  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }
  if (typeof error === "string" && error.trim()) {
    return error.trim();
  }
  return fallback;
}

type PendingUserAction = "role" | "status" | "edit" | "reset" | "revoke";
type PendingConfirmAction =
  | { kind: "role"; user: AdminUser; nextRole: "admin" | "user" }
  | { kind: "status"; user: AdminUser; nextStatus: "active" | "disabled" }
  | { kind: "revoke"; user: AdminUser };

function parsePositivePageParam(raw: string | null): number {
  if (!raw) return 1;
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 1;
}

function removePendingUserAction(
  current: Readonly<Record<string, PendingUserAction>>,
  userId: string,
) {
  return Object.fromEntries(
    Object.entries(current).filter(([id]) => id !== userId),
  ) as Readonly<Record<string, PendingUserAction>>;
}

function UserStatusBadge({ status }: { status: string }) {
  const tUser = useTranslations("admin.userTable");
  const isActive = status === "active";
  return (
    <Badge
      variant="outline"
      className={
        isActive
          ? "gap-1 border-moss/35 bg-moss/10 text-foreground"
          : "gap-1 border-destructive/30 bg-destructive/10 text-destructive"
      }
    >
      {isActive ? (
        <CheckCircle2 className="size-3 text-moss" aria-hidden="true" />
      ) : (
        <Ban className="size-3" aria-hidden="true" />
      )}
      {isActive ? tUser("statusActive") : tUser("statusDisabled")}
    </Badge>
  );
}

export default function AdminUsersPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-6xl px-4 py-6"><Skeleton className="h-64 w-full rounded-[1.75rem]" /></div>}>
      <AdminUsersPageInner />
    </Suspense>
  );
}

function AdminUsersPageInner() {
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const t = useTranslations("admin");
  const tUser = useTranslations("admin.userTable");
  const tAuth = useTranslations("auth");
  const tCommon = useTranslations("common");
  const tPag = useTranslations("admin.pagination");

  const initialQuery = searchParams.get("q") ?? "";
  const initialRole = searchParams.get("role") ?? "";
  const initialStatus = searchParams.get("status") ?? "";
  const initialPage = parsePositivePageParam(searchParams.get("page"));
  const currentQs = searchParams.toString();

  const [prevExternalQs, setPrevExternalQs] = useState(currentQs);
  const [pendingReplaceQs, setPendingReplaceQs] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState(initialQuery);
  const [search, setSearch] = useState(initialQuery.trim());
  const [roleFilter, setRoleFilter] = useState<string>(initialRole);
  const [statusFilter, setStatusFilter] = useState<string>(initialStatus);
  const [page, setPage] = useState(initialPage);

  if (currentQs !== prevExternalQs) {
    setPrevExternalQs(currentQs);
    if (currentQs === pendingReplaceQs) {
      setPendingReplaceQs(null);
    } else {
      setPendingReplaceQs(null);
      const nextQuery = searchParams.get("q") ?? "";
      const nextSearch = nextQuery.trim();
      const nextRole = searchParams.get("role") ?? "";
      const nextStatus = searchParams.get("status") ?? "";
      const nextPage = parsePositivePageParam(searchParams.get("page"));
      setSearchInput(nextQuery);
      setSearch(nextSearch);
      setRoleFilter(nextRole);
      setStatusFilter(nextStatus);
      setPage(nextPage);
    }
  }

  const latestFiltersRef = useRef({
    q: search,
    role: roleFilter,
    status: statusFilter,
    page,
  });

  useEffect(() => {
    latestFiltersRef.current = {
      q: search,
      role: roleFilter,
      status: statusFilter,
      page,
    };
  }, [search, roleFilter, statusFilter, page]);

  const replaceUsersQuery = useCallback(
    (
      overrides: Partial<{
        q: string;
        role: string;
        status: string;
        page: number;
      }>,
    ) => {
      const nextFilters = { ...latestFiltersRef.current, ...overrides };
      latestFiltersRef.current = nextFilters;
      const next = new URLSearchParams();
      if (nextFilters.q) next.set("q", nextFilters.q);
      if (nextFilters.role) next.set("role", nextFilters.role);
      if (nextFilters.status) next.set("status", nextFilters.status);
      if (nextFilters.page > 1) next.set("page", String(nextFilters.page));
      const nextQs = next.toString();
      setPendingReplaceQs(nextQs);
      router.replace(nextQs ? `${pathname}?${nextQs}` : pathname, { scroll: false });
    },
    [pathname, router],
  );

  useEffect(() => {
    const trimmed = searchInput.trim();
    const timer = window.setTimeout(() => {
      if (trimmed === latestFiltersRef.current.q) return;
      setSearch(trimmed);
      replaceUsersQuery({ q: trimmed, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput, replaceUsersQuery]);

  const { data, loading, error: usersError, refetch } = useAdminUsers({
    page,
    per_page: 20,
    search: search || undefined,
    role: roleFilter || undefined,
    status: statusFilter || undefined,
  });
  const {
    data: systemSettings,
    loading: systemSettingsLoading,
    error: systemSettingsError,
    refetch: refetchSystemSettings,
  } = useAdminSystemSettings();

  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState(EMPTY_CREATE_FORM);
  const [createError, setCreateError] = useState("");
  const [creating, setCreating] = useState(false);

  const [editTarget, setEditTarget] = useState<AdminUser | null>(null);
  const [editUsername, setEditUsername] = useState("");
  const [editError, setEditError] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  const [resetTarget, setResetTarget] = useState<AdminUser | null>(null);
  const [resetPassword, setResetPassword] = useState("");
  const [showResetPassword, setShowResetPassword] = useState(false);
  const [resetError, setResetError] = useState("");
  const [resetting, setResetting] = useState(false);

  const [confirmAction, setConfirmAction] = useState<PendingConfirmAction | null>(null);
  const [diagnosticsTarget, setDiagnosticsTarget] = useState<AdminUser | null>(null);
  const [copiedUserId, setCopiedUserId] = useState(false);
  const copiedTimerRef = useRef<number | null>(null);
  const [savingRegistration, setSavingRegistration] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);
  const [deleteError, setDeleteError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [pendingUserActions, setPendingUserActions] = useState<
    Readonly<Record<string, PendingUserAction>>
  >({});
  const sessionGenerationRef = useRef(0);
  const currentAdminId = getSessionSubject();
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;
  const createSubmitLabel = creating ? tCommon("creating") : tCommon("create");
  const deleteSubmitLabel = deleting ? tCommon("deleting") : tCommon("delete");
  const hasActiveFilters = Boolean(searchInput.trim() || roleFilter || statusFilter);

  useEffect(
    () =>
      registerSessionReset(() => {
        sessionGenerationRef.current += 1;
        setSearchInput("");
        setSearch("");
        setRoleFilter("");
        setStatusFilter("");
        setPage(1);
        setShowCreate(false);
        setCreateForm(EMPTY_CREATE_FORM);
        setCreateError("");
        setCreating(false);
        setEditTarget(null);
        setEditUsername("");
        setEditError("");
        setSavingEdit(false);
        setResetTarget(null);
        setResetPassword("");
        setShowResetPassword(false);
        setResetError("");
        setResetting(false);
        setConfirmAction(null);
        setDiagnosticsTarget(null);
        setCopiedUserId(false);
        setSavingRegistration(false);
        setDeleteTarget(null);
        setDeleteError("");
        setDeleting(false);
        setPendingUserActions({});
      }),
    [],
  );

  async function handleCreate(event?: React.FormEvent) {
    event?.preventDefault();
    if (
      creating ||
      !createForm.email.trim() ||
      !createForm.password ||
      !createForm.username.trim()
    ) {
      return;
    }
    const sessionGeneration = sessionGenerationRef.current;
    setCreating(true);
    setCreateError("");
    try {
      await adminCreateUser({
        email: createForm.email.trim(),
        password: createForm.password,
        username: createForm.username.trim(),
        role: createForm.role,
      });
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setShowCreate(false);
      setCreateForm(EMPTY_CREATE_FORM);
      void refetch();
      toast.success(tCommon("saved"));
    } catch (error) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      const message = resolveAdminUserActionError(error, tCommon("createFailed"));
      setCreateError(message);
      toast.error(message);
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setCreating(false);
      }
    }
  }

  function openEditDialog(user: AdminUser) {
    setEditError("");
    setEditUsername(user.username);
    setEditTarget(user);
  }

  async function handleSaveEdit(event?: React.FormEvent) {
    event?.preventDefault();
    if (!editTarget || savingEdit || !editUsername.trim()) return;
    const sessionGeneration = sessionGenerationRef.current;
    setSavingEdit(true);
    setEditError("");
    setPendingUserActions((current) => ({ ...current, [editTarget.id]: "edit" }));
    try {
      await adminUpdateUser(editTarget.id, { username: editUsername.trim() });
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setEditTarget(null);
      setEditUsername("");
      void refetch();
      toast.success(tCommon("saved"));
    } catch (error: unknown) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      const message = resolveAdminUserActionError(error, tCommon("saveFailed"));
      setEditError(message);
      toast.error(message);
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setSavingEdit(false);
        setPendingUserActions((current) => removePendingUserAction(current, editTarget.id));
      }
    }
  }

  function openResetPasswordDialog(user: AdminUser) {
    setResetError("");
    setResetPassword("");
    setShowResetPassword(false);
    setResetTarget(user);
  }

  async function handleResetPassword(event?: React.FormEvent) {
    event?.preventDefault();
    if (!resetTarget || resetting || resetPassword.length < 8) return;
    const sessionGeneration = sessionGenerationRef.current;
    setResetting(true);
    setResetError("");
    setPendingUserActions((current) => ({ ...current, [resetTarget.id]: "reset" }));
    try {
      await adminResetUserPassword(resetTarget.id, resetPassword);
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setResetTarget(null);
      setResetPassword("");
      setShowResetPassword(false);
      toast.success(tUser("passwordResetSuccess"));
    } catch (error: unknown) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      const message = resolveAdminUserActionError(error, tCommon("saveFailed"));
      setResetError(message);
      toast.error(message);
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setResetting(false);
        setPendingUserActions((current) => removePendingUserAction(current, resetTarget.id));
      }
    }
  }

  function requestToggleRole(user: AdminUser) {
    const nextRole = user.role === "admin" ? "user" : "admin";
    setConfirmAction({ kind: "role", user, nextRole });
  }

  function requestToggleStatus(user: AdminUser) {
    const nextStatus = user.status === "active" ? "disabled" : "active";
    setConfirmAction({ kind: "status", user, nextStatus });
  }

  function requestRevokeSessions(user: AdminUser) {
    setConfirmAction({ kind: "revoke", user });
  }

  function clearCopiedUserIdTimer() {
    if (copiedTimerRef.current !== null) {
      window.clearTimeout(copiedTimerRef.current);
      copiedTimerRef.current = null;
    }
  }

  useEffect(() => {
    return () => {
      clearCopiedUserIdTimer();
    };
  }, []);

  function openDiagnosticsDialog(user: AdminUser) {
    clearCopiedUserIdTimer();
    setCopiedUserId(false);
    setDiagnosticsTarget(user);
  }

  async function handleCopyUserId(id: string) {
    try {
      await navigator.clipboard.writeText(id);
      clearCopiedUserIdTimer();
      setCopiedUserId(true);
      toast.success(tCommon("copied"));
      copiedTimerRef.current = window.setTimeout(() => {
        copiedTimerRef.current = null;
        setCopiedUserId(false);
      }, 2000);
    } catch {
      toast.error(tCommon("copyFailed"));
    }
  }

  async function executeConfirmAction() {
    if (!confirmAction) return;
    const { user } = confirmAction;
    const sessionGeneration = sessionGenerationRef.current;
    setPendingUserActions((current) => ({
      ...current,
      [user.id]: confirmAction.kind,
    }));
    try {
      if (confirmAction.kind === "role") {
        await adminUpdateUser(user.id, { role: confirmAction.nextRole });
        if (sessionGeneration !== sessionGenerationRef.current) return;
        toast.success(tUser("roleUpdated"));
      } else if (confirmAction.kind === "status") {
        await adminUpdateUser(user.id, { status: confirmAction.nextStatus });
        if (sessionGeneration !== sessionGenerationRef.current) return;
        toast.success(tUser("statusUpdated"));
      } else {
        const res = await adminRevokeUserSessions(user.id);
        if (sessionGeneration !== sessionGenerationRef.current) return;
        toast.success(tUser("revokeSessionsSuccess", { count: res.revoked_count }));
      }
      setConfirmAction(null);
      void refetch();
    } catch (error: unknown) {
      if (sessionGeneration !== sessionGenerationRef.current) return;
      toast.error(resolveAdminUserActionError(error, tCommon("saveFailed")));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setPendingUserActions((current) => removePendingUserAction(current, user.id));
      }
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    const sessionGeneration = sessionGenerationRef.current;
    setDeleting(true);
    setDeleteError("");
    try {
      await adminDeleteUser(deleteTarget.id);
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setDeleteTarget(null);
      toast.success(tUser("userDeleted"));
      void refetch();
    } catch (error: unknown) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setDeleteError(resolveAdminUserActionError(error, tCommon("deleteFailed")));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setDeleting(false);
      }
    }
  }

  async function handleTogglePublicRegistration(checked: boolean) {
    const sessionGeneration = sessionGenerationRef.current;
    setSavingRegistration(true);
    try {
      await updateAdminSystemSettings({ allow_public_registration: checked });
      if (sessionGeneration !== sessionGenerationRef.current) return;

      await refetchSystemSettings();
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.success(tCommon("saved"));
    } catch (error: unknown) {
      if (sessionGeneration !== sessionGenerationRef.current) return;

      toast.error(resolveAdminUserActionError(error, tCommon("saveFailed")));
    } finally {
      if (sessionGeneration === sessionGenerationRef.current) {
        setSavingRegistration(false);
      }
    }
  }

  function openDeleteDialog(user: AdminUser) {
    setDeleteError("");
    setDeleteTarget(user);
  }

  const confirmBusy = Boolean(confirmAction && pendingUserActions[confirmAction.user.id]);

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("users")}</h1>
          <Button
            size="sm"
            onClick={() => {
              setCreateError("");
              setShowCreate(true);
            }}
            className="gap-1.5"
          >
            <Plus className="size-4" aria-hidden="true" />
            {tUser("createUser")}
          </Button>
        </div>
      </section>

      <PublicRegistrationCard
        error={systemSettingsError}
        loading={systemSettingsLoading}
        onToggle={handleTogglePublicRegistration}
        saving={savingRegistration}
        settings={systemSettings}
      />

      <section className="paper-note rounded-[1.75rem] border-transparent px-4 py-4 shadow-none">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search
              className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              placeholder={tUser("search")}
              value={searchInput}
              onChange={(e) => {
                setSearchInput(e.target.value);
                setPage(1);
              }}
              aria-label={tUser("search")}
              className="pl-9"
            />
          </div>
          <Select
            value={roleFilter || "all"}
            onValueChange={(v) => {
              const nextRole = v === "all" ? "" : v;
              setRoleFilter(nextRole);
              setPage(1);
              replaceUsersQuery({ role: nextRole, page: 1 });
            }}
          >
            <SelectTrigger className="w-[140px]" aria-label={tUser("allRoles")}>
              <SelectValue placeholder={tUser("allRoles")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tUser("allRoles")}</SelectItem>
              <SelectItem value="user">{tUser("roleUser")}</SelectItem>
              <SelectItem value="admin">{tUser("roleAdmin")}</SelectItem>
            </SelectContent>
          </Select>
          <Select
            value={statusFilter || "all"}
            onValueChange={(v) => {
              const nextStatus = v === "all" ? "" : v;
              setStatusFilter(nextStatus);
              setPage(1);
              replaceUsersQuery({ status: nextStatus, page: 1 });
            }}
          >
            <SelectTrigger className="w-[140px]" aria-label={tUser("allStatuses")}>
              <SelectValue placeholder={tUser("allStatuses")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tUser("allStatuses")}</SelectItem>
              <SelectItem value="active">{tUser("statusActive")}</SelectItem>
              <SelectItem value="disabled">{tUser("statusDisabled")}</SelectItem>
            </SelectContent>
          </Select>
          {hasActiveFilters ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="gap-1.5"
              onClick={() => {
                setSearchInput("");
                setSearch("");
                setRoleFilter("");
                setStatusFilter("");
                setPage(1);
                replaceUsersQuery({ q: "", role: "", status: "", page: 1 });
              }}
            >
              <X className="size-3.5" aria-hidden="true" />
              {tUser("clearFilters")}
            </Button>
          ) : null}
        </div>
      </section>

      {usersError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[1.25rem] border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <span>{usersError}</span>
          <Button variant="outline" size="sm" onClick={() => void refetch()} className="gap-1.5">
            <RefreshCw className="size-3.5" aria-hidden="true" />
            {tCommon("retry")}
          </Button>
        </div>
      ) : null}

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardContent className="p-0">
          {loading ? (
            <div className="space-y-3 p-4">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : !data?.items.length ? (
            <div className="py-12 text-center">
              <p className="text-sm font-medium text-foreground">{tUser("noUsers")}</p>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                {tUser("noUsersHint")}
              </p>
            </div>
          ) : (
            <>
              <div className="hidden overflow-x-auto md:block">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-paper-border/60 text-left text-muted-foreground">
                      <th className="px-4 py-3 font-medium">{tUser("email")}</th>
                      <th className="px-4 py-3 font-medium">{tUser("username")}</th>
                      <th className="px-4 py-3 font-medium">{tUser("role")}</th>
                      <th className="px-4 py-3 font-medium">{tUser("status")}</th>
                      <th className="px-4 py-3 font-medium">{tUser("createdAt")}</th>
                      <th className="px-4 py-3 font-medium">{tUser("lastOnlineAt")}</th>
                      <th className="px-4 py-3 text-right font-medium">{tUser("actions")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((user) => {
                      const isSelf = Boolean(currentAdminId && user.id === currentAdminId);
                      return (
                        <tr
                          key={user.id}
                          className="border-b border-paper-border/45 transition-colors hover:bg-paper-muted/35"
                        >
                          <td className="px-4 py-4 font-medium">
                            <div className="flex flex-wrap items-center gap-2">
                              <span>{user.email}</span>
                              {isSelf ? (
                                <Badge variant="outline" className="text-[11px]">
                                  {tUser("currentUserBadge")}
                                </Badge>
                              ) : null}
                            </div>
                          </td>
                          <td className="px-4 py-4 text-muted-foreground">{user.username}</td>
                          <td className="px-4 py-4">
                            <Badge
                              variant={user.role === "admin" ? "default" : "secondary"}
                              className="text-xs"
                            >
                              {user.role === "admin" ? tUser("roleAdmin") : tUser("roleUser")}
                            </Badge>
                          </td>
                          <td className="px-4 py-4">
                            <UserStatusBadge status={user.status} />
                          </td>
                          <td className="px-4 py-4 text-xs text-muted-foreground">
                            {new Date(user.created_at).toLocaleDateString(locale)}
                          </td>
                          <td className="px-4 py-4 text-xs text-muted-foreground">
                            {formatTimestamp(user.last_online_at, locale)}
                          </td>
                          <td className="px-4 py-4 text-right">
                            <UserActions
                              user={user}
                              isSelf={isSelf}
                              pendingAction={pendingUserActions[user.id]}
                              onInspect={openDiagnosticsDialog}
                              onEdit={openEditDialog}
                              onResetPassword={openResetPasswordDialog}
                              onRevokeSessions={requestRevokeSessions}
                              onToggleRole={requestToggleRole}
                              onToggleStatus={requestToggleStatus}
                              onDelete={openDeleteDialog}
                            />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div
                className="divide-y divide-paper-border/45 md:hidden"
                role="list"
                aria-label={tUser("compactList")}
              >
                {data.items.map((user) => {
                  const isSelf = Boolean(currentAdminId && user.id === currentAdminId);
                  return (
                    <div key={user.id} className="space-y-3 px-4 py-4" role="listitem">
                      <div className="flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <p className="truncate text-sm font-medium">{user.email}</p>
                            {isSelf ? (
                              <Badge variant="outline" className="text-[11px]">
                                {tUser("currentUserBadge")}
                              </Badge>
                            ) : null}
                          </div>
                          <p className="text-xs text-muted-foreground">{user.username}</p>
                        </div>
                        <UserActions
                          user={user}
                          isSelf={isSelf}
                          pendingAction={pendingUserActions[user.id]}
                          onInspect={openDiagnosticsDialog}
                          onEdit={openEditDialog}
                          onResetPassword={openResetPasswordDialog}
                          onRevokeSessions={requestRevokeSessions}
                          onToggleRole={requestToggleRole}
                          onToggleStatus={requestToggleStatus}
                          onDelete={openDeleteDialog}
                        />
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Badge
                          variant={user.role === "admin" ? "default" : "secondary"}
                          className="text-xs"
                        >
                          {user.role === "admin" ? tUser("roleAdmin") : tUser("roleUser")}
                        </Badge>
                        <UserStatusBadge status={user.status} />
                      </div>
                      <div className="rounded-[1rem] bg-paper-muted/35 px-3 py-2 text-xs leading-5 text-muted-foreground">
                        <p>
                          {tUser("lastOnlineAt")}: {formatTimestamp(user.last_online_at, locale)}
                        </p>
                        <p>
                          {tUser("createdAt")}:{" "}
                          {new Date(user.created_at).toLocaleDateString(locale)}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>

              {totalPages > 1 ? (
                <div className="flex items-center justify-between border-t border-paper-border/60 px-4 py-3">
                  <span className="text-xs text-muted-foreground">
                    {tPag("page", { current: page, total: totalPages })}
                  </span>
                  <div className="flex gap-1">
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-8 w-8"
                      aria-label={tPag("prev")}
                      title={tPag("prev")}
                      disabled={page <= 1}
                      onClick={() => {
                        const nextPage = page - 1;
                        setPage(nextPage);
                        replaceUsersQuery({ page: nextPage });
                      }}
                    >
                      <ChevronLeft className="size-4" aria-hidden="true" />
                    </Button>
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-8 w-8"
                      aria-label={tPag("next")}
                      title={tPag("next")}
                      disabled={page >= totalPages}
                      onClick={() => {
                        const nextPage = page + 1;
                        setPage(nextPage);
                        replaceUsersQuery({ page: nextPage });
                      }}
                    >
                      <ChevronRight className="size-4" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={showCreate}
        onOpenChange={(open) => {
          if (creating) return;
          setShowCreate(open);
          if (!open) setCreateError("");
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{tUser("createUser")}</DialogTitle>
            <DialogDescription className="sr-only">{tUser("createUserDesc")}</DialogDescription>
          </DialogHeader>
          {createError ? (
            <AdminUserInlineAlert title={tCommon("createFailed")} detail={createError} />
          ) : null}
          <form onSubmit={(event) => void handleCreate(event)} className="space-y-4">
            <div className="space-y-4 py-2">
              <div className="space-y-2">
                <Label htmlFor="admin-create-email">{tUser("email")}</Label>
                <Input
                  id="admin-create-email"
                  type="email"
                  value={createForm.email}
                  onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="admin-create-username">{tUser("username")}</Label>
                <Input
                  id="admin-create-username"
                  value={createForm.username}
                  onChange={(e) => setCreateForm({ ...createForm, username: e.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="admin-create-password">{tUser("password")}</Label>
                <Input
                  id="admin-create-password"
                  type="password"
                  value={createForm.password}
                  onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })}
                  placeholder={tUser("passwordHint")}
                />
              </div>
              <div className="space-y-2">
                <Label>{tUser("role")}</Label>
                <Select
                  value={createForm.role}
                  onValueChange={(v) => setCreateForm({ ...createForm, role: v })}
                >
                  <SelectTrigger aria-label={tUser("role")}>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="user">{tUser("roleUser")}</SelectItem>
                    <SelectItem value="admin">{tUser("roleAdmin")}</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowCreate(false)}
                disabled={creating}
              >
                {tCommon("cancel")}
              </Button>
              <Button
                type="submit"
                disabled={
                  creating ||
                  !createForm.email.trim() ||
                  !createForm.password ||
                  !createForm.username.trim()
                }
                aria-busy={creating ? "true" : undefined}
                aria-live={creating ? "polite" : undefined}
                aria-atomic={creating ? "true" : undefined}
                aria-label={createSubmitLabel}
                title={createSubmitLabel}
                className="gap-1.5"
              >
                {creating ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : null}
                {createSubmitLabel}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={!!editTarget}
        onOpenChange={(open) => {
          if (savingEdit) return;
          if (!open) {
            setEditTarget(null);
            setEditError("");
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{tUser("editUser")}</DialogTitle>
            <DialogDescription>
              {editTarget ? tUser("editUserDesc", { email: editTarget.email }) : ""}
            </DialogDescription>
          </DialogHeader>
          {editError ? (
            <AdminUserInlineAlert title={tCommon("saveFailed")} detail={editError} />
          ) : null}
          <form onSubmit={(event) => void handleSaveEdit(event)} className="space-y-4">
            <div className="space-y-2 py-2">
              <Label htmlFor="admin-edit-username">{tUser("username")}</Label>
              <Input
                id="admin-edit-username"
                value={editUsername}
                onChange={(e) => setEditUsername(e.target.value)}
                autoFocus
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setEditTarget(null)}
                disabled={savingEdit}
              >
                {tCommon("cancel")}
              </Button>
              <Button
                type="submit"
                disabled={savingEdit || !editUsername.trim()}
                className="gap-1.5"
              >
                {savingEdit ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : null}
                {savingEdit ? tCommon("saving") : tCommon("save")}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={!!resetTarget}
        onOpenChange={(open) => {
          if (resetting) return;
          if (!open) {
            setResetTarget(null);
            setResetPassword("");
            setResetError("");
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{tUser("resetPassword")}</DialogTitle>
            <DialogDescription>
              {resetTarget ? tUser("resetPasswordDesc", { email: resetTarget.email }) : ""}
            </DialogDescription>
          </DialogHeader>
          {resetError ? (
            <AdminUserInlineAlert title={tCommon("saveFailed")} detail={resetError} />
          ) : null}
          <form onSubmit={(event) => void handleResetPassword(event)} className="space-y-4">
            <div className="space-y-2 py-2">
              <Label htmlFor="admin-reset-password">{tUser("newPassword")}</Label>
              <div className="relative">
                <Input
                  id="admin-reset-password"
                  type={showResetPassword ? "text" : "password"}
                  value={resetPassword}
                  onChange={(e) => setResetPassword(e.target.value)}
                  placeholder={tUser("passwordHint")}
                  className="pr-10"
                  minLength={8}
                  autoFocus
                />
                <button
                  type="button"
                  onClick={() => setShowResetPassword((visible) => !visible)}
                  aria-label={
                    showResetPassword ? tAuth("hidePassword") : tAuth("showPassword")
                  }
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-muted-foreground hover:text-foreground"
                >
                  {showResetPassword ? (
                    <EyeOff className="size-4" aria-hidden="true" />
                  ) : (
                    <Eye className="size-4" aria-hidden="true" />
                  )}
                </button>
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setResetTarget(null)}
                disabled={resetting}
              >
                {tCommon("cancel")}
              </Button>
              <Button
                type="submit"
                disabled={resetting || resetPassword.length < 8}
                className="gap-1.5"
              >
                {resetting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : null}
                {resetting ? tCommon("saving") : tCommon("confirm")}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={!!diagnosticsTarget}
        onOpenChange={(open) => {
          if (!open) {
            clearCopiedUserIdTimer();
            setDiagnosticsTarget(null);
            setCopiedUserId(false);
          }
        }}
      >
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{tUser("diagnostics")}</DialogTitle>
            <DialogDescription>
              {diagnosticsTarget
                ? tUser("diagnosticsDesc", { email: diagnosticsTarget.email })
                : ""}
            </DialogDescription>
          </DialogHeader>
          {diagnosticsTarget ? (() => {
            const diagIsSelf = Boolean(currentAdminId && diagnosticsTarget.id === currentAdminId);
            const diagRevoking = pendingUserActions[diagnosticsTarget.id] === "revoke";
            return (
              <div className="space-y-4 text-sm">
                <dl className="grid gap-3 rounded-[1rem] bg-paper-muted/40 p-3.5 text-xs sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <dt className="text-muted-foreground">{tUser("userId")}</dt>
                    <dd className="mt-1 flex items-center justify-between gap-2">
                      <span className="break-all font-mono">{diagnosticsTarget.id}</span>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-7 shrink-0 gap-1 px-2 text-xs"
                        onClick={() => void handleCopyUserId(diagnosticsTarget.id)}
                      >
                        {copiedUserId ? (
                          <Check className="size-3.5 text-moss" aria-hidden="true" />
                        ) : (
                          <Copy className="size-3.5" aria-hidden="true" />
                        )}
                        {copiedUserId ? tCommon("copied") : tCommon("copy")}
                      </Button>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("email")}</dt>
                    <dd className="mt-1 break-all font-medium">{diagnosticsTarget.email}</dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("username")}</dt>
                    <dd className="mt-1 font-medium">{diagnosticsTarget.username}</dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("role")}</dt>
                    <dd className="mt-1">
                      <Badge variant={diagnosticsTarget.role === "admin" ? "default" : "secondary"}>
                        {diagnosticsTarget.role === "admin" ? tUser("roleAdmin") : tUser("roleUser")}
                      </Badge>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("status")}</dt>
                    <dd className="mt-1">
                      <UserStatusBadge status={diagnosticsTarget.status} />
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("timezone")}</dt>
                    <dd className="mt-1 font-mono">{diagnosticsTarget.timezone}</dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("createdAt")}</dt>
                    <dd className="mt-1 tabular-nums">
                      {formatTimestamp(diagnosticsTarget.created_at, locale)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("updatedAt")}</dt>
                    <dd className="mt-1 tabular-nums">
                      {formatTimestamp(diagnosticsTarget.updated_at, locale)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{tUser("lastOnlineAt")}</dt>
                    <dd className="mt-1 tabular-nums">
                      {formatTimestamp(diagnosticsTarget.last_online_at, locale)}
                    </dd>
                  </div>
                </dl>

                <div className="flex flex-wrap gap-2">
                  <Button asChild variant="outline" size="sm" className="gap-1.5">
                    <Link href={`/admin/errors?user_id=${encodeURIComponent(diagnosticsTarget.id)}`}>
                      <FileWarning className="size-3.5" aria-hidden="true" />
                      {tUser("viewErrorLogs")}
                    </Link>
                  </Button>
                  <Button asChild variant="outline" size="sm" className="gap-1.5">
                    <Link href={`/admin/logs?target_id=${encodeURIComponent(diagnosticsTarget.id)}`}>
                      <ScrollText className="size-3.5" aria-hidden="true" />
                      {tUser("viewAuditLogs")}
                    </Link>
                  </Button>
                </div>

                <div className="space-y-2 border-t border-paper-border/50 pt-3">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={diagIsSelf || diagRevoking}
                    onClick={() => requestRevokeSessions(diagnosticsTarget)}
                    className="gap-1.5 border-destructive/30 text-destructive hover:bg-destructive/10 hover:text-destructive"
                  >
                    {diagRevoking ? (
                      <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <LogOut className="size-3.5" aria-hidden="true" />
                    )}
                    {tUser("revokeSessions")}
                  </Button>
                  {diagIsSelf ? (
                    <p className="text-xs text-muted-foreground">
                      {tUser("revokeSessionsSelfHint")}
                    </p>
                  ) : null}
                </div>
              </div>
            );
          })() : null}
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={!!confirmAction}
        onOpenChange={(open) => {
          if (!open && !confirmBusy) {
            setConfirmAction(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tCommon("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {confirmAction?.kind === "role"
                ? tUser("confirmRoleChange", {
                    email: confirmAction.user.email,
                    role:
                      confirmAction.nextRole === "admin"
                        ? tUser("roleAdmin")
                        : tUser("roleUser"),
                  })
                : confirmAction?.kind === "status"
                  ? confirmAction.nextStatus === "disabled"
                    ? tUser("confirmDisable", { email: confirmAction.user.email })
                    : tUser("confirmEnable", { email: confirmAction.user.email })
                  : confirmAction?.kind === "revoke"
                    ? tUser("revokeSessionsConfirm", { email: confirmAction.user.email })
                    : ""}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={confirmBusy}>{tCommon("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void executeConfirmAction();
              }}
              disabled={confirmBusy}
              className={
                (confirmAction?.kind === "status" && confirmAction.nextStatus === "disabled") ||
                confirmAction?.kind === "revoke"
                  ? "gap-1.5 bg-destructive text-destructive-foreground hover:bg-destructive/90"
                  : "gap-1.5"
              }
            >
              {confirmBusy ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : null}
              {confirmBusy ? tCommon("saving") : tCommon("confirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog
        open={!!deleteTarget}
        onOpenChange={(open) => {
          if (!open && !deleting) {
            setDeleteError("");
            setDeleteTarget(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tCommon("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {deleteTarget && tUser("confirmDelete", { email: deleteTarget.email })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError ? (
            <AdminUserInlineAlert title={tCommon("deleteFailed")} detail={deleteError} />
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleting}>{tCommon("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={(event) => {
                event.preventDefault();
                void handleDelete();
              }}
              disabled={deleting}
              aria-busy={deleting ? "true" : undefined}
              aria-live={deleting ? "polite" : undefined}
              aria-atomic={deleting ? "true" : undefined}
              aria-label={deleteSubmitLabel}
              title={deleteSubmitLabel}
              className="gap-1.5 bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deleting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : null}
              {deleteSubmitLabel}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

function UserActions({
  user,
  isSelf,
  pendingAction,
  onInspect,
  onEdit,
  onResetPassword,
  onRevokeSessions,
  onToggleRole,
  onToggleStatus,
  onDelete,
}: {
  user: AdminUser;
  isSelf: boolean;
  pendingAction?: PendingUserAction;
  onInspect: (u: AdminUser) => void;
  onEdit: (u: AdminUser) => void;
  onResetPassword: (u: AdminUser) => void;
  onRevokeSessions: (u: AdminUser) => void;
  onToggleRole: (u: AdminUser) => void;
  onToggleStatus: (u: AdminUser) => void;
  onDelete: (u: AdminUser) => void;
}) {
  const tUser = useTranslations("admin.userTable");
  const tCommon = useTranslations("common");
  const actionLabel = tUser("actionsFor", { email: user.email });
  const updating = Boolean(pendingAction);
  const triggerLabel = updating ? tCommon("saving") : actionLabel;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="h-8 w-8 rounded-full"
          disabled={updating}
          aria-busy={updating ? "true" : undefined}
          aria-live={updating ? "polite" : undefined}
          aria-atomic={updating ? "true" : undefined}
          aria-label={triggerLabel}
          title={triggerLabel}
        >
          {updating ? (
            <Loader2 className="size-4 animate-spin" aria-hidden="true" />
          ) : (
            <MoreHorizontal className="size-4" aria-hidden="true" />
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onClick={() => onInspect(user)}>
          {tUser("diagnostics")}
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => onEdit(user)}>{tUser("editUser")}</DropdownMenuItem>
        <DropdownMenuItem onClick={() => onResetPassword(user)}>
          {tUser("resetPassword")}
        </DropdownMenuItem>
        <DropdownMenuItem disabled={isSelf} onClick={() => onRevokeSessions(user)}>
          {tUser("revokeSessions")}
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem disabled={isSelf} onClick={() => onToggleRole(user)}>
          {user.role === "admin" ? tUser("demoteUser") : tUser("promoteAdmin")}
        </DropdownMenuItem>
        <DropdownMenuItem disabled={isSelf} onClick={() => onToggleStatus(user)}>
          {user.status === "active" ? tUser("disable") : tUser("enable")}
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          disabled={isSelf}
          className="text-destructive"
          onClick={() => onDelete(user)}
        >
          {tUser("delete")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
