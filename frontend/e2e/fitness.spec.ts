import { test, expect } from "@playwright/test";

test("onboarding, set persistence, partial finish, theme and Hebrew on desktop and phone", async ({
  page,
  request,
}) => {
  await page.goto("/");
  const profile = await (await request.get("/api/v1/profile")).json();
  if (!profile.onboarding_completed) {
    await page.getByLabel("Display name").fill("Demo Athlete");
    await page.getByRole("button", { name: "Let’s begin" }).click();
  }
  await expect(
    page.getByRole("heading", { name: "Build a little stronger." }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Start workout", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Free workout", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Add exercise", exact: true }).click();
  await page
    .locator(".picker-row")
    .filter({ hasText: /^Pull-up/ })
    .first()
    .click();
  const set = page.locator(".set-editor").first();
  await set.getByRole("spinbutton", { name: /^Reps/ }).fill("5");
  await set.getByRole("button", { name: "Complete set", exact: true }).click();
  await expect(set.locator(".save-status")).toHaveText("Saved");
  await set.getByRole("spinbutton", { name: /^Reps/ }).fill("6");
  await set.getByRole("button", { name: "Save set", exact: true }).click();
  await expect(set.locator(".save-status")).toHaveText("Saved");
  await expect(set).toHaveClass(/is-complete/);
  const workoutUrl = page.url();
  await page.reload();
  await expect(
    page
      .locator(".set-editor")
      .first()
      .getByRole("spinbutton", { name: /^Reps/ }),
  ).toHaveValue("6");
  await expect(page.locator(".set-editor").first()).toHaveClass(/is-complete/);
  page.once("dialog", (dialog) => dialog.accept());
  await page
    .getByRole("button", { name: "Finish partial", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Workout summary" }),
  ).toBeVisible();
  await page.goto("/history");
  await expect(page.locator(".history-row").first()).toContainText("PARTIAL");
  await page.goto("/settings");
  await page
    .getByRole("combobox", { name: "Language", exact: true })
    .selectOption("he");
  await page
    .getByRole("combobox", { name: "Theme", exact: true })
    .selectOption("light");
  await page
    .getByRole("button", { name: "Save preferences", exact: true })
    .click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(
    page.getByRole("heading", { name: "הגדרות", exact: true }),
  ).toBeVisible();
  const backup = await request.get("/api/v1/exports/json");
  expect(backup.ok()).toBeTruthy();
  expect((await backup.json()).schema_version).toBe(1);
  for (const route of [
    "/",
    "/programs",
    "/exercises",
    "/progress",
    "/measurements",
    "/goals",
    "/history",
    "/settings",
  ]) {
    await page.goto(route);
    await expect(page.locator("main h1")).toBeVisible();
    const fits = await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    );
    expect(fits, `horizontal overflow on ${route}`).toBeTruthy();
  }
  await page
    .getByRole("combobox", { name: "שפה", exact: true })
    .selectOption("en");
  await page
    .getByRole("combobox", { name: "ערכת נושא", exact: true })
    .selectOption("dark");
  await page.getByRole("button", { name: "שמירת העדפות", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await request.delete("/api/v1/workouts/" + workoutUrl.split("/").at(-1));
});

test.afterEach(async ({ page }, info) => {
  if (info.status !== info.expectedStatus) {
    console.log((await page.locator("body").innerText()).slice(0, 4000));
  }
});
