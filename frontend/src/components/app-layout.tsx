"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  MessageSquare,
  BookOpen,
  Users,
  Settings,
  Plus,
  PanelLeftClose,
  PanelLeft,
  LogOut,
} from "lucide-react";
import { isAuthenticated, clearTokens } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { ThemeToggle } from "@/components/theme-toggle";
import { CharacterDialog } from "@/components/character-dialog";
import { useCharacters, type Character } from "@/hooks/use-characters";
import { useChatStore, type Conversation } from "@/stores/chat-store";
import { api } from "@/lib/api";

// ── Navigation Items ──────────────────────────────────────────────

const NAV_ITEMS = [
  { path: "/", icon: MessageSquare, labelKey: "chat" },
  { path: "/diary", icon: BookOpen, labelKey: "diary" },
  { path: "/moments", icon: Users, labelKey: "moments" },
  { path: "/settings", icon: Settings, labelKey: "settings" },
] as const;

// ── AppLayout ─────────────────────────────────────────────────────

interface AppLayoutProps {
  children: React.ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  const router = useRouter();
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const t = useTranslations("nav");

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/auth/login");
    }
  }, [router]);

  if (!isAuthenticated()) {
    return null;
  }

  return (
    <div className="flex h-dvh bg-background">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden md:flex flex-col border-r bg-sidebar text-sidebar-foreground transition-[width] duration-200",
          sidebarOpen ? "w-64" : "w-14"
        )}
      >
        <SidebarContent
          collapsed={!sidebarOpen}
          onToggle={() => setSidebarOpen(!sidebarOpen)}
          pathname={pathname}
        />
      </aside>

      {/* Main Content */}
      <main className="flex flex-1 flex-col min-w-0 pb-14 md:pb-0">
        {children}
      </main>

      {/* Mobile Bottom Navigation */}
      <nav className="fixed bottom-0 left-0 right-0 z-50 flex md:hidden items-center justify-around border-t bg-background/95 backdrop-blur-sm safe-area-pb">
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.path === "/"
              ? pathname === "/"
              : pathname.startsWith(item.path);
          return (
            <button
              key={item.path}
              onClick={() => router.push(item.path)}
              className={cn(
                "flex flex-col items-center gap-0.5 px-3 py-2 text-xs transition-colors",
                isActive
                  ? "text-primary"
                  : "text-muted-foreground active:text-primary"
              )}
            >
              <item.icon className="size-5" />
              <span>{t(item.labelKey)}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}

// ── Sidebar Content ───────────────────────────────────────────────

