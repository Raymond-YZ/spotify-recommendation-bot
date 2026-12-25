import type { Page, Route } from "@playwright/test";

const TITLES = [
  "One More Time",
  "Electric Feel",
  "Let It Happen",
  "D.A.N.C.E.",
  "Feel Good Inc.",
  "Midnight City",
  "Digital Love",
  "Ready to Start",
  "The Less I Know the Better",
  "Paris",
  "On Melancholy Hill",
  "Sleepyhead",
];
const NEIGHBOURS = ["MGMT", "Justice", "M83", "Arcade Fire", "Friendly Fires", "Passion Pit"];
const COVER_COLORS = ["e0a458", "2f5d62", "c8553d", "4a4e8f", "7a9e7e", "d1495b"];

interface Request {
  artists: string[];
  justShown: string[];
}

/** An answer in the shape of the real one: half by the typed artists and half by similar ones. */
export function answerFor({ artists }: Request, round = 0) {
  const tracks = TITLES.map((title, index) => {
    const isTyped = index % 2 === 0;
    const turn = Math.floor(index / 2);
    const near = artists.filter((_, artist) => artists.length < 3 || (artist + turn) % 4 !== 0);
    return {
      id: `round${round}-track${index}`,
      title,
      artist: isTyped ? artists[turn % artists.length] : NEIGHBOURS[turn],
      url: `https://open.spotify.com/track/round${round}-track${index}`,
      durationMs: 180_000 + index * 7_000,
      coverUrl: `https://i.scdn.co/image/${COVER_COLORS[turn]}`,
      near: isTyped ? [] : turn === 5 ? near.slice(0, 1) : near,
    };
  });
  return { artists, tracks };
}

type Answer = { status?: number; body?: unknown; wait?: Promise<unknown> };

/**
 * Answer the page's requests. `respond` gets the request and its number, starting at 0.
 * Returns the requests, in the order they arrived.
 */
export async function mockApi(
  page: Page,
  respond: (request: Request, count: number) => Answer = () => ({}),
): Promise<Request[]> {
  const requests: Request[] = [];
  await page.route("https://i.scdn.co/**", (route) =>
    route.fulfill({
      contentType: "image/svg+xml",
      body: drawnCover(route.request().url().slice(-6)),
    }),
  );
  await page.route("**/api/playlist", async (route: Route) => {
    const request = route.request().postDataJSON() as Request;
    const count = requests.push(request) - 1;
    const { status = 200, body = answerFor(request, count), wait } = respond(request, count);
    await wait;
    // The page may have cancelled this request while it waited.
    await route.fulfill({ status, json: body }).catch(() => undefined);
  });
  return requests;
}

const drawnCover = (color: string) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300"><path d="M0 0h300v300H0z" fill="#${color}"/><circle cx="150" cy="150" r="80" fill="#f7f0e3"/></svg>`;

export const failure = (
  status: number,
  code: string,
  message: string,
  artist?: string,
): Answer => ({
  status,
  body: { error: { code, message, artist } },
});
