"use client";

import { FloatingPanel } from "@sld/ui/floating-panel";
import { IconButton } from "@sld/ui/icon-button";
import { Skeleton } from "@sld/ui/skeleton";
import { Tabs } from "@sld/ui/tabs";
import { Maximize2, MessageSquarePlus, Minimize2, MoveDiagonal2, Palette } from "lucide-react";
import { useTranslations } from "@/lib/i18n-client";
import dynamic from "next/dynamic";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type CSSProperties, type PointerEvent } from "react";
import { opensPage } from "../lib/opens-page";
import type { useDragPosition } from "../lib/use-drag-position";
import { sidebarEdge, viewport, type Position } from "../lib/drag-position";
import type { Mood } from "../lib/mood";
import { useLook } from "../lib/use-look";
import type { usePanelSize } from "../lib/use-panel-size";
import styles from "./companion.module.css";
import { useAssistantDock, type Section } from "./dock-context";
import { HistoryList } from "./history-list";
import { LookDialog } from "./look-panel";
import { NoticeList } from "./notice-list";
import { MascotArt } from "./mascot-art";

// Loaded on first open: keeps the AG-UI client out of the initial bundle.
const AssistantChat = dynamic(() => import("./assistant-chat"), {
  ssr: false,
  loading: () => <Skeleton height={120} />,
});

export const PANEL_ID = "assistant-panel";

const SMALL_SCREEN = "(max-width: 640px)";

/** Phones get the chat full screen: the floating size and drag make no sense there. */
function useSmallScreen() {
  const [small, setSmall] = useState(false);
  useEffect(() => {
    const query = window.matchMedia(SMALL_SCREEN);
    const update = () => setSmall(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return small;
}

type Props = {
  unread: number;
  drag: ReturnType<typeof useDragPosition>;
  panel: ReturnType<typeof usePanelSize>;
  anchor: Position;
  mood: Mood;
  onClose: () => void;
};

/** The title bar drags the assistant and its chat together (its buttons stay buttons). */
function titleBarDrag(drag: Props["drag"]) {
  const { onPointerDown, onPointerMove, onPointerUp } = drag.handlers;
  const release = () => (onPointerUp(), drag.consumeDrag());
  return {
    onPointerDown: (event: PointerEvent<HTMLElement>) =>
      (event.target as Element).closest("button") ? undefined : onPointerDown(event),
    onPointerMove,
    onPointerUp: release,
    onPointerCancel: release,
  };
}

type GripProps = { label: string; handlers: ReturnType<typeof usePanelSize>["handlers"] };

function ResizeGrip({ label, handlers }: GripProps) {
  return (
    <button type="button" className={styles.grip} aria-label={label} {...handlers}>
      <MoveDiagonal2 size={12} aria-hidden="true" />
    </button>
  );
}

const SECTIONS: Record<string, Section> = { chat: "chat", notices: "notices", history: "history" };

/** Chat, notices and the saved conversations. */
function CompanionTabs({ unread, onOpenPage }: { unread: number; onOpenPage: () => void }) {
  const t = useTranslations("assistant");
  const dock = useAssistantDock();
  const chat = (
    <AssistantChat
      key={dock.session.id}
      initialPrompt={dock.pendingPrompt}
      onPromptSent={dock.clearPrompt}
    />
  );
  return (
    // A link to the page already behind changes no path, so the click itself counts.
    <div className={styles.tabs} onClick={(event) => opensPage(event) && onOpenPage()}>
      <Tabs
        label={t("companion.sections")}
        activeId={dock.section}
        onChange={(id) => dock.setSection(SECTIONS[id] ?? "chat")}
        items={[
          { id: "chat", label: t("companion.chat"), content: chat },
          {
            id: "notices",
            label: t("companion.noticesTab", { count: unread }),
            content: <NoticeList />,
          },
          ...(dock.history
            ? [
                {
                  id: "history",
                  label: t("companion.historyTab"),
                  content: <HistoryList />,
                },
              ]
            : []),
        ]}
      />
    </div>
  );
}

type ActionsProps = {
  maximized: boolean;
  onMaximize: () => void;
  onStyle: () => void;
};

/** A clean conversation; the one on screen stays in the history. */
function NewChatButton() {
  const t = useTranslations("assistant");
  const dock = useAssistantDock();
  if (!dock.history) return null;
  const startNew = () => (dock.startNew(), dock.setSection("chat"));
  return (
    <IconButton
      label={t("companion.newChat")}
      icon={<MessageSquarePlus size={18} />}
      disabled={dock.running}
      onClick={startNew}
    />
  );
}

/** Title bar buttons: new chat, the look picker and full screen/restore. */
function PanelActions({ maximized, onMaximize, onStyle }: ActionsProps) {
  const t = useTranslations("assistant");
  const SizeIcon = maximized ? Minimize2 : Maximize2;
  return (
    <>
      <NewChatButton />
      <IconButton label={t("look.title")} icon={<Palette size={18} />} onClick={onStyle} />
      <IconButton
        label={maximized ? t("companion.restore") : t("companion.maximize")}
        icon={<SizeIcon size={18} />}
        onClick={onMaximize}
      />
    </>
  );
}

export function CompanionPanel(props: Props) {
  const { unread, drag, panel, anchor, mood, onClose } = props;
  const t = useTranslations("assistant");
  const common = useTranslations("common");
  const dock = useAssistantDock();
  const look = useLook();
  const { size, handlers: resize } = panel;
  const [styling, setStyling] = useState(false);
  const [chosenMax, setMaximized] = useState(false);
  const small = useSmallScreen();
  const maximized = chosenMax || small;
  // Full screen hides the page: whatever opens one, a link or Kiboop, makes room for it.
  const uncover = () => (small ? dock.close() : setMaximized(false));
  const pathname = usePathname();
  const shown = useRef(pathname);
  useEffect(() => {
    if (shown.current === pathname) return;
    shown.current = pathname;
    uncover();
  });
  // Full screen or not, the sidebar stays in view.
  const jelly = {
    "--sx": drag.stretch.x,
    "--sy": drag.stretch.y,
    ...(maximized ? { left: sidebarEdge() + 8 } : {}),
  } as CSSProperties;
  const fitted = { ...size, width: Math.min(size.width, viewport()[0] - 16) };
  return (
    <>
      <FloatingPanel
        id={PANEL_ID}
        open={dock.open}
        title={t("title")}
        closeLabel={common("close")}
        onClose={onClose}
        anchor={anchor}
        size={fitted}
        className={styles.panel}
        style={jelly}
        dragHandle={titleBarDrag(drag)}
        resizer={<ResizeGrip label={t("companion.resize")} handlers={resize} />}
        maximized={maximized}
        leading={<MascotArt mood={mood} look={look} size={36} />}
        actions={
          <PanelActions
            maximized={maximized}
            onMaximize={() => setMaximized(!chosenMax)}
            onStyle={() => setStyling(true)}
          />
        }
      >
        <CompanionTabs unread={unread} onOpenPage={uncover} />
      </FloatingPanel>
      {/* Outside the panel: Escape in the dialog must not close the chat too. */}
      {styling && <LookDialog onClose={() => setStyling(false)} />}
    </>
  );
}
