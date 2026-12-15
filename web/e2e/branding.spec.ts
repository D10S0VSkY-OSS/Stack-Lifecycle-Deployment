import { expect, test, type Browser, type Page } from "@playwright/test";

/**
 * Workspace branding is shared: an owner uploads a logo, picks a preset and renames the
 * platform; another member of the same workspace (without branding:write) sees it in a
 * read-only "Apariencia". E2E_OWNER / E2E_MEMBER (+ _PASS) name both people, E2E_LOGO a
 * PNG to upload; SHOTS_DIR, when set, keeps a screenshot of each screen. Both must already
 * be members of the same workspace: a user just created through v1 joins `default` on its
 * first v1 call, not before (any v1 request with its token does it).
 */
const owner = { user: process.env.E2E_OWNER ?? "admin", pass: process.env.E2E_OWNER_PASS ?? "" };
const member = { user: process.env.E2E_MEMBER ?? "mario", pass: process.env.E2E_MEMBER_PASS ?? "" };
const logo = process.env.E2E_LOGO ?? "";
const shots = process.env.SHOTS_DIR;
const name = `Acme Cloud ${Date.now().toString(36).slice(-4)}`;

test.describe.configure({ mode: "serial" });

async function signIn(browser: Browser, who: { user: string; pass: string }): Promise<Page> {
  const page = await (await browser.newContext({ locale: "es-ES" })).newPage();
  await page.goto("/auth/login");
  await page.getByLabel("Usuario").fill(who.user);
  await page.getByLabel("Contraseña").fill(who.pass);
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page).not.toHaveURL(/\/auth\/login/);
  return page;
}

const shot = (page: Page, file: string) =>
  shots ? page.screenshot({ path: `${shots}/${file}.png`, fullPage: true }) : Promise.resolve();

test("the owner uploads a logo, picks a preset and renames the platform", async ({ browser }) => {
  const page = await signIn(browser, owner);
  await page.goto("/settings/appearance"); // opens the appearance drawer
  const drawer = page.getByRole("dialog", { name: "Apariencia" });
  await expect(drawer.getByText("lo ven todos los miembros.", { exact: false })).toBeVisible();
  // Enabled once the workspace's branding (with can_edit) has arrived.
  await expect(page.getByRole("radio", { name: /Corporativo/ })).toBeEnabled();

  await page.locator('input[type="file"]').setInputFiles(logo);
  await expect(page.getByAltText("Vista previa del logo")).toBeVisible();
  // Through Volt first, so a rerun on the same data still changes the preset.
  for (const [label, flavor] of [["Volt", "volt"], ["Corporativo", "corporate"]]) {
    await page.locator("label").filter({ hasText: label }).click();
    await expect(page.locator("html")).toHaveAttribute("data-flavor", flavor);
  }
  // Painted at once, stored only on "Guardar".
  await page.getByLabel("Nombre de la plataforma").fill(name);
  await page.getByRole("button", { name: "Guardar" }).click();
  await expect(page.getByText("Cambios guardados.")).toBeVisible();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-flavor", "corporate");
  await shot(page, "01-owner-appearance");
});

test("another member sees it, read-only", async ({ browser }) => {
  const page = await signIn(browser, member);
  await page.goto("/settings/appearance");
  await expect(page.getByText("Solo puede cambiarlo", { exact: false })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-flavor", "corporate");
  await expect(page.getByText(name).first()).toBeVisible();
  await expect(page.getByAltText("Vista previa del logo")).toBeVisible();
  await expect(page.getByRole("radio", { name: /Volt/ })).toBeDisabled();
  await expect(page.locator('input[type="file"]')).toBeDisabled();
  await shot(page, "02-member-read-only");
  await page.goto("/");
  await expect(page).toHaveTitle(name);
  await shot(page, "03-member-dashboard");
});
