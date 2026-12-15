"use client";

import { use } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Button } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { OnboardingFrame } from "@/features/onboarding/ui/onboarding-frame";
import { sld } from "@/lib/sld";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";

type Preview = { workspace_name: string; inviter: string; role: string; expires_at: string };

/** An invitation is shown first; joining happens only when the invitee clicks accept. */
export default function InvitationPage({ params }: { params: Promise<{ token: string }> }) {
  const path = `/api/v2/invitations/${encodeURIComponent(use(params).token)}`;
  const t = useTranslations("members.accept");
  const tag = useIntlTag();
  const router = useRouter();
  const preview = useQuery({
    queryKey: ["invitation", path],
    queryFn: () => sld<Preview>(path),
    retry: false,
  });
  const accept = useMutation({
    mutationFn: () => sld<{ workspace_slug: string }>(`${path}/accept`, { method: "POST" }),
    onSuccess: (joined) => router.replace(`/w/${encodeURIComponent(joined.workspace_slug)}/`),
  });
  const invite = preview.data;
  const failed = preview.isError || accept.isError;
  const intro = invite
    ? t("intro", { inviter: invite.inviter, workspace: invite.workspace_name, role: invite.role })
    : failed
      ? t("failed")
      : t("loading");
  return (
    <OnboardingFrame intro={intro} step={1} title={t("title")}>
      <div className="flex flex-col items-center gap-4">
        {invite && !failed ? (
          <>
            <p className="text-sm text-muted-foreground">
              {t("expires", { date: new Date(invite.expires_at).toLocaleDateString(tag) })}
            </p>
            <div className="flex gap-3">
              <Button disabled={accept.isPending} onClick={() => accept.mutate()}>
                {t("accept")}
              </Button>
              <Link className="sld-btn sld-btn-ghost" href="/">
                {t("decline")}
              </Link>
            </div>
          </>
        ) : null}
        {failed ? (
          <Link className="sld-btn sld-btn-outline" href="/">
            {t("goHome")}
          </Link>
        ) : null}
        {!invite && !failed ? <BrandSpinner size={32} /> : null}
      </div>
    </OnboardingFrame>
  );
}
