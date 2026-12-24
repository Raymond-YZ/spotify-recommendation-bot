import { type Page, expect, test } from "@playwright/test";
import { addArtist, box, button, expectReady, expectRoadsMeetTracks, tracks } from "./helpers";
import { answerFor, failure, mockApi } from "./mock-api";

const NEVER = new Promise(() => undefined);
const announcement = (page: Page) => page.getByTestId("announcement");
const isPhone = () => test.info().project.name === "phone";

test("builds from three artists as soon as it opens, and obeys the security policy", async ({
  page,
}) => {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  const requests = await mockApi(page);

  const response = await page.goto("/");

  await expectReady(page);
  expect(response?.headers()["content-security-policy"]).toContain("default-src 'none'");
  expect(requests[0]).toEqual({ artists: ["Daft Punk", "Tame Impala", "Gorillaz"], justShown: [] });
  await expect(announcement(page)).toHaveText(
    "Playlist ready. 12 tracks from Daft Punk, Tame Impala and Gorillaz.",
  );
  const cover = page.locator("img.cover").first();
  await expect
    .poll(() => cover.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBe(300);
  await expectRoadsMeetTracks(page);
  expect(problems).toEqual([]);
});

test("says what it is waiting for when a build is slow", async ({ page }) => {
  await mockApi(page, () => ({ wait: NEVER }));
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Building your playlist" })).toBeVisible();
  await expect(announcement(page)).toHaveText("Building your playlist.");
  await expect(page.getByText(/ListenBrainz allows one lookup a second/)).toBeVisible({
    timeout: 8_000,
  });
});

test("adds and removes artists, marks the old playlist and uses Spotify's names", async ({
  page,
}) => {
  const requests = await mockApi(page, ({ artists }) => ({
    body: answerFor({
      artists: artists.map((name) => (name === "mgmt" ? "MGMT" : name)),
      justShown: [],
    }),
  }));
  await page.goto("/");
  await expectReady(page);

  await addArtist(page, "mgmt");
  await button(page, "Remove Tame Impala").click();

  await expect(button(page, "Remove Gorillaz")).toBeFocused();
  await expect(
    page.getByText(/still the one for Daft Punk, Tame Impala and Gorillaz/),
  ).toBeVisible();
  await expect(page.locator("img.cover").first()).toHaveCSS("opacity", "1");

  await button(page, "Build playlist").click();

  await expect(button(page, "Remove MGMT")).toBeVisible();
  await expect(page.getByText(/still the one for/)).toHaveCount(0);
  expect(requests[1]?.artists).toEqual(["Daft Punk", "Gorillaz", "mgmt"]);
  await expectRoadsMeetTracks(page);
});

test("refuses a repeat and a sixth artist", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");

  await addArtist(page, "daft punk");
  await expect(page.getByText("daft punk is already in your list.")).toBeVisible();
  await expect(box(page)).toHaveAttribute("aria-invalid", "true");

  for (const name of ["Justice", "M83", "Moby"]) await addArtist(page, name);
  await expect(page.getByText(/Five artists is the most/)).toBeVisible();
  await expect(box(page)).toHaveValue("Moby");
});

test("shuffles without the tracks already shown, newest first", async ({ page }) => {
  const requests = await mockApi(page);
  await page.goto("/");
  await expectReady(page);

  await button(page, "Shuffle again").click();
  await expect(tracks(page).first()).toHaveAttribute("href", /round1/);
  await button(page, "Shuffle again").click();
  await expect(tracks(page).first()).toHaveAttribute("href", /round2/);

  expect(requests[1]?.justShown).toHaveLength(12);
  expect(requests[2]?.justShown).toHaveLength(24);
  expect(requests[2]?.justShown[0]).toBe("round1-track0");
  expect(requests[2]?.justShown[12]).toBe("round0-track0");
  await expect(button(page, "Shuffle again")).toBeFocused();
});

test("starts over from an empty sentence", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expectReady(page);

  for (const name of ["Gorillaz", "Tame Impala", "Daft Punk"]) {
    await button(page, `Remove ${name}`).click();
  }
  await expect(page.getByRole("heading", { name: "No artists yet" })).toBeVisible();
  await expect(box(page)).toBeFocused();

  await button(page, /^Use Daft Punk/).click();
  await expectReady(page);
});

