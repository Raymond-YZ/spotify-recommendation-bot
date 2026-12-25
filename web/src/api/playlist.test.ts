import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { makePlaylist, makeTrack } from "../test-data";
import { PlaylistError, requestPlaylist } from "./playlist";

const REQUEST = { artists: ["Daft Punk"], justShown: ["track-0"] };
const never = () => new AbortController().signal;

const answer = (body: unknown, status = 200) =>
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () => new Response(typeof body === "string" ? body : JSON.stringify(body), { status }),
    ),
  );

/** A server that never answers, but notices when the page stops waiting. */
const answerNever = () =>
  vi.stubGlobal(
    "fetch",
    (_url: string, { signal }: { signal: AbortSignal }) =>
      new Promise((_, reject) => signal.addEventListener("abort", () => reject(signal.reason))),
  );

const failureOf = async (signal = never()) => {
  const error: unknown = await requestPlaylist(REQUEST, signal).catch((reason: unknown) => reason);
  if (!(error instanceof PlaylistError)) throw new Error(`Expected a PlaylistError, got ${error}`);
  return error;
};

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

it("posts the request and returns the playlist", async () => {
  answer(makePlaylist());

  await expect(requestPlaylist(REQUEST, never())).resolves.toEqual(makePlaylist());

  const [url, options] = vi.mocked(fetch).mock.calls[0] ?? [];
  expect(url).toBe("/api/playlist");
  expect(options?.method).toBe("POST");
  // The server reads nothing else, so that other sites can't make a browser send requests.
  expect(new Headers(options?.headers).get("Content-Type")).toBe("application/json");
  expect(JSON.parse(String(options?.body))).toEqual(REQUEST);
});

it("accepts a track without a cover", async () => {
  const playlist = makePlaylist({ tracks: [makeTrack({ coverUrl: null })] });
  answer(playlist);

  await expect(requestPlaylist(REQUEST, never())).resolves.toEqual(playlist);
});

it.each([
  ["a web page", "<!doctype html>"],
  ["nothing useful", null],
  ["no artists", { artists: [], tracks: [makeTrack()] }],
  ["no tracks", { artists: ["Daft Punk"], tracks: [] }],
  ["a track without a title", { artists: ["Daft Punk"], tracks: [{ ...makeTrack(), title: 5 }] }],
  [
    "a link to another site",
    { artists: ["Daft Punk"], tracks: [{ ...makeTrack(), url: "javascript:alert(1)" }] },
  ],
])("rejects an answer with %s", async (_, body) => {
  answer(body);

  const error = await failureOf();

  expect(error.code).toBe("unavailable");
  expect(error.message).toMatch(/can't read/);
});

it("passes on the server's error, with the artist it couldn't find", async () => {
  const error = { code: "artist_not_found", message: "No such artist.", artist: "Daft Pnk" };
  answer({ error }, 404);

  expect(await failureOf()).toMatchObject(error);
});

it("treats an unknown error code as unavailable but keeps its message", async () => {
  answer({ error: { code: "new_code", message: "Something else." } }, 500);

  expect(await failureOf()).toMatchObject({ code: "unavailable", message: "Something else." });
});

it("survives an error page from a gateway", async () => {
  answer("<h1>502</h1>", 502);

  expect((await failureOf()).code).toBe("unavailable");
});

it("explains a lost connection", async () => {
  vi.stubGlobal("fetch", async () => Promise.reject(new TypeError("Failed to fetch")));

  expect((await failureOf()).message).toMatch(/internet connection/);
});

it("gives up after 45 seconds", async () => {
  answerNever();
  const failure = failureOf();

  await vi.advanceTimersByTimeAsync(45_000);

  expect((await failure).message).toMatch(/took too long/);
});

it("reports a cancelled request as cancelled, not as a failure", async () => {
  answerNever();
  const cancel = new AbortController();
  const result = requestPlaylist(REQUEST, cancel.signal);
  cancel.abort();

  await expect(result).rejects.toBe(cancel.signal.reason);
});

it("works in browsers without AbortSignal.any", async () => {
  vi.spyOn(AbortSignal, "any").mockImplementation(() => {
    throw new TypeError("AbortSignal.any is not a function");
  });
  answer(makePlaylist());

  await expect(requestPlaylist(REQUEST, never())).resolves.toEqual(makePlaylist());
});
