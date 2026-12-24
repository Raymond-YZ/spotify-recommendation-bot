import { expect, test } from "@playwright/test";
import {
  addArtist,
  box,
  button,
  expectReady,
  expectRoadsMeetTracks,
  expectSoundLayout,
} from "./helpers";
import { answerFor, mockApi } from "./mock-api";

const RELEASE = "https://github.com/Raymond-YZ/spotify-recommendation-bot/releases/latest/download";
const LONG_NAMES = [
  "Godspeed You! Black Emperor",
  "…And You Will Know Us by the Trail of Dead",
  "Llanfairpwllgwyngyllgogerychwyrndrobwllllantysiliogogogoch",
  "Björk Guðmundsdóttir & tríó Guðmundar Ingólfssonar",
  "M83",
];

test("offers both downloads, reached from the header", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");

  await page.getByRole("link", { name: "Download the app" }).click();

  await expect(page.getByRole("heading", { name: /Download the app/ })).toBeFocused();
  await expect(page.getByRole("heading", { name: /Download the app/ })).toBeInViewport();
  await expect(page.getByRole("link", { name: "Download for Windows" })).toHaveAttribute(
    "href",
    `${RELEASE}/Common-Ground-Windows.zip`,
  );
  await expect(page.getByRole("link", { name: /Download for macOS/ })).toHaveAttribute(
    "href",
    `${RELEASE}/Common-Ground-macOS.zip`,
  );
});

test("works with the keyboard alone", async ({ page }) => {
  const requests = await mockApi(page);
  await page.goto("/");
  await expectReady(page);

  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Download the app" })).toBeFocused();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(button(page, "Remove Tame Impala")).toBeFocused();
  await expect(button(page, "Remove Tame Impala")).toHaveCSS("outline-style", "solid");

  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(box(page)).toBeFocused();
  await page.keyboard.type("Justice");
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(button(page, "Build playlist")).toBeFocused();
  await page.keyboard.press("Enter");

  await expect.poll(() => requests.at(-1)?.artists).toEqual(["Tame Impala", "Gorillaz", "Justice"]);
  await expectReady(page);
  await page.keyboard.press("Tab");
  await expect(button(page, "Shuffle again")).toBeFocused();
});

test("holds still when the visitor prefers reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockApi(page, () => ({ wait: new Promise(() => undefined) }));
  await page.goto("/");

  await expect(page.locator(".roads").first()).toBeVisible();
  expect(await page.evaluate(() => document.getAnimations().length)).toBe(0);
});

for (const width of [320, 768, 1024, 1920]) {
  test(`fits one to five long names at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    // Spotify's names stand in for typing them, so one build sets each sentence.
    await mockApi(page, (request, count) => ({
      body: answerFor({ ...request, artists: LONG_NAMES.slice(0, count + 1) }),
    }));
    await page.goto("/");
    await expectReady(page);

    for (const count of [1, 2, 3, 4, 5]) {
      if (count > 1) {
        await addArtist(page, `Artist ${count}`);
        await button(page, "Build playlist").click();
      }
      await expect(button(page, /^Remove/)).toHaveCount(count);
      await expectReady(page);
      await expectSoundLayout(page);
      await expectRoadsMeetTracks(page);
    }
  });
}

test("redraws the roads when the window changes size", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expectReady(page);

  for (const width of [1300, 600, 900]) {
    await page.setViewportSize({ width, height: 800 });
    await expectRoadsMeetTracks(page);
    await expect(page.locator(".roads").first()).toHaveAttribute("width", String(width));
  }
});

test("doesn't move the page around while it loads", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expectReady(page);

  const shift = await page.evaluate(
    () =>
      new Promise<number>((resolve) => {
        new PerformanceObserver((list) => {
          const entries = list.getEntries() as (PerformanceEntry & { value: number })[];
          resolve(entries.reduce((sum, entry) => sum + entry.value, 0));
        }).observe({ type: "layout-shift", buffered: true });
        setTimeout(() => resolve(0), 1_000);
      }),
  );
  expect(shift).toBeLessThan(0.1);
});
