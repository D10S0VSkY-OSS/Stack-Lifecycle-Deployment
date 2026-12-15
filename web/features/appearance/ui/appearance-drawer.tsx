"use client";

import { Button } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { DEFAULT_PRESET } from "@sld/ui/theme-presets";
import { useState } from "react";
import { useLook, useLookPreview } from "@/features/assistant/lib/use-look";
import { AvatarPicker } from "@/features/assistant/ui/avatar-picker";
import { useTranslations } from "@/lib/i18n-client";
import { useBrandingDraft } from "../lib/use-branding-draft";
import { useAppearance } from "./appearance-provider";
import styles from "./appearance.module.css";
import { BrandForm } from "./brand-form";
import { ThemePresetPicker } from "./theme-preset-picker";

type Message = { text: string; error: boolean } | null;

/** The person's own mascot: not behind branding:write, saved for them alone. */
function MascotSection({ preview }: { preview: ReturnType<typeof useLookPreview>["preview"] }) {
  const t = useTranslations("appearance.drawer");
  return (
    <section aria-labelledby="appearance-mascot" className={styles.section}>
      <h3 className={styles.sectionTitle} id="appearance-mascot">
        {t("mascot")}
      </h3>
      <p className={styles.help}>{t("mascotHelp")}</p>
      <AvatarPicker onChange={preview} value={useLook()} />
    </section>
  );
}

/** Everything in a draft: painted live, saved on "Guardar", dropped on any other way out. */
function DrawerBody({ onClose }: { onClose: () => void }) {
  const t = useTranslations("appearance");
  const { canEdit } = useAppearance();
  const draft = useBrandingDraft();
  const look = useLookPreview();
  const [message, setMessage] = useState<Message>(null);
  async function save() {
    const refusal = await draft.commit();
    if (refusal) return setMessage({ text: t(`brand.errors.${refusal}`), error: true });
    const lookSaved = await look.commit().then(() => true, () => false);
    setMessage(
      lookSaved ? { text: t("drawer.saved"), error: false } : { text: t("drawer.lookFailed"), error: true },
    );
  }
  return (
    <div className={styles.drawer}>
      <p className={styles.note}>{t(canEdit ? "shared" : "readOnly")}</p>
      {/* A disabled fieldset turns every control inside it off: a read-only view. */}
      <fieldset className={styles.controls} disabled={!canEdit}>
        <ThemePresetPicker
          onChange={(preset) => draft.set({ preset })}
          value={draft.branding.preset ?? DEFAULT_PRESET}
        />
        <BrandForm draft={draft} />
      </fieldset>
      <MascotSection preview={look.preview} />
      <div className={styles.drawerFooter}>
        <p className={message?.error ? styles.error : styles.status} role="status">
          {message?.text}
        </p>
        <div className={styles.actions}>
          <Button disabled={draft.issues.length > 0} onClick={() => void save()} type="button">
            {t("brand.save")}
          </Button>
          <Button onClick={onClose} type="button" variant="outline">
            {t("drawer.discard")}
          </Button>
        </div>
      </div>
    </div>
  );
}

/** Appearance as a side sheet over the live app: Esc, the close button or "Descartar" undo it. */
export function AppearanceDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const t = useTranslations("appearance");
  const common = useTranslations("common");
  const { ready } = useAppearance();
  return (
    <Dialog
      className={styles.sheet}
      closeLabel={common("close")}
      onClose={onClose}
      open={open}
      size="side"
      title={t("title")}
    >
      {/* Mounted only while open: closing unmounts the draft, which drops its preview.
          Starts again from the workspace's branding once it has been fetched. */}
      {open ? <DrawerBody key={String(ready)} onClose={onClose} /> : null}
    </Dialog>
  );
}
