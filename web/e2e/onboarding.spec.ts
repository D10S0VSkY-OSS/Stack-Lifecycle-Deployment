import { expect, test, type Page } from "@playwright/test";

/**
 * A newcomer (pending account, no workspace) signs in and goes through onboarding:
 * workspace → first project → cloud cards (connects AWS bound to it) → dashboard; then the
 * switcher, members (invitation link) and the roles editor. E2E_USER/E2E_PASS name the
 * newcomer; SHOTS_DIR, when set, keeps a screenshot of each screen in both themes.
 */
const user = process.env.E2E_USER ?? "lucia";
const password = process.env.E2E_PASS ?? "";
const shots = process.env.SHOTS_DIR;
const invitee = process.env.E2E_INVITEE; // a user whose email is `${invitee}@example.com`
const slug = `acme-${Date.now().toString(36)}`;
let inviteLink = ""; // made by the first test, opened by the invitee in the second

test.describe.configure({ mode: "serial" });

async function shot(page: Page, name: string) {
  if (!shots) return;
  for (const theme of ["light", "dark"]) {
    await page.evaluate((t) => {
      localStorage.setItem("sld-theme", t);
      document.documentElement.classList.toggle("dark", t === "dark");
      document.documentElement.dataset.theme = t;
    }, theme);
    await page.waitForTimeout(150);
    await page.screenshot({ path: `${shots}/${name}-${theme}.png`, fullPage: true });
  }
}

test("a newcomer creates a workspace, connects AWS and a first project", async ({ page }) => {
  await page.goto("/auth/login");
  await expect(page.getByRole("link", { name: "Continuar con Google" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Continuar con Microsoft" })).toBeVisible();
  await shot(page, "01-login");

  await page.getByLabel("Usuario").fill(user);
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page).toHaveURL(/\/onboarding$/);
  await expect(page.getByRole("heading", { name: "Crea tu workspace" })).toBeVisible();
  await page.getByLabel("Nombre").fill("Acme Platform");
  await page.getByLabel("Identificador").fill(slug);
  await shot(page, "02-onboarding-workspace");
  await page.getByRole("button", { name: "Crear workspace" }).click();

  await expect(page).toHaveURL(/\/onboarding\/project$/);
  await page.getByLabel("Nombre del proyecto").fill("Pagos");
  await shot(page, "03-onboarding-project");
  await page.getByRole("button", { name: "Crear proyecto" }).click();

  await expect(page).toHaveURL(/\/onboarding\/cloud$/);
  for (const name of ["AWS", "Azure", "Google Cloud", "Personalizado"]) {
    await expect(page.getByRole("button", { name: `Conectar ${name}` })).toBeVisible();
  }
  await page.getByRole("button", { name: "Conectar AWS" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Nombre de la cuenta").fill("aws-pagos");
  await dialog.getByLabel("Access key ID").fill(process.env.E2E_AWS_KEY ?? "test");
  await dialog.getByLabel("Secret access key").fill(process.env.E2E_AWS_SECRET ?? "test");
  await dialog.getByLabel("Proyecto").selectOption({ label: "Pagos" });
  await shot(page, "04-onboarding-connect-aws");
  await dialog.getByRole("button", { name: "Conectar cuenta" }).click();
  await expect(page.getByText("1 cuenta conectada")).toBeVisible();
  // The check runs on the worker; E2E_EXPECT_CHECK names the verdict when one is running.
  const verdict = process.env.E2E_EXPECT_CHECK ?? "Conectada|Sin acceso|Comprobando…";
  await expect(page.getByText(new RegExp(`^(${verdict})$`))).toBeVisible({ timeout: 60_000 });
  await shot(page, "05-onboarding-cloud");
  await page.getByRole("link", { name: "Ir al panel" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.goto("/providers");
  await expect(page.getByRole("heading", { name: "aws-pagos" })).toBeVisible();
  await expect(page.getByText("Pagos · Cualquier entorno")).toBeVisible();
  await shot(page, "06-providers");

  await page.getByLabel("Cambiar de workspace").click();
  await expect(page.getByRole("button", { name: /Acme Platform/ })).toBeVisible();
  await shot(page, "07-switcher");

  await page.goto("/members");
  await page.getByLabel("Email").fill(`${invitee ?? "marta"}@example.com`);
  await page.getByLabel("Rol").selectOption({ label: "Developer" });
  await page.getByRole("button", { name: "Crear invitación" }).click();
  await expect(page.getByLabel("Enlace de invitación")).toHaveValue(/\/invitations\//);
  inviteLink = await page.getByLabel("Enlace de invitación").inputValue();
  await shot(page, "08-members");

  // A binding scoped to the project, then removed again.
  await page.getByRole("button", { name: "Añadir acceso" }).click();
  const binding = page.getByRole("dialog");
  await binding.getByLabel("Rol").selectOption({ label: "Developer" });
  await binding.getByLabel("Proyecto").selectOption({ label: "Pagos" });
  await binding.getByRole("button", { name: "Añadir" }).click();
  const remove = page.getByRole("button", {
    name: "Quitar Developer (Pagos · todos los entornos)",
  });
  await expect(remove).toBeVisible();
  await remove.click();
  await expect(remove).toHaveCount(0);

  await page.getByRole("tab", { name: "Roles" }).click();
  await page.getByRole("button", { name: "Nuevo rol" }).click();
  await page.getByLabel("Clave").fill("release-manager");
  await page.getByLabel("Nombre", { exact: true }).fill("Release manager");
  await shot(page, "09-roles-editor");
  await page.getByRole("button", { name: "Crear rol" }).click();
  await expect(page.getByRole("cell", { name: "Release manager", exact: true })).toBeVisible();
});

test.describe("the invitee", () => {
  test.skip(!invitee, "set E2E_INVITEE");
  test("sees the invitation and joins only on accept", async ({ browser }) => {
    const page = await (await browser.newContext()).newPage();
    await page.goto(inviteLink);
    await expect(page).toHaveURL(/\/auth\/login\?returnTo=/);
    await page.getByLabel("Usuario").fill(invitee as string);
    await page.getByLabel("Contraseña").fill(password);
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(page.getByText(/te invita a unirte a/)).toBeVisible();
    await shot(page, "10-invitation");
    await page.getByRole("button", { name: "Aceptar invitación" }).click();
    await expect(page).toHaveURL(/\/$/);
  });
});