function SidebarContent({
  collapsed,
  onToggle,
  pathname,
}: {
  collapsed: boolean;
  onToggle: () => void;
  pathname: string;
}) {
  const router = useRouter();
  const t = useTranslations("nav");
  const tChar = useTranslations("character");
  const { characters, refresh: refreshChars } = useCharacters();
  const conversations = useChatStore((s) => s.conversations);
  const currentConversationId = useChatStore((s) => s.currentConversationId);
  const loadConversations = useChatStore((s) => s.loadConversations);
  const selectConversation = useChatStore((s) => s.selectConversation);
  const createConversation = useChatStore((s) => s.createConversation);
  const [selectedCharId, setSelectedCharId] = useState<string | null>(null);
  const [charDialogOpen, setCharDialogOpen] = useState(false);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (characters.length > 0 && !selectedCharId) {
      setSelectedCharId(characters[0].id);
    }
  }, [characters, selectedCharId]);

  const handleNewChat = useCallback(async () => {
    if (!selectedCharId) return;
    const conv = await createConversation(selectedCharId);
    router.push("/");
    selectConversation(conv.id);
  }, [selectedCharId, createConversation, selectConversation, router]);

  const handleSelectConversation = useCallback(
    (conv: Conversation) => {
      selectConversation(conv.id);
      if (pathname !== "/") {
        router.push("/");
      }
    },
    [selectConversation, router, pathname]
  );

  const handleLogout = useCallback(() => {
    clearTokens();
    router.replace("/auth/login");
  }, [router]);

  return (
    <>
      {/* Header */}
      <div className={cn("flex items-center gap-2 px-3 h-12 shrink-0", collapsed && "justify-center")}>
        {!collapsed && <span className="text-sm font-semibold truncate">BlackBox</span>}
        <div className={cn("flex items-center gap-1", !collapsed && "ml-auto")}>
          <ThemeToggle />
          <Button variant="ghost" size="icon" onClick={onToggle} className="h-9 w-9">
            {collapsed ? <PanelLeft className="size-4" /> : <PanelLeftClose className="size-4" />}
          </Button>
        </div>
      </div>
      <Separator />

      {/* Character Selector */}
      {!collapsed && (
        <div className="px-3 py-2 space-y-1">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">{tChar("title")}</span>
            <Button
              variant="ghost"
              size="icon-xs"
              onClick={() => setCharDialogOpen(true)}
              className="h-5 w-5"
            >
              <Plus className="size-3" />
            </Button>
          </div>
          <div className="space-y-0.5">
            {characters.map((char) => (
              <button
                key={char.id}
                onClick={() => setSelectedCharId(char.id)}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-sm transition-colors hover:bg-sidebar-accent",
                  selectedCharId === char.id && "bg-sidebar-accent"
                )}
              >
                <Avatar className="h-6 w-6">
                  <AvatarImage src={char.avatar_url ?? undefined} />
                  <AvatarFallback className="text-xs">{char.name[0]?.toUpperCase()}</AvatarFallback>
                </Avatar>
                <span className="truncate">{char.name}</span>
              </button>
            ))}
          </div>
        </div>
      )}
      {collapsed && characters.length > 0 && (
        <div className="flex flex-col items-center gap-1 py-2">
          {characters.slice(0, 3).map((char) => (
            <button
              key={char.id}
              onClick={() => setSelectedCharId(char.id)}
              title={char.name}
            >
              <Avatar className={cn("h-7 w-7 ring-offset-2", selectedCharId === char.id && "ring-2 ring-sidebar-ring")}>
                <AvatarImage src={char.avatar_url ?? undefined} />
                <AvatarFallback className="text-xs">{char.name[0]?.toUpperCase()}</AvatarFallback>
              </Avatar>
            </button>
          ))}
        </div>
      )}
      <Separator />

      {/* New Chat */}
      <div className={cn("px-2 py-2", collapsed && "flex justify-center")}>
        <Button
          variant="outline"
          size={collapsed ? "icon" : "sm"}
          className={cn(!collapsed && "w-full justify-start gap-2")}
          onClick={handleNewChat}
        >
          <Plus className="size-4" />
          {!collapsed && <span>{t("newChat")}</span>}
        </Button>
      </div>

      {/* Conversation List */}
      <ScrollArea className="flex-1">
        <div className={cn("space-y-0.5", collapsed ? "px-1 py-1" : "px-2 py-1")}>
          {conversations
            .filter((c) => !selectedCharId || c.character_id === selectedCharId)
            .map((conv) => (
              <button
                key={conv.id}
                onClick={() => handleSelectConversation(conv)}
                className={cn(
                  "flex w-full items-center rounded-md text-sm transition-colors hover:bg-sidebar-accent",
                  collapsed ? "justify-center p-2" : "gap-2 px-2 py-1.5",
                  currentConversationId === conv.id && "bg-sidebar-accent"
                )}
                title={conv.title || t("untitled")}
              >
                <MessageSquare className="size-4 shrink-0" />
                {!collapsed && (
                  <span className="truncate">{conv.title || t("untitled")}</span>
                )}
              </button>
            ))}
        </div>
      </ScrollArea>

      {/* Navigation */}
      <Separator />
      <div className={cn("space-y-0.5 py-1", collapsed ? "px-1" : "px-2")}>
        {NAV_ITEMS.filter((item) => item.path !== "/").map((item) => {
          const isActive = pathname.startsWith(item.path);
          return (
            <button
              key={item.path}
              onClick={() => router.push(item.path)}
              className={cn(
                "flex w-full items-center rounded-md text-sm transition-colors hover:bg-sidebar-accent",
                collapsed ? "justify-center p-2" : "gap-2 px-2 py-1.5",
                isActive && "bg-sidebar-accent text-sidebar-accent-foreground"
              )}
              title={t(item.labelKey)}
            >
              <item.icon className="size-4 shrink-0" />
              {!collapsed && <span>{t(item.labelKey)}</span>}
            </button>
          );
        })}
      </div>

      {/* Footer */}
      <Separator />
      <div className={cn("flex items-center px-3 py-2 shrink-0", collapsed && "justify-center px-1")}>
        <Button
          variant="ghost"
          size={collapsed ? "icon" : "sm"}
          className={cn(!collapsed && "w-full justify-start gap-2 text-muted-foreground")}
          onClick={handleLogout}
        >
          <LogOut className="size-4" />
          {!collapsed && <span>{t("logout")}</span>}
        </Button>
      </div>

      <CharacterDialog
        open={charDialogOpen}
        onOpenChange={setCharDialogOpen}
        character={null}
        onSaved={refreshChars}
      />
    </>
  );
}
