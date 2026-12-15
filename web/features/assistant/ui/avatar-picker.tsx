"use client";

import { useTranslations } from "@/lib/i18n-client";
import type { Look } from "../contracts";
import { AVATARS } from "../lib/kiboop-avatars";
import styles from "./avatar-picker.module.css";
import { Kiboop } from "./kiboop";

type Props = { value: Look; onChange: (look: Look) => void };

/** The four Kiboops as a radio group; the picked one waves hello. */
export function AvatarPicker({ value, onChange }: Props) {
  const t = useTranslations("assistant.look");
  return (
    <fieldset className={styles.picker}>
      <legend className={styles.legend}>{t("legend")}</legend>
      {AVATARS.map((avatar) => (
        <label className={styles.option} key={avatar}>
          <input
            checked={value.avatar === avatar}
            className={styles.radio}
            name="kiboop-avatar"
            onChange={() => onChange({ avatar })}
            type="radio"
            value={avatar}
          />
          <Kiboop avatar={avatar} size={72} still={value.avatar !== avatar} waving />
          <span className={styles.name}>{t(`avatars.${avatar}`)}</span>
        </label>
      ))}
    </fieldset>
  );
}
