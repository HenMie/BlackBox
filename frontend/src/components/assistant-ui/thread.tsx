"use client";

import {
  ComposerAddAttachment,
  ComposerAttachments,
  UserMessageAttachments,
} from "@/components/assistant-ui/attachment";
import { File } from "@/components/assistant-ui/file";
import { ThreadFollowupSuggestions } from "@/components/assistant-ui/follow-up-suggestions";
import { Image as AssistantImage } from "@/components/assistant-ui/image";
import { MarkdownText } from "@/components/assistant-ui/markdown-text";
import { MessageTiming } from "@/components/assistant-ui/message-timing";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import {
  ToolGroupContent,
  ToolGroupRoot,
  ToolGroupTrigger,
} from "@/components/assistant-ui/tool-group";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { VirtualizedThreadMessages } from "@/components/assistant-ui/virtualized-thread-messages";
import {
  Composer as ComposerElement,
  ComposerActions as ComposerElementActions,
  ComposerAttachButton,
  ComposerAttachments as ComposerElementAttachments,
  ComposerBar,
  ComposerInput,
  ComposerSend,
  ComposerToolbar,
  ComposerVoiceButton,
} from "@/components/elements/composer";
import { ReasoningPanel } from "@/components/elements/reasoning-panel";
import { StreamingText } from "@/components/elements/streaming-text";
import {
  blackBoxDataPartComponents,
  BlackBoxDataPartRegistry,
} from "@/components/chat/assistant-data-parts";
import { StickerComposerButton } from "@/components/chat/sticker-composer-button";
import { MessageMoreMenu } from "@/components/chat/message-more-menu";
import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import { useBlackBoxAssistantRuntimeActions } from "@/lib/assistant-ui/runtime";
import { toast } from "sonner";
import {
  ActionBarPrimitive,
  AuiIf,
  type AssistantState,
  BranchPickerPrimitive,
  ComposerPrimitive,
  ErrorPrimitive,
  groupPartByType,
  MessagePrimitive,
  SuggestionPrimitive,
  ThreadPrimitive,
  type FileMessagePartComponent,
  type ImageMessagePartComponent,
  type ToolCallMessagePartComponent,
  useAuiState,
} from "@assistant-ui/react";
import {
  ArrowDownIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CopyIcon,
  PencilIcon,
  RefreshCwIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";
import {
  createContext,
  useContext,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type FC,
  type PropsWithChildren,
} from "react";

export type ThreadGroupPart = MessagePrimitive.GroupedParts.GroupPart;

/**
 * Optional component overrides for the thread. `AssistantMessage` and
 * `Welcome` replace whole sections; the remaining slots override how the
 * assistant message renders tool calls and part groups. Tool UIs registered
 * by name (toolkit `render`, `useAssistantDataUI`) take precedence over
 * `ToolFallback`.
 */
export type ThreadComponents = {
  AssistantMessage?: ComponentType | undefined;
  Welcome?: ComponentType | undefined;
  ToolFallback?: ToolCallMessagePartComponent | undefined;
  ToolGroup?:
    | ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>>
    | undefined;
  ReasoningGroup?:
    | ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>>
    | undefined;
  ComposerModelControl?: ComponentType | undefined;
  ComposerContextControl?: ComponentType | undefined;
  ComposerTools?: ComponentType | undefined;
  composerBlockedReason?: string | undefined;
};

export type ThreadProps = {
  components?: ThreadComponents | undefined;
};

const EMPTY_COMPONENTS: ThreadComponents = {};

const ThreadComponentsContext =
  createContext<ThreadComponents>(EMPTY_COMPONENTS);

// Startup exposes a loading placeholder thread; treat it as a new chat so
// the composer mounts centered. Loads after startup keep the docked layout.
const isNewChatView = (s: AssistantState) =>
  s.thread.messages.length === 0 &&
  (!s.thread.isLoading || s.threads.isLoading);

export const Thread: FC<ThreadProps> = ({ components = EMPTY_COMPONENTS }) => {
  const isEmpty = useAuiState(isNewChatView);

  return (
    <ThreadComponentsContext.Provider value={components}>
      <BlackBoxDataPartRegistry />
      <ThreadRoot isEmpty={isEmpty} />
    </ThreadComponentsContext.Provider>
  );
};

const ThreadRoot: FC<{ isEmpty: boolean }> = ({ isEmpty }) => {
  const { Welcome = ThreadWelcome } = useContext(ThreadComponentsContext);
  const viewportRef = useRef<HTMLDivElement>(null);

  return (
    <ThreadPrimitive.Root
      className="aui-root aui-thread-root bg-background @container flex h-full flex-col"
      style={{
        ["--thread-max-width" as string]: "42.5rem",
        ["--composer-bg" as string]: "var(--chat-composer)",
        ["--composer-radius" as string]: "1.75rem",
        ["--composer-padding" as string]: "8px",
      }}
    >
      <ThreadPrimitive.Viewport
        ref={viewportRef}
        turnAnchor="top"
        data-slot="aui_thread-viewport"
        className="relative flex flex-1 flex-col overflow-x-auto overflow-y-scroll scroll-smooth"
      >
        <div
          className={cn(
            "mx-auto flex w-full max-w-(--thread-max-width) flex-1 flex-col px-4 pt-7 sm:px-6 sm:pt-9",
            isEmpty && "justify-center",
          )}
        >
          <AuiIf condition={isNewChatView}>
            <Welcome />
          </AuiIf>

          <VirtualizedThreadMessages
            viewportRef={viewportRef}
            Message={ThreadMessage}
          />

          <ThreadPrimitive.ViewportFooter
            className={cn(
              "aui-thread-viewport-footer flex flex-col gap-4 overflow-visible pb-4 sm:pb-6",
              !isEmpty &&
                "sticky bottom-0 mt-auto rounded-t-(--composer-radius)",
            )}
          >
            <ThreadScrollToBottom />
            <ThreadFollowupSuggestions />
            <Composer />
            <AuiIf condition={(s) => isNewChatView(s) && s.composer.isEmpty}>
              <ThreadSuggestions />
            </AuiIf>
          </ThreadPrimitive.ViewportFooter>
        </div>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
};

const ThreadMessage: FC = () => {
  const { AssistantMessage: AssistantMessageComponent = AssistantMessage } =
    useContext(ThreadComponentsContext);
  const role = useAuiState((s) => s.message.role);
  const isEditing = useAuiState((s) => s.message.composer.isEditing);

  if (isEditing) return <EditComposer />;
  if (role === "user") return <UserMessage />;
  return <AssistantMessageComponent />;
};

const ThreadScrollToBottom: FC = () => {
  const t = useTranslations("chat");
  return (
    <ThreadPrimitive.ScrollToBottom asChild>
      <TooltipIconButton
        tooltip={t("scrollToBottom")}
        variant="outline"
        className="aui-thread-scroll-to-bottom dark:border-border dark:bg-background dark:hover:bg-accent absolute -top-12 z-10 self-center rounded-full p-4 disabled:invisible"
      >
        <ArrowDownIcon />
      </TooltipIconButton>
    </ThreadPrimitive.ScrollToBottom>
  );
};

const ThreadWelcome: FC = () => {
  const t = useTranslations("chat");
  return (
    <div className="aui-thread-welcome-root mb-6 flex flex-col items-center px-4 text-center">
      <h1 className="aui-thread-welcome-message-inner fade-in slide-in-from-bottom-1 animate-in fill-mode-both text-2xl font-semibold duration-200">
        {t("selectOrStart")}
      </h1>
    </div>
  );
};

const ThreadSuggestions: FC = () => {
  return (
    <div className="aui-thread-welcome-suggestions flex w-full flex-wrap items-center justify-center gap-2 px-4">
      <ThreadPrimitive.Suggestions>
        {() => <ThreadSuggestionItem />}
      </ThreadPrimitive.Suggestions>
    </div>
  );
};

const ThreadSuggestionItem: FC = () => {
  return (
    <div className="aui-thread-welcome-suggestion-display fade-in slide-in-from-bottom-2 animate-in fill-mode-both duration-200">
      <SuggestionPrimitive.Trigger send asChild>
        <Button
          variant="ghost"
          className="aui-thread-welcome-suggestion text-foreground hover:bg-muted border-border/60 h-auto gap-1.5 rounded-full border px-3.5 py-1.5 text-sm font-normal whitespace-nowrap transition-colors"
        >
          <SuggestionPrimitive.Title className="aui-thread-welcome-suggestion-text-1" />
          <SuggestionPrimitive.Description className="aui-thread-welcome-suggestion-text-2 empty:hidden" />
        </Button>
      </SuggestionPrimitive.Trigger>
    </div>
  );
};

const Composer: FC = () => {
  const t = useTranslations("chat");
  const {
    ComposerModelControl,
    ComposerContextControl,
    composerBlockedReason,
  } = useContext(ThreadComponentsContext);

  return (
    <ComposerPrimitive.Root className="aui-composer-root relative flex w-full flex-col">
      <ComposerElement className="max-w-none">
        <ComposerPrimitive.AttachmentDropzone asChild>
          <ComposerBar className="data-[dragging=true]:border-ring focus-within:border-[color:var(--chat-accent)] gap-1.5 border-[color:var(--chat-border)] bg-(--composer-bg) p-(--composer-padding) shadow-[0_9px_28px_rgba(87,66,53,0.10)] transition-[border-color,box-shadow] duration-200 focus-within:shadow-[0_11px_34px_rgba(87,66,53,0.14)] data-[dragging=true]:border-dashed data-[dragging=true]:bg-[color:var(--chat-selected)] motion-reduce:transition-none">
            <ComposerElementAttachments className="empty:hidden">
              <ComposerAttachments />
            </ComposerElementAttachments>
            {composerBlockedReason ? (
              <p
                role="alert"
                className="px-3 pt-1 text-xs leading-5 text-destructive"
              >
                {composerBlockedReason}
              </p>
            ) : null}
            <ComposerPrimitive.Input asChild>
              <ComposerInput
                placeholder={composerBlockedReason ?? t("inputPlaceholder")}
                className="aui-composer-input caret-[color:var(--chat-accent)] placeholder:text-muted-foreground/80 min-w-0 flex-1"
                autoFocus
                enterKeyHint="send"
                aria-label={t("messageInputLabel")}
                disabled={Boolean(composerBlockedReason)}
              />
            </ComposerPrimitive.Input>
            <ComposerToolbar>
              <div className="flex min-w-0 items-center gap-1">
                <ComposerExtras />
                {ComposerModelControl ? <ComposerModelControl /> : null}
              </div>
              <ComposerElementActions>
                {ComposerContextControl ? <ComposerContextControl /> : null}
                <ComposerVoiceAction />
                <ComposerAction />
              </ComposerElementActions>
            </ComposerToolbar>
          </ComposerBar>
        </ComposerPrimitive.AttachmentDropzone>
      </ComposerElement>
    </ComposerPrimitive.Root>
  );
};

const ComposerExtras: FC = () => {
  const t = useTranslations("chat");
  const { ComposerTools } = useContext(ThreadComponentsContext);

  return (
    <Popover>
      <PopoverTrigger asChild>
        <ComposerAttachButton
          className="shrink-0 text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
          aria-label={t("composerTools")}
          title={t("composerTools")}
        />
      </PopoverTrigger>
      <PopoverContent align="start" sideOffset={10} className="w-auto min-w-44 p-2">
        <div className="flex items-center gap-1" data-testid="composer-tools-menu">
          <ComposerAddAttachment />
          <StickerComposerButton />
          {ComposerTools ? <ComposerTools /> : null}
        </div>
      </PopoverContent>
    </Popover>
  );
};

const ComposerVoiceAction: FC = () => {
  const t = useTranslations("chat");

  return (
    <AuiIf condition={(s) => s.thread.capabilities.dictation}>
      <AuiIf condition={(s) => s.composer.dictation == null}>
        <ComposerPrimitive.Dictate asChild>
          <ComposerVoiceButton
            active={false}
            className="aui-composer-dictate text-muted-foreground hover:bg-[color:var(--chat-hover)] hover:text-foreground"
            aria-label={t("voiceInput")}
            title={t("voiceInput")}
          />
        </ComposerPrimitive.Dictate>
      </AuiIf>
      <AuiIf condition={(s) => s.composer.dictation != null}>
        <ComposerPrimitive.StopDictation asChild>
          <ComposerVoiceButton
            active
            className="aui-composer-stop-dictation bg-destructive text-destructive-foreground"
            aria-label={t("stopVoiceInput")}
            title={t("stopVoiceInput")}
          />
        </ComposerPrimitive.StopDictation>
      </AuiIf>
    </AuiIf>
  );
};

const ComposerAction: FC = () => {
  const { cancelRun } = useBlackBoxAssistantRuntimeActions();
  const t = useTranslations("chat");
  const { composerBlockedReason } = useContext(ThreadComponentsContext);
  const isEmpty = useAuiState((s) => s.composer.isEmpty);

  return (
    <div className="aui-composer-action-wrapper relative flex items-center">
      <AuiIf condition={(s) => !s.thread.isRunning}>
        <ComposerPrimitive.Send asChild>
          <ComposerSend
            streaming={false}
            idle={isEmpty || Boolean(composerBlockedReason)}
            className="chat-send-button aui-composer-send border-0 shadow-none"
            aria-label={t("send")}
            title={t("send")}
            disabled={Boolean(composerBlockedReason)}
          />
        </ComposerPrimitive.Send>
      </AuiIf>
      <AuiIf condition={(s) => s.thread.isRunning}>
          <ComposerSend
            onClick={() => { void cancelRun().catch((error: unknown) => toast.error(error instanceof Error ? error.message : "取消请求失败")); }}
            streaming
            idle={false}
            className="aui-composer-cancel bg-[color:var(--chat-accent)] text-[color:var(--chat-accent-foreground)] hover:bg-[color:var(--chat-accent-strong)]"
            aria-label={t("stopGenerating")}
            title={t("stopGenerating")}
          />
      </AuiIf>
    </div>
  );
};

const MessageError: FC = () => {
  return (
    <MessagePrimitive.Error>
      <ErrorPrimitive.Root className="aui-message-error-root border-destructive bg-destructive/10 text-destructive dark:bg-destructive/5 mt-2 rounded-md border p-3 text-sm dark:text-red-200">
        <ErrorPrimitive.Message className="aui-message-error-message line-clamp-2" />
      </ErrorPrimitive.Root>
    </MessagePrimitive.Error>
  );
};

const AssistantTextPart: FC = () => {
  const part = useAuiState((s) => s.part);
  const text = part.type === "text" ? part.text : "";
  const streaming = part.type === "text" && part.status.type === "running";
  const segments = useMemo(() => [{ text }], [text]);

  // Keep the existing markdown renderer for completed or structured text. The
  // Elements streaming treatment is reserved for plain text while tokens are
  // arriving so code blocks and markdown syntax never flash as raw text.
  const canStreamPlainText = streaming && !/[\n\r`*_#[\]]/.test(text);
  if (!canStreamPlainText) return <MarkdownText />;

  const count = text.split(" ").filter(Boolean).length;
  return (
    <StreamingText
      segments={segments}
      count={count}
      streaming
      className="aui-streaming-text min-h-0 max-w-none text-[15px] leading-[1.75] text-foreground"
      aria-label="Streaming assistant response"
    />
  );
};

const AssistantReasoningPanel: FC<{ group: ThreadGroupPart }> = ({ group }) => {
  const t = useTranslations("chat");
  const parts = useAuiState((s) => s.message.parts);
  const steps = useMemo(
    () =>
      group.indices.flatMap((partIndex, index) => {
        const part = parts[partIndex];
        return part?.type === "reasoning"
          ? [
              {
                title: `${t("thinkingProcess")} ${index + 1}`,
                body: part.text,
              },
            ]
          : [];
      }),
    [group.indices, parts, t],
  );
  const streaming = group.status.type === "running";
  const [userOpen, setUserOpen] = useState(false);
  const panelOpen = streaming || userOpen;

  if (steps.length === 0) return null;

  return (
    <ReasoningPanel
      steps={steps}
      visibleSteps={steps.length}
      streaming={streaming}
      open={panelOpen}
      onOpenChange={setUserOpen}
      restingLabel={t("thinkingProcess")}
      className="aui-reasoning-panel mb-4 max-w-none"
    />
  );
};

const AssistantMessage: FC = () => {
  const t = useTranslations("chat");
  const {
    ToolFallback: ToolFallbackComponent = ToolFallback,
    ToolGroup,
    ReasoningGroup,
  } = useContext(ThreadComponentsContext);

  const ACTION_BAR_PT = "pt-1.5";
  // Keep the action bar inside the contained root's paint box, then cancel its reserved space in flow.
  const ACTION_BAR_HEIGHT = `min-h-7.5 ${ACTION_BAR_PT}`;

  return (
    <MessagePrimitive.Root
      data-slot="aui_assistant-message-root"
      data-role="assistant"
      className="fade-in slide-in-from-bottom-1 animate-in relative -mb-7.5 pb-7.5 duration-150 [contain-intrinsic-size:auto_200px] [content-visibility:auto]"
    >
      <div
        data-slot="aui_assistant-message-content"
        className="max-w-[92%] px-2 py-2 text-[15px] leading-[1.75] text-foreground wrap-break-word"
      >
        <MessagePrimitive.GroupedParts
          groupBy={groupPartByType({
            reasoning: ["group-chainOfThought", "group-reasoning"],
            "tool-call": ["group-chainOfThought", "group-tool"],
            "standalone-tool-call": [],
          })}
        >
          {({ part, children }) => {
            switch (part.type) {
              case "group-chainOfThought":
                return <div data-slot="aui_chain-of-thought">{children}</div>;
              case "group-tool":
                if (ToolGroup) {
                  return <ToolGroup group={part}>{children}</ToolGroup>;
                }
                return (
                  <ToolGroupRoot variant="ghost">
                    <ToolGroupTrigger
                      count={part.indices.length}
                      active={part.status.type === "running"}
                    />
                    <ToolGroupContent>{children}</ToolGroupContent>
                  </ToolGroupRoot>
                );
              case "group-reasoning": {
                if (ReasoningGroup) {
                  return (
                    <ReasoningGroup group={part}>{children}</ReasoningGroup>
                  );
                }
                return <AssistantReasoningPanel group={part} />;
              }
              case "text":
                return <AssistantTextPart />;
              case "reasoning":
                return <span data-slot="aui_reasoning-part">{part.text}</span>;
              case "tool-call":
                return part.toolUI ?? <ToolFallbackComponent {...part} />;
              case "data":
                return part.dataRendererUI;
              case "file":
                return (
                  <div data-slot="aui_assistant-message-file" className="py-1">
                    <File {...part} />
                  </div>
                );
              case "image":
                return (
                  <div data-slot="aui_assistant-message-image" className="py-1">
                    <AssistantImage {...part} />
                  </div>
                );
              case "indicator":
                return (
                  <span
                    data-slot="aui_assistant-message-indicator"
                    className="animate-pulse font-sans"
                    aria-label={t("assistantWorking")}
                  >
                    {"●"}
                  </span>
                );
              default:
                return null;
            }
          }}
        </MessagePrimitive.GroupedParts>
        <MessageError />
      </div>

      <div
        data-slot="aui_assistant-message-footer"
        className={cn("ms-2 flex items-center", ACTION_BAR_HEIGHT)}
      >
        <BranchPicker />
        <AssistantActionBar />
      </div>
    </MessagePrimitive.Root>
  );
};

const AssistantActionBar: FC = () => {
  const t = useTranslations("chat");
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      className="aui-assistant-action-bar-root text-muted-foreground animate-in fade-in col-start-3 row-start-2 -ms-1 flex gap-1 duration-200"
    >
      <ActionBarPrimitive.Copy asChild>
        <TooltipIconButton tooltip={t("copy")}>
          <AuiIf condition={(s) => s.message.isCopied}>
            <CheckIcon className="animate-in zoom-in-50 fade-in duration-200 ease-out" />
          </AuiIf>
          <AuiIf condition={(s) => !s.message.isCopied}>
            <CopyIcon className="animate-in zoom-in-75 fade-in duration-150" />
          </AuiIf>
        </TooltipIconButton>
      </ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Reload asChild>
        <TooltipIconButton tooltip={t("regenerate")}>
          <RefreshCwIcon />
        </TooltipIconButton>
      </ActionBarPrimitive.Reload>
      <MessageTiming />
      <MessageMoreMenu allowEdit allowExport />
    </ActionBarPrimitive.Root>
  );
};

const UserFilePart: FileMessagePartComponent = (part) => (
  <div data-slot="aui_user-message-file" className="py-1">
    <File {...part} />
  </div>
);

const UserImagePart: ImageMessagePartComponent = (part) => (
  <div data-slot="aui_user-message-image" className="py-1">
    <AssistantImage {...part} />
  </div>
);

const UserMessage: FC = () => {
  return (
    <MessagePrimitive.Root
      data-slot="aui_user-message-root"
      className="fade-in slide-in-from-bottom-1 animate-in grid auto-rows-auto grid-cols-[minmax(48px,1fr)_auto] content-start gap-y-2 px-2 duration-150 [contain-intrinsic-size:auto_200px] [content-visibility:auto] [&:where(>*)]:col-start-2"
      data-role="user"
    >
      <UserMessageAttachments />

      <div className="aui-user-message-content-wrapper relative col-start-2 min-w-0">
        <div className="aui-user-message-content peer max-w-[34rem] rounded-[1.35rem] rounded-tr-md bg-[color:var(--chat-user-bubble)] px-5 py-3 text-[15px] leading-6 text-foreground shadow-[0_5px_18px_rgba(125,78,58,0.07)] wrap-break-word empty:hidden">
          <MessagePrimitive.Parts
            components={{
              File: UserFilePart,
              Image: UserImagePart,
              data: blackBoxDataPartComponents,
            }}
          />
        </div>
        <div className="aui-user-action-bar-wrapper absolute start-0 top-1/2 -translate-x-full -translate-y-1/2 pe-2 peer-empty:hidden rtl:translate-x-full">
          <UserActionBar />
        </div>
      </div>

      <BranchPicker
        data-slot="aui_user-branch-picker"
        className="col-span-full col-start-1 row-start-3 -me-1 justify-end"
      />
    </MessagePrimitive.Root>
  );
};

const UserActionBar: FC = () => {
  const t = useTranslations("chat");
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      className="aui-user-action-bar-root flex flex-col items-end"
    >
      <ActionBarPrimitive.Edit asChild>
        <TooltipIconButton tooltip={t("edit")} className="aui-user-action-edit">
          <PencilIcon />
        </TooltipIconButton>
      </ActionBarPrimitive.Edit>
      <MessageMoreMenu allowEdit={false} allowExport={false} />
    </ActionBarPrimitive.Root>
  );
};

const EditComposer: FC = () => {
  const commonT = useTranslations("common");
  return (
    <MessagePrimitive.Root
      data-slot="aui_edit-composer-wrapper"
      className="flex flex-col px-2 [contain-intrinsic-size:auto_200px] [content-visibility:auto]"
    >
      <ComposerPrimitive.Root className="aui-edit-composer-root border-border/60 dark:border-muted-foreground/15 ms-auto flex w-full max-w-[85%] flex-col rounded-(--composer-radius) border bg-(--composer-bg) shadow-[0_4px_16px_-8px_rgba(0,0,0,0.08),0_1px_2px_rgba(0,0,0,0.04)] dark:shadow-none">
        <ComposerPrimitive.Input
          className="aui-edit-composer-input text-foreground min-h-14 w-full resize-none bg-transparent px-4 pt-3 pb-1 text-base outline-none"
          autoFocus
        />
        <div className="aui-edit-composer-footer mx-2.5 mb-2.5 flex items-center gap-1.5 self-end">
          <ComposerPrimitive.Cancel asChild>
            <Button
              variant="ghost"
              size="sm"
              className="h-8 rounded-full px-3.5"
            >
              {commonT("cancel")}
            </Button>
          </ComposerPrimitive.Cancel>
          <ComposerPrimitive.Send asChild>
            <Button size="sm" className="h-8 rounded-full px-3.5">
              {commonT("save")}
            </Button>
          </ComposerPrimitive.Send>
        </div>
      </ComposerPrimitive.Root>
    </MessagePrimitive.Root>
  );
};

const BranchPicker: FC<BranchPickerPrimitive.Root.Props> = ({
  className,
  ...rest
}) => {
  const t = useTranslations("chat");
  return (
    <BranchPickerPrimitive.Root
      hideWhenSingleBranch
      className={cn(
        "aui-branch-picker-root text-muted-foreground -ms-2 me-2 inline-flex items-center text-xs",
        className,
      )}
      {...rest}
    >
      <BranchPickerPrimitive.Previous asChild>
        <TooltipIconButton tooltip={t("previousBranch")}>
          <ChevronLeftIcon />
        </TooltipIconButton>
      </BranchPickerPrimitive.Previous>
      <span className="aui-branch-picker-state font-medium">
        <BranchPickerPrimitive.Number /> / <BranchPickerPrimitive.Count />
      </span>
      <BranchPickerPrimitive.Next asChild>
        <TooltipIconButton tooltip={t("nextBranch")}>
          <ChevronRightIcon />
        </TooltipIconButton>
      </BranchPickerPrimitive.Next>
    </BranchPickerPrimitive.Root>
  );
};
