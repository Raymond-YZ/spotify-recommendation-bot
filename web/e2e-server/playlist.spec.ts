import { type Page, expect, test } from "@playwright/test";
import { addArtist, box, button, expectReady, expectRoadsMeetTracks, tracks } from "../e2e/helpers";

const isPhone = () => test.info().project.name === "phone";
const linksOn = (page: Page) =>
  tracks(page).evaluateAll((links) => links.map((link) => link.getAttribute("href")));
const rows = (page: Page) => page.locator("li.track");

/** Waits for the answer too, as the last playlist's rows look the same as the next one's. */
async function buildWith(page: Page, name: string | RegExp) {
  const answer = page.waitForResponse("**/api/playlist");
  await button(page, name).click();
  expect((await answer).status()).toBe(200);
  await expectReady(page);
}

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await expectReady(page);
});

test("builds half from the first artists and half from similar ones", async ({ page }) => {
  await expect(rows(page).filter({ hasText: "You picked this artist" })).toHaveCount(6);
  await expect(rows(page).filter({ hasText: /Near / })).toHaveCount(6);
  await expect(
    rows(page).filter({ hasText: "Near Daft Punk, Tame Impala and Gorillaz" }).first(),
  ).toBeVisible();
  await expectRoadsMeetTracks(page);
});

test("gives other tracks on every early shuffle", async ({ page }) => {
  const seen = await linksOn(page);
  for (const _ of [1, 2]) {
    await buildWith(page, "Shuffle again");
    const links = await linksOn(page);
    expect(links.filter((link) => seen.includes(link))).toEqual([]);
    seen.push(...links);
  }
});

test("builds from the artists after some were added and removed", async ({ page }) => {
  await button(page, "Remove Tame Impala").click();
  await addArtist(page, "Tyler, The Creator");
  await box(page).fill("椎名林檎");
  await buildWith(page, "Build playlist");

  await expect(button(page, /^Remove/)).toHaveCount(4);
  await expect(page.getByText(/still the one for/)).toHaveCount(0);
  await expect(
    rows(page).filter({ hasText: "Tame Impala" }).filter({ hasText: "You picked" }),
  ).toHaveCount(0);
  for (const name of ["Tyler, The Creator", "椎名林檎"]) {
    await expect(rows(page).getByText(name, { exact: true }).first()).toBeVisible();
  }
  await expectRoadsMeetTracks(page);
});

test("counts two spellings of one name once", async ({ page }) => {
  await addArtist(page, "Beyoncé");
  await addArtist(page, "beyonce");
  await expect(button(page, /^Remove/)).toHaveCount(5);

  await buildWith(page, "Build playlist");

  await expect(button(page, /^Remove/)).toHaveCount(4);
  await expect(button(page, "Remove Beyoncé")).toBeVisible();
  await expect(page.getByText(/still the one for/)).toHaveCount(0);
});

test("puts a name that Spotify doesn't know back in the box", async ({ page }) => {
  const before = await linksOn(page);
  await box(page).fill("  Nobody ");
  await button(page, "Build playlist").click();

  await expect(page.getByText('Couldn\'t find "Nobody" on Spotify.')).toBeVisible();
  await expect(box(page)).toHaveValue("Nobody");
  await expect(box(page)).toBeFocused();
  await expect(button(page, /^Remove/)).toHaveCount(3);
  expect(await linksOn(page)).toEqual(before);
});

for (const [artist, message] of [
  ["Too Busy", "The music services are busy right now. Wait a minute and try again."],
  ["Out Of Order", "Playlists aren't available right now. Wait a few minutes and try again."],
] as const) {
  test(`keeps the playlist when the answer to "${artist}" is a failure`, async ({ page }) => {
    const before = await linksOn(page);
    await box(page).fill(artist);
    await button(page, "Build playlist").click();

    await expect(page.locator(".note").getByText(message)).toBeVisible();
    expect(await linksOn(page)).toEqual(before);

    await button(page, `Remove ${artist}`).click();
    await buildWith(page, "Try again");
    await expect(page.getByText(message)).toHaveCount(0);
  });
}

test("copies the tracks on show", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await button(page, /^Copy/).click();

  await expect(page.getByRole("heading", { name: /copied/ })).toBeVisible();
  const copied = (await page.evaluate(() => navigator.clipboard.readText())).split("\n");
  if (isPhone()) {
    const titles = await rows(page).locator("strong").allTextContents();
    expect(copied.map((line) => line.split(" - ")[1])).toEqual(titles);
  } else {
    expect(copied).toEqual(await linksOn(page));
  }
});

// The scroll to the playlist may still be running, and must not carry the message away.
test("shows the message for an unknown name, also when it arrives at once", async ({ page }) => {
  await box(page).fill("Nobody");
  await button(page, "Build playlist").click();
  await expect(box(page)).toBeFocused();
  await page.waitForTimeout(1_000);

  await expect(page.locator("#artist-notice")).toBeInViewport({ timeout: 1_000 });
});
