"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Plus, Search, MoreHorizontal, ChevronLeft, ChevronRight } from "lucide-react";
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
  adminDeleteUser,
  useAdminSystemSettings,
  updateAdminSystemSettings,
  type AdminUser,
} from "@/hooks/use-admin";

function formatTimestamp(value: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleString();
}

export default function AdminUsersPage() {
  const t = useTranslations("admin");
  const tUser = useTranslations("admin.userTable");
  const tCommon = useTranslations("common");
  const tPag = useTranslations("admin.pagination");

  // Filters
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
  const {
    data: systemSettings,
    loading: systemSettingsLoading,
    error: systemSettingsError,
    refetch: refetchSystemSettings,
  } = useAdminSystemSettings();

  // Create user dialog
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState({ email: "", password: "", username: "", role: "user" });
  const [creating, setCreating] = useState(false);
  const [savingRegistration, setSavingRegistration] = useState(false);

  // Delete confirmation
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);
  const [deleting, setDeleting] = useState(false);

  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

  async function handleCreate() {
    setCreating(true);
    try {
      await adminCreateUser(createForm);
      setShowCreate(false);
      setCreateForm({ email: "", password: "", username: "", role: "user" });
      refetch();
      toast.success(tCommon("save"));
    } catch {
      toast.error(tCommon("createFailed"));
    } finally {
      setCreating(false);
    }
  }

  async function handleToggleRole(user: AdminUser) {
    try {
      const newRole = user.role === "admin" ? "user" : "admin";
      await adminUpdateUser(user.id, { role: newRole });
      refetch();
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : tCommon("saveFailed"));
    }
  }

  async function handleToggleStatus(user: AdminUser) {
    try {
      const newStatus = user.status === "active" ? "disabled" : "active";
      await adminUpdateUser(user.id, { status: newStatus });
      refetch();
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : tCommon("saveFailed"));
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await adminDeleteUser(deleteTarget.id);
      setDeleteTarget(null);
      refetch();
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : tCommon("saveFailed"));
    } finally {
      setDeleting(false);
    }
  }

  async function handleTogglePublicRegistration(checked: boolean) {
    setSavingRegistration(true);
    try {
      await updateAdminSystemSettings({
        allow_public_registration: checked,
      });
      await refetchSystemSettings();
      toast.success(tCommon("save"));
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : tCommon("saveFailed"));
    } finally {
      setSavingRegistration(false);
    }
  }

  return (
    <div className="p-4 md:p-6 space-y-4 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-bold tracking-tight">{t("users")}</h1>
        <Button size="sm" onClick={() => setShowCreate(true)} className="gap-1.5">
          <Plus className="size-4" />
          {tUser("createUser")}
        </Button>
      </div>

      <PublicRegistrationCard
        error={systemSettingsError}
        loading={systemSettingsLoading}
        onToggle={handleTogglePublicRegistration}
        saving={savingRegistration}
        settings={systemSettings}
      />

      {/* Filters */}
      <Card className="border-border/50 bg-card/50 backdrop-blur-sm">
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 size-4 text-muted-foreground" />
              <Input
                placeholder={tUser("search")}
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                className="pl-9"
              />
            </div>
            <Select value={roleFilter} onValueChange={(v) => { setRoleFilter(v === "all" ? "" : v); setPage(1); }}>
              <SelectTrigger className="w-[140px]">
                <SelectValue placeholder={tUser("allRoles")} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{tUser("allRoles")}</SelectItem>
                <SelectItem value="user">{tUser("roleUser")}</SelectItem>
                <SelectItem value="admin">{tUser("roleAdmin")}</SelectItem>
              </SelectContent>
            </Select>
            <Select value={statusFilter} onValueChange={(v) => { setStatusFilter(v === "all" ? "" : v); setPage(1); }}>
              <SelectTrigger className="w-[140px]">
                <SelectValue placeholder={tUser("allStatuses")} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{tUser("allStatuses")}</SelectItem>
                <SelectItem value="active">{tUser("statusActive")}</SelectItem>
                <SelectItem value="disabled">{tUser("statusDisabled")}</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* User Table */}
      <Card className="border-border/50 bg-card/50 backdrop-blur-sm">
        <CardContent className="p-0">
          {loading ? (
            <div className="p-4 space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : !data?.items.length ? (
            <p className="text-sm text-muted-foreground py-12 text-center">{tUser("noUsers")}</p>
          ) : (
            <>
              {/* Desktop table */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border/50">
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tUser("email")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tUser("username")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tUser("role")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tUser("status")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tUser("createdAt")}</th>
                      <th className="text-left font-medium text-muted-foreground px-4 py-3">{tUser("lastOnlineAt")}</th>
                      <th className="text-right font-medium text-muted-foreground px-4 py-3">{tUser("actions")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((user) => (
                      <tr key={user.id} className="border-b border-border/30 hover:bg-muted/30 transition-colors">
                        <td className="px-4 py-3 font-medium">{user.email}</td>
                        <td className="px-4 py-3 text-muted-foreground">{user.username}</td>
                        <td className="px-4 py-3">
                          <Badge variant={user.role === "admin" ? "default" : "secondary"} className="text-xs">
                            {user.role === "admin" ? tUser("roleAdmin") : tUser("roleUser")}
                          </Badge>
                        </td>
                        <td className="px-4 py-3">
                          <Badge
                            variant="outline"
                            className={user.status === "active"
                              ? "border-green-500/30 text-green-600 dark:text-green-400"
                              : "border-red-500/30 text-red-600 dark:text-red-400"
                            }
                          >
                            {user.status === "active" ? tUser("statusActive") : tUser("statusDisabled")}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-muted-foreground text-xs">
                          {new Date(user.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-muted-foreground text-xs">
                          {formatTimestamp(user.last_online_at)}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <UserActions user={user} onToggleRole={handleToggleRole} onToggleStatus={handleToggleStatus} onDelete={setDeleteTarget} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile cards */}
              <div className="md:hidden divide-y divide-border/30">
                {data.items.map((user) => (
                  <div key={user.id} className="p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium text-sm">{user.email}</p>
                        <p className="text-xs text-muted-foreground">{user.username}</p>
                      </div>
                      <UserActions user={user} onToggleRole={handleToggleRole} onToggleStatus={handleToggleStatus} onDelete={setDeleteTarget} />
                    </div>
                    <div className="flex gap-2">
                      <Badge variant={user.role === "admin" ? "default" : "secondary"} className="text-xs">
                        {user.role === "admin" ? tUser("roleAdmin") : tUser("roleUser")}
                      </Badge>
                      <Badge
                        variant="outline"
                        className={user.status === "active"
                          ? "border-green-500/30 text-green-600 dark:text-green-400"
                          : "border-red-500/30 text-red-600 dark:text-red-400"
                        }
                      >
                        {user.status === "active" ? tUser("statusActive") : tUser("statusDisabled")}
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {tUser("lastOnlineAt")}: {formatTimestamp(user.last_online_at)}
                    </p>
                  </div>
                ))}
              </div>

              {/* Pagination */}
              {totalPages > 1 && (
                <div className="flex items-center justify-between px-4 py-3 border-t border-border/50">
                  <span className="text-xs text-muted-foreground">
                    {tPag("page", { current: page, total: totalPages })}
                  </span>
                  <div className="flex gap-1">
                    <Button variant="outline" size="icon" className="h-8 w-8" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                      <ChevronLeft className="size-4" />
                    </Button>
                    <Button variant="outline" size="icon" className="h-8 w-8" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>
                      <ChevronRight className="size-4" />
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Create User Dialog */}
      <Dialog open={showCreate} onOpenChange={setShowCreate}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{tUser("createUser")}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <div className="space-y-2">
              <Label>{tUser("email")}</Label>
              <Input type="email" value={createForm.email} onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })} />
            </div>
            <div className="space-y-2">
              <Label>{tUser("username")}</Label>
              <Input value={createForm.username} onChange={(e) => setCreateForm({ ...createForm, username: e.target.value })} />
            </div>
            <div className="space-y-2">
              <Label>{tUser("password")}</Label>
              <Input type="password" value={createForm.password} onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })} placeholder={tUser("passwordHint")} />
            </div>
            <div className="space-y-2">
              <Label>{tUser("role")}</Label>
              <Select value={createForm.role} onValueChange={(v) => setCreateForm({ ...createForm, role: v })}>
                <SelectTrigger>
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
            <Button variant="outline" onClick={() => setShowCreate(false)}>{tCommon("cancel")}</Button>
            <Button onClick={handleCreate} disabled={creating || !createForm.email || !createForm.password || !createForm.username}>
              {creating ? tCommon("creating") : tCommon("create")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation */}
      <AlertDialog open={!!deleteTarget} onOpenChange={(open) => !open && setDeleteTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tCommon("confirm")}</AlertDialogTitle>
            <AlertDialogDescription>
              {deleteTarget && tUser("confirmDelete", { email: deleteTarget.email })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tCommon("cancel")}</AlertDialogCancel>
            <AlertDialogAction onClick={handleDelete} disabled={deleting} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
              {tCommon("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

// ── User Action Menu ────────────────────────────────────────────

function UserActions({
  user,
  onToggleRole,
  onToggleStatus,
  onDelete,
}: {
  user: AdminUser;
  onToggleRole: (u: AdminUser) => void;
  onToggleStatus: (u: AdminUser) => void;
  onDelete: (u: AdminUser) => void;
}) {
  const tUser = useTranslations("admin.userTable");

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="h-8 w-8">
          <MoreHorizontal className="size-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onClick={() => onToggleRole(user)}>
          {user.role === "admin" ? tUser("demoteUser") : tUser("promoteAdmin")}
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => onToggleStatus(user)}>
          {user.status === "active" ? tUser("disable") : tUser("enable")}
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem className="text-destructive" onClick={() => onDelete(user)}>
          {tUser("delete")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