test("puts an unknown name back in the box to be fixed", async ({ page }) => {
  await mockApi(page, ({ artists }) =>
    artists.includes("Gorilaz")
      ? failure(404, "artist_not_found", "Spotify has no artist called Gorilaz.", "Gorilaz")
      : {},
  );
  await page.goto("/");
  await expectReady(page);
  await button(page, "Remove Gorillaz").click();
  await box(page).fill("Gorilaz");
  await button(page, "Build playlist").click();

  await expect(page.getByText("Spotify has no artist called Gorilaz.")).toBeVisible();
  await expect(box(page)).toBeFocused();
  await expect(box(page)).toHaveValue("Gorilaz");
  await expect(button(page, "Remove Gorilaz")).toHaveCount(0);

  await box(page).fill("Gorillaz");
  await button(page, "Build playlist").click();
  await expect(button(page, "Remove Gorillaz")).toBeVisible();
  await expectReady(page);
});

test("keeps the playlist when a shuffle finds the services busy", async ({ page }) => {
  await mockApi(page, (_, count) =>
    count === 1 ? failure(429, "too_many_requests", "Too many requests. Wait a minute.") : {},
  );
  await page.goto("/");
  await expectReady(page);

  await button(page, "Shuffle again").click();

  await expect(page.locator(".note").getByText("Too many requests. Wait a minute.")).toBeVisible();
  await expect(announcement(page)).toHaveText("Too many requests. Wait a minute.");
  await expectReady(page);
  await expectRoadsMeetTracks(page);

  await button(page, "Try again").click();
  await expect(tracks(page).first()).toHaveAttribute("href", /round2/);
});

test("shows a labelled sample when unavailable, then tries again", async ({ page }) => {
  await mockApi(page, (_, count) =>
    count === 0 ? failure(503, "unavailable", "Spotify isn't answering.") : {},
  );
  await page.goto("/");

  await expect(page.locator(".note").getByText("Spotify isn't answering.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sample playlist" })).toBeVisible();
  await expect(page.getByText(/These artists and tracks are invented/)).toBeVisible();
  await expect(page.getByText("Bicycle in the hallway")).toBeVisible();
  await expect(button(page, /^Copy/)).toHaveCount(0);
  await expect(tracks(page)).toHaveCount(0);
  await expectRoadsMeetTracks(page);

  await button(page, "Try again").click();
  await expect(page.getByRole("heading", { name: "Your playlist" })).toBeFocused();
  await expectReady(page);
  await expect(page.getByText("Bicycle in the hallway")).toHaveCount(0);
});

test("copies links on a computer and a typed list on a phone", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await mockApi(page);
  await page.goto("/");
  await expectReady(page);

  await button(page, isPhone() ? "Copy as text" : "Copy for Spotify").click();

  await expect(page.getByRole("heading", { name: /copied/ })).toBeVisible();
  const lines = (await page.evaluate(() => navigator.clipboard.readText())).split("\n");
  expect(lines).toHaveLength(12);
  if (isPhone()) {
    expect(lines[0]).toBe("Daft Punk - One More Time");
    await expect(page.getByRole("link", { name: "Tune My Music" })).toHaveAttribute(
      "href",
      "https://www.tunemymusic.com/",
    );
  } else {
    expect(lines[0]).toBe("https://open.spotify.com/track/round0-track0");
    await expect(page.getByText("Press Ctrl+V, or Cmd+V on a Mac.")).toBeVisible();
  }
  await expectRoadsMeetTracks(page);
});

test("selects the text when the browser refuses to copy", async ({ page }) => {
  await page.addInitScript(() => {
    navigator.clipboard.writeText = () => Promise.reject(new Error("Refused"));
  });
  await mockApi(page);
  await page.goto("/");
  await expectReady(page);

  await button(page, /^Copy/).click();

  const text = page.getByRole("textbox", { name: /didn’t allow copying/ });
  await expect(text).toBeFocused();
  await expect(text).toHaveJSProperty("readOnly", true);
  const selected = await page.evaluate(() => String(getSelection()));
  expect(selected.trim().split("\n")).toHaveLength(12);
});

test("shows what is wrong with a request beside the box, also after a shuffle", async ({
  page,
}) => {
  await mockApi(page, (_, count) =>
    count === 1 ? failure(422, "invalid_request", "That name can't be used.") : {},
  );
  await page.goto("/");
  await expectReady(page);

  await button(page, "Shuffle again").click();

  await expect(box(page)).toBeFocused();
  await expect(page.locator("#artist-notice")).toHaveText("That name can't be used.");
  await expect(page.locator("#artist-notice")).toBeInViewport();
  await expectReady(page);
});
