import { expect, test } from "@playwright/test";

test("public demo filters history and chart without edit controls", async ({
  page,
}) => {
  await page.route("**/api/v1/profile", (route) =>
    route.fulfill({ json: { demo: true, language: "en", theme: "dark" } }),
  );
  await page.route("**/api/v1/workouts", (route) =>
    route.fulfill({
      json: {
        today: "2026-03-01",
        items: ["2026-02-23", "2026-02-22"].map((date) => ({
          date,
          name: "Upper body",
          volume: 1440,
          exercises: [{ name: "Bench press", sets: 3, reps: 8, kg: 60 }],
        })),
      },
    }),
  );
  await page.goto("/settings");
  await expect(page.getByText("Read-only demo")).toBeVisible();
  await expect(page.getByText("2,880 kg")).toBeVisible();
  await page.getByLabel("Time period").selectOption("7");
  await expect(page.locator(".demo > details")).toHaveCount(1);
  await expect(page.locator(".demo-total")).toHaveText("1,440 kg");
  await expect(page.getByText("Bench press")).toBeVisible();
  await expect(
    page.locator(".demo input, .demo textarea, .demo button"),
  ).toHaveCount(0);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
