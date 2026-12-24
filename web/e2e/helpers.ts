import { type Page, expect } from "@playwright/test";

export const box = (page: Page) => page.getByRole("textbox", { name: "Add an artist" });
export const button = (page: Page, name: string | RegExp) => page.getByRole("button", { name });
export const tracks = (page: Page) => page.getByRole("link", { name: /^Open in Spotify/ });

export async function addArtist(page: Page, name: string) {
  await box(page).fill(name);
  await box(page).press("Enter");
}

export async function expectReady(page: Page) {
  await expect(page.getByRole("heading", { name: "Your playlist" })).toBeVisible();
  await expect(tracks(page)).toHaveCount(12);
}

/** Nothing sticks out sideways, and every control is big enough for a finger. */
export async function expectSoundLayout(page: Page) {
  const problems = await page.evaluate(() => {
    const isInline = (element: Element) => getComputedStyle(element).display === "inline";
    const small = [...document.querySelectorAll("button, input, textarea, a")]
      .filter((element) => !isInline(element))
      .filter((element) => {
        const { width, height } = element.getBoundingClientRect();
        return width < 44 || height < 44;
      })
      .map((element) => `Small: ${element.textContent}`);
    const wide = [...document.querySelectorAll("main *, header *, footer *")]
      .filter((element) => !element.closest("svg, .visually-hidden"))
      .filter((element) => {
        const { left, right } = element.getBoundingClientRect();
        return left < -1 || right > window.innerWidth + 1;
      })
      .map((element) => `Wide: ${element.className || element.tagName}`);
    const overflow = document.documentElement.scrollWidth - window.innerWidth;
    return [...small, ...wide, ...(overflow > 0 ? [`Scrolls sideways by ${overflow}`] : [])];
  });
  expect(problems).toEqual([]);
}

/** Every track's road stop is level with its cover, and no road starts above the houses. */
export async function expectRoadsMeetTracks(page: Page) {
  await expect
    .poll(() =>
      page.evaluate(() => {
        const middle = (element: Element) => {
          const { top, height } = element.getBoundingClientRect();
          return top + height / 2;
        };
        const covers = [...document.querySelectorAll("[data-stop]")].map(middle);
        const stops = [...document.querySelectorAll(".roads circle[r='9.5']")].map(middle);
        const isLevel = stops.every((stop) => covers.some((cover) => Math.abs(cover - stop) < 1.5));
        const roads = [...document.querySelectorAll(".roads .road")].map((road) =>
          road.getBoundingClientRect(),
        );
        const hill = document.querySelector(".hill")?.getBoundingClientRect().top ?? 0;
        return isLevel && roads.every((road) => road.top > hill);
      }),
    )
    .toBe(true);
}
