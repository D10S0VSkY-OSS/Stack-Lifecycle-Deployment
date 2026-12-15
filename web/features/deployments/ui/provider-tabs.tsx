"use client";

import { AwsLogo, AzureLogo, GcpLogo } from "@sld/ui/provider-logos";
import { TechLogo } from "@sld/ui/tech-logos";
import { Boxes, Layers, Minus, Plus, Server } from "lucide-react";
import { useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";
import { cloudCounts, visibleClouds, type Cloud } from "../lib/kinds";
import styles from "./provider-tabs.module.css";

const LOGOS: Record<Cloud, React.ReactNode> = {
  aws: <AwsLogo size={18} />,
  gcp: <GcpLogo size={18} />,
  azure: <AzureLogo size={18} />,
  vps: <Server aria-hidden size={18} />,
  kubernetes: <TechLogo name="kubernetes" size={18} />,
  vsphere: <TechLogo name="vmware" size={18} />,
  other: <Boxes aria-hidden size={18} />,
};

type Props = { deploys: Deployment[]; active: string; onSelect: (cloud: string) => void };

function Tab(props: {
  pressed: boolean;
  label: string;
  count: number;
  icon: React.ReactNode;
  onClick: () => void;
}) {
  const t = useTranslations("clouds");
  return (
    <button
      aria-label={t("tabCount", { name: props.label, count: props.count })}
      aria-pressed={props.pressed}
      className={styles.tab}
      onClick={props.onClick}
      type="button"
    >
      {props.icon}
      <span aria-hidden>{props.label}</span>
      <span aria-hidden className={styles.count}>
        {props.count}
      </span>
    </button>
  );
}

/** One tab per provider with its count and logo; empty ones hide until "+" shows them. */
export function ProviderTabs({ deploys, active, onSelect }: Props) {
  const t = useTranslations("clouds");
  const [all, setAll] = useState(false);
  const counts = cloudCounts(deploys);
  return (
    <div aria-label={t("tabs")} className={styles.bar} role="group">
      <Tab
        count={deploys.length}
        icon={<Layers aria-hidden size={18} />}
        label={t("all")}
        onClick={() => onSelect("")}
        pressed={!active}
      />
      {visibleClouds(counts, active, all).map((cloud) => (
        <Tab
          count={counts[cloud]}
          icon={LOGOS[cloud]}
          key={cloud}
          label={t(`names.${cloud}`)}
          onClick={() => onSelect(cloud)}
          pressed={active === cloud}
        />
      ))}
      <button
        aria-label={t(all ? "less" : "more")}
        className={styles.more}
        onClick={() => setAll(!all)}
        title={t(all ? "less" : "more")}
        type="button"
      >
        {all ? <Minus aria-hidden size={16} /> : <Plus aria-hidden size={16} />}
      </button>
    </div>
  );
}
