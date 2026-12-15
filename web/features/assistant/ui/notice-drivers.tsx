"use client";

import { useTranslations } from "@/lib/i18n-client";
import type { Notice } from "../contracts";
import { noticeDrivers } from "../lib/notice-text";
import styles from "./notices.module.css";

/** What caused a notice (top cost changes, drifting resources), when the routine says. */
export function NoticeDrivers({ notice }: { notice: Notice }) {
  const t = useTranslations("assistant.notices.drivers");
  const drivers = noticeDrivers(notice);
  if (drivers.length === 0) return null;
  return (
    <div className={styles.drivers}>
      <p className={styles.driversTitle}>{t("title")}</p>
      <ul className={styles.driverList}>
        {drivers.map((d) => (
          <li key={`${d.label}:${d.name}`}>
            {d.label && <span className={styles.driverDimension}>{d.label} </span>}
            {t("line", { name: d.name, delta: d.delta })}
          </li>
        ))}
      </ul>
    </div>
  );
}
