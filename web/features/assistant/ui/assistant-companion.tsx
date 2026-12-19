"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "@/lib/i18n-client";
import { usePathname } from "next/navigation";
import { useRef, useState, type CSSProperties } from "react";
import { useDragPosition } from "../lib/use-drag-position";
import { useGluedPanel } from "../lib/use-glued-panel";
import type { Mood } from "../lib/mood";
import { useLook } from "../lib/use-look";
import { usePanelSize } from "../lib/use-panel-size";
import { useMascotMood } from "../lib/use-mascot-mood";
import { useWave } from "../lib/use-wave";
import styles from "./companion.module.css";
import { useAssistantApi } from "../api";
import { CompanionPanel, PANEL_ID } from "./companion-panel";
import { useAssistantDock } from "./dock-context";
import { noticeKeys } from "./notice-list";
import { NoticeBubble } from "./notice-bubble";
import { MascotArt } from "./mascot-art";

const UNREAD_POLL_MS = 60_000;

/** Open notices the person has not read yet; 0 while the API is unreachable. */
export function useUnread() {
  const { unreadNotices, ready } = useAssistantApi();
  const { data } = useQuery({
    queryKey: noticeKeys.unread,
    queryFn: () => unreadNotices().catch(() => 0),
    enabled: ready,
    refetchInterval: UNREAD_POLL_MS,
  });
  return data ?? 0;
}

type Stretch = { x: number; y: number };
type FaceProps = { stretch: Stretch; unread: number; mood: Mood };

function LauncherFace({ stretch, unread, mood }: FaceProps) {
  const look = useLook();
  const waving = useWave(mood, unread);
  const jelly = { "--sx": stretch.x, "--sy": stretch.y } as CSSProperties;
  return (
    <>
      <span className={styles.jelly} style={jelly} data-mood={mood}>
        <MascotArt mood={mood} look={look} waving={waving} />
      </span>
      {unread > 0 && (
        <span className={styles.count} aria-hidden="true">
          {unread > 9 ? "9+" : unread}
        </span>
      )}
    </>
  );
}

/** The floating assistant; the create page has the chat in the page itself. */
export function AssistantCompanion() {
  return usePathname() === "/create" ? null : <Companion />;
}

function Companion() {
  const t = useTranslations("assistant");
  const dock = useAssistantDock();
  const drag = useDragPosition();
  const { position, stretch, consumeDrag, handlers } = drag;
  const panel = usePanelSize();
  const anchor = useGluedPanel(drag, panel.size, dock.open, dock.beside);
  const launcher = useRef<HTMLButtonElement>(null);
  const [opened, setOpened] = useState(false);
  const unread = useUnread();
  const mood = useMascotMood(launcher, dock.running, dock.open, unread);
  if (dock.open && !opened) setOpened(true); // stays mounted once opened: closing keeps the talk

  // The launcher is shown again only after this render: focus it on the next frame.
  const close = () => (dock.close(), requestAnimationFrame(() => launcher.current?.focus()));
  return (
    <>
      <button
        ref={launcher}
        type="button"
        className={styles.launcher}
        hidden={dock.open} // open, the mascot lives in the chat's title bar
        style={{ right: position.right, bottom: position.bottom }}
        aria-label={`${dock.open ? t("companion.close") : t("companion.open")}${
          unread ? `. ${t("companion.unread", { count: unread })}` : ""
        }`}
        aria-expanded={dock.open}
        aria-controls={PANEL_ID}
        onClick={() => consumeDrag() || dock.toggle()}
        {...handlers}
      >
        <LauncherFace {...{ stretch, unread, mood }} />
      </button>
      <NoticeBubble unread={unread} at={position} />
      {opened && (
        <CompanionPanel
          unread={unread}
          drag={drag}
          panel={panel}
          anchor={anchor}
          mood={mood}
          onClose={close}
        />
      )}
    </>
  );
}
