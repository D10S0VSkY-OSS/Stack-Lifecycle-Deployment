"use client";

import {
  CardApi,
  ColumnApi,
  DividerApi,
  IconApi,
  ListApi,
  ModalApi,
  RowApi,
  TabsApi,
  TextApi,
} from "@a2ui/web_core/catalogs/basic/v1";
import { createComponentImplementation } from "@a2ui/react";
import { Card } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { Tabs } from "@sld/ui/tabs";
import { useTranslations } from "@/lib/i18n-client";
import { useState, type CSSProperties, type ReactNode } from "react";
import styles from "./a2ui.module.css";
import { iconFor } from "./icons";
import { InModalTrigger } from "./inputs";

type ChildRef = string | { id: string; basePath: string };
type Build = (id: string, basePath?: string) => ReactNode;

const FLEX: Record<string, string> = {
  start: "flex-start",
  end: "flex-end",
  center: "center",
  stretch: "stretch",
  spaceBetween: "space-between",
  spaceAround: "space-around",
  spaceEvenly: "space-evenly",
};

function grow(weight: number | undefined): CSSProperties | undefined {
  return weight === undefined ? undefined : { flex: weight };
}

function children(refs: ChildRef[] | undefined, build: Build): ReactNode {
  return (refs ?? []).map((ref) =>
    typeof ref === "string" ? build(ref) : build(ref.id, ref.basePath),
  );
}

type FlexProps = {
  children?: ChildRef[];
  justify?: string;
  align?: string;
  weight?: number;
};

function flex(direction: "row" | "column", props: FlexProps, build: Build) {
  const style: CSSProperties = {
    flexDirection: direction,
    justifyContent: FLEX[props.justify ?? "start"],
    alignItems: FLEX[props.align ?? "stretch"],
    ...grow(props.weight),
  };
  return (
    <div className={styles.flex} style={style}>
      {children(props.children, build)}
    </div>
  );
}

export const A2uiText = createComponentImplementation(TextApi, ({ props }) => (
  <p
    className={props.variant === "caption" ? styles.caption : styles.text}
    style={grow(props.weight)}
  >
    {props.text}
  </p>
));

export const A2uiIcon = createComponentImplementation(IconApi, ({ props }) => {
  const Icon = typeof props.name === "string" ? iconFor(props.name) : null;
  return Icon ? <Icon className={styles.icon} aria-hidden /> : null;
});

export const A2uiRow = createComponentImplementation(RowApi, ({ props, buildChild }) =>
  flex("row", props, buildChild),
);

export const A2uiColumn = createComponentImplementation(ColumnApi, ({ props, buildChild }) =>
  flex("column", props, buildChild),
);

export const A2uiList = createComponentImplementation(ListApi, ({ props, buildChild }) => {
  const direction = props.direction === "horizontal" ? "row" : "column";
  return flex(direction, props, buildChild);
});

export const A2uiCard = createComponentImplementation(CardApi, ({ props, buildChild }) => (
  <Card className={styles.card} style={grow(props.weight)}>
    {buildChild(props.child)}
  </Card>
));

export const A2uiDivider = createComponentImplementation(DividerApi, ({ props }) => (
  <hr className={props.axis === "vertical" ? styles.dividerVertical : styles.divider} />
));

export const A2uiTabs = createComponentImplementation(TabsApi, ({ props, buildChild }) => {
  const t = useTranslations("assistant.a2ui");
  const items = props.tabs.map((tab, index) => ({
    id: String(index),
    label: tab.title,
    content: buildChild(tab.child),
  }));
  return <Tabs label={t("tabs")} items={items} />;
});

export const A2uiModal = createComponentImplementation(ModalApi, ({ props, buildChild }) => {
  const t = useTranslations("assistant.a2ui");
  const [open, setOpen] = useState(false);
  return (
    <>
      {/* The trigger is usually a Button; any click inside it opens the dialog. */}
      <div className={styles.trigger} onClickCapture={() => setOpen(true)}>
        <InModalTrigger.Provider value>{buildChild(props.trigger)}</InModalTrigger.Provider>
      </div>
      <Dialog
        open={open}
        title={t("details")}
        closeLabel={t("close")}
        onClose={() => setOpen(false)}
      >
        {buildChild(props.content)}
      </Dialog>
    </>
  );
});
