"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Plus, Search, MoreHorizontal, ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import { PublicRegistrationCard } from "@/components/admin/public-registration-card";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { useAdminUsers, adminCreateUser, adminUpdateUser, adminDeleteUser, useAdminSystemSettings, updateAdminSystemSettings, type AdminUser } from "@/hooks/use-admin";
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
      <p id={titleId} className="sr-only">{title}</p>
      <p id={detailId}>{detail}</p>
    </div>
  );
}

function formatTimestamp(value: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleString();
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

type PendingUserAction = "role" | "status";

function removePendingUserAction(
  current: Readonly<Record<string, PendingUserAction>>,
  userId: string,
) {
  return Object.fromEntries(
    Object.entries(current).filter(([id]) => id !== userId),
  ) as Readonly<Record<string, PendingUserAction>>;
}

export default function AdminUsersPage() {
  const t = useTranslations("admin");
  const tUser = useTranslations("admin.userTable");
  const tCommon = useTranslations("common");
  const tPag = useTranslations("admin.pagination");

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [page, setPage] = useState(1);

  const { data, loading, refetch } = useAdminUsers({
    page,
    per_page: 20,
    search: search || undefined,
    role: roleFilter || undefined,
    status: statusFilter || undefined,
  });
  const { data: systemSettings, loading: systemSettingsLoading, error: systemSettingsError, refetch: refetchSystemSettings } = useAdminSystemSettings();

  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState(EMPTY_CREATE_FORM);
  const [createError, setCreateError] = useState("");
  const [creating, setCreating] = useState(false);
  const [savingRegistration, setSavingRegistration] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);
  const [deleteError, setDeleteError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [pendingUserActions, setPendingUserActions] = useState<
    Readonly<Record<string, PendingUserAction>>
  >({});
  const sessionGenerationRef = useRef(0);
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;
  const createSubmitLabel = creating ? tCommon("creating") : tCommon("create");
  const deleteSubmitLabel = deleting ? tCommon("deleting") : tCommon("delete");

  useEffect(
    () =>
      registerSessionReset(() => {
        sessionGenerationRef.current += 1;
        setSearch("");
        setRoleFilter("");
        setStatusFilter("");
        setPage(1);
        setShowCreate(false);
        setCreateForm(EMPTY_CREATE_FORM);
        setCreateError("");
        setCreating(false);
        setSavingRegistration(false);
        setDeleteTarget(null);
        setDeleteError("");
        setDeleting(false);
        setPendingUserActions({});
      }),
    [],
  );

  async function handleCreate() {
    const sessionGeneration = sessionGenerationRef.current;
    setCreating(true);
    setCreateError("");
    try {
      await adminCreateUser(createForm);
      if (sessionGeneration !== sessionGenerationRef.current) return;

      setShowCreate(false);
      setCreateForm(EMPTY_CREATE_FORM);
      void refetch();
      toast.success(tCommon("save"));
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

  async function handleToggleRole(user: AdminUser) {
    const sessionGeneration = sessionGenerationRef.current;
    setPendingUserActions((current) => ({ ...current, [user.id]: "role" }));
    try {
      const newRole = user.role === "admin" ? "user" : "admin";
      await adminUpdateUser(user.id, { role: newRole });
      if (sessionGeneration !== sessionGenerationRef.current) return;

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

  async function handleToggleStatus(user: AdminUser) {
    const sessionGeneration = sessionGenerationRef.current;
    setPendingUserActions((current) => ({ ...current, [user.id]: "status" }));
    try {
      const newStatus = user.status === "active" ? "disabled" : "active";
      await adminUpdateUser(user.id, { status: newStatus });
      if (sessionGeneration !== sessionGenerationRef.current) return;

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

      toast.success(tCommon("save"));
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

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 md:px-6 md:py-6">
      <section className="paper-panel paper-shell rounded-[1.75rem] border-transparent bg-paper/80 px-5 py-5 shadow-none">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase tracking-[0.22em] text-muted-foreground">
              用户与权限
            </p>
            <h1 className="text-2xl font-semibold tracking-[0.01em]">{t("users")}</h1>
            <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
              这里把注册开关、检索、角色和状态整理在同一页里，便于顺着用户生命周期一路看下去。
            </p>
          </div>
          <Button
            size="sm"
            onClick={() => {
              setCreateError("");
              setShowCreate(true);
            }}
            className="gap-1.5 self-start lg:self-auto"
          >
            <Plus className="size-4" />
            {tUser("createUser")}
          </Button>
        </div>
      </section>

      <section className="paper-note rounded-[1.5rem] border-transparent px-4 py-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-sm font-medium text-foreground">本页适合做什么</p>
            <p className="mt-1 text-sm leading-6 text-muted-foreground">
              先确认是否允许公开注册，再按角色、状态或关键词缩小用户列表，最后在单条记录上做角色与状态调整。
            </p>
          </div>
          <p className="text-xs leading-5 text-muted-foreground sm:max-w-56">
            如果只是核对近期异常用户，也可以先筛选再展开右侧操作菜单。
          </p>
        </div>
      </section>

      <PublicRegistrationCard error={systemSettingsError} loading={systemSettingsLoading} onToggle={handleTogglePublicRegistration} saving={savingRegistration} settings={systemSettings} />

      <section className="paper-note rounded-[1.75rem] border-transparent px-4 py-4 shadow-none">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              placeholder={tUser("search")}
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              aria-label={tUser("search")}
              className="pl-9"
            />
          </div>
          <Select value={roleFilter} onValueChange={(v) => { setRoleFilter(v === "all" ? "" : v); setPage(1); }}>
            <SelectTrigger className="w-[140px]" aria-label={tUser("allRoles")}><SelectValue placeholder={tUser("allRoles")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tUser("allRoles")}</SelectItem>
              <SelectItem value="user">{tUser("roleUser")}</SelectItem>
              <SelectItem value="admin">{tUser("roleAdmin")}</SelectItem>
            </SelectContent>
          </Select>
          <Select value={statusFilter} onValueChange={(v) => { setStatusFilter(v === "all" ? "" : v); setPage(1); }}>
            <SelectTrigger className="w-[140px]" aria-label={tUser("allStatuses")}><SelectValue placeholder={tUser("allStatuses")} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{tUser("allStatuses")}</SelectItem>
              <SelectItem value="active">{tUser("statusActive")}</SelectItem>
              <SelectItem value="disabled">{tUser("statusDisabled")}</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </section>

      <Card className="rounded-[1.75rem] border-paper-border/25 bg-paper/80 shadow-none">
        <CardContent className="p-0">
          {loading ? (
            <div className="space-y-3 p-4">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}</div>
          ) : !data?.items.length ? (
            <div className="py-12 text-center">
              <p className="text-sm font-medium text-foreground">{tUser("noUsers")}</p>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                当前筛选条件下没有命中用户，可以调整角色、状态或搜索词后再试。
              </p>
            </div>
          ) : (
            <>
              <div className="hidden md:block overflow-x-auto">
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
                    {data.items.map((user) => (
                      <tr key={user.id} className="border-b border-paper-border/45 hover:bg-paper-muted/35 transition-colors">
                        <td className="px-4 py-4 font-medium">{user.email}</td>
                        <td className="px-4 py-4 text-muted-foreground">{user.username}</td>
                        <td className="px-4 py-4"><Badge variant={user.role === "admin" ? "default" : "secondary"} className="text-xs">{user.role === "admin" ? tUser("roleAdmin") : tUser("roleUser")}</Badge></td>
                        <td className="px-4 py-4"><Badge variant="outline" className={user.status === "active" ? "border-primary/20 bg-gold-soft/45 text-foreground" : "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300"}>{user.status === "active" ? tUser("statusActive") : tUser("statusDisabled")}</Badge></td>
                        <td className="px-4 py-4 text-xs text-muted-foreground">{new Date(user.created_at).toLocaleDateString()}</td>
                        <td className="px-4 py-4 text-xs text-muted-foreground">{formatTimestamp(user.last_online_at)}</td>
                        <td className="px-4 py-4 text-right">
                          <UserActions
                            user={user}
                            pendingAction={pendingUserActions[user.id]}
                            onToggleRole={handleToggleRole}
                            onToggleStatus={handleToggleStatus}
                            onDelete={openDeleteDialog}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="divide-y divide-paper-border/45 md:hidden" role="list" aria-label={tUser("compactList")}>
                {data.items.map((user) => (
                  <div key={user.id} className="space-y-3 px-4 py-4" role="listitem">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <p className="text-sm font-medium">{user.email}</p>
                        <p className="text-xs text-muted-foreground">{user.username}</p>
                      </div>
                      <UserActions
                        user={user}
                        pendingAction={pendingUserActions[user.id]}
                        onToggleRole={handleToggleRole}
                        onToggleStatus={handleToggleStatus}
                        onDelete={openDeleteDialog}
                      />
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Badge variant={user.role === "admin" ? "default" : "secondary"} className="text-xs">{user.role === "admin" ? tUser("roleAdmin") : tUser("roleUser")}</Badge>
                      <Badge variant="outline" className={user.status === "active" ? "border-primary/20 bg-gold-soft/45 text-foreground" : "border-red-500/25 bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300"}>{user.status === "active" ? tUser("statusActive") : tUser("statusDisabled")}</Badge>
                    </div>
                    <div className="rounded-[1rem] bg-paper-muted/35 px-3 py-2 text-xs leading-5 text-muted-foreground">
                      <p>{tUser("lastOnlineAt")}: {formatTimestamp(user.last_online_at)}</p>
                      <p>{tUser("createdAt")}: {new Date(user.created_at).toLocaleDateString()}</p>
                    </div>
                  </div>
                ))}
              </div>

              {totalPages > 1 ? (
                <div className="flex items-center justify-between border-t border-paper-border/60 px-4 py-3">
                  <span className="text-xs text-muted-foreground">{tPag("page", { current: page, total: totalPages })}</span>
                  <div className="flex gap-1">
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-8 w-8"
                      aria-label={tPag("prev")}
                      title={tPag("prev")}
                      disabled={page <= 1}
                      onClick={() => setPage(page - 1)}
                    >
                      <ChevronLeft className="size-4" />
                    </Button>
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-8 w-8"
                      aria-label={tPag("next")}
                      title={tPag("next")}
                      disabled={page >= totalPages}
                      onClick={() => setPage(page + 1)}
                    >
                      <ChevronRight className="size-4" />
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
            <AdminUserInlineAlert
              title={tCommon("createFailed")}
              detail={createError}
            />
          ) : null}
          <div className="space-y-4 py-2">
            <div className="space-y-2"><Label htmlFor="admin-create-email">{tUser("email")}</Label><Input id="admin-create-email" type="email" value={createForm.email} onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })} /></div>
            <div className="space-y-2"><Label htmlFor="admin-create-username">{tUser("username")}</Label><Input id="admin-create-username" value={createForm.username} onChange={(e) => setCreateForm({ ...createForm, username: e.target.value })} /></div>
            <div className="space-y-2"><Label htmlFor="admin-create-password">{tUser("password")}</Label><Input id="admin-create-password" type="password" value={createForm.password} onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })} placeholder={tUser("passwordHint")} /></div>
            <div className="space-y-2"><Label>{tUser("role")}</Label><Select value={createForm.role} onValueChange={(v) => setCreateForm({ ...createForm, role: v })}><SelectTrigger aria-label={tUser("role")}><SelectValue /></SelectTrigger><SelectContent><SelectItem value="user">{tUser("roleUser")}</SelectItem><SelectItem value="admin">{tUser("roleAdmin")}</SelectItem></SelectContent></Select></div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowCreate(false)} disabled={creating}>{tCommon("cancel")}</Button>
            <Button
              onClick={handleCreate}
              disabled={creating || !createForm.email || !createForm.password || !createForm.username}
              aria-busy={creating ? "true" : undefined}
              aria-live={creating ? "polite" : undefined}
              aria-atomic={creating ? "true" : undefined}
              aria-label={createSubmitLabel}
              title={createSubmitLabel}
              className="gap-1.5"
            >
              {creating ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
              {createSubmitLabel}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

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
            <AlertDialogDescription>{deleteTarget && tUser("confirmDelete", { email: deleteTarget.email })}</AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError ? (
            <AdminUserInlineAlert
              title={tCommon("deleteFailed")}
              detail={deleteError}
            />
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
              {deleting ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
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
  pendingAction,
  onToggleRole,
  onToggleStatus,
  onDelete,
}: {
  user: AdminUser;
  pendingAction?: PendingUserAction;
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
        <DropdownMenuItem onClick={() => onToggleRole(user)}>{user.role === "admin" ? tUser("demoteUser") : tUser("promoteAdmin")}</DropdownMenuItem>
        <DropdownMenuItem onClick={() => onToggleStatus(user)}>{user.status === "active" ? tUser("disable") : tUser("enable")}</DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem className="text-destructive" onClick={() => onDelete(user)}>{tUser("delete")}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
