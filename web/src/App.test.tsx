import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Playlist } from "./playlist/types";
import { makePlaylist, makeTrack } from "./test-data";

interface Call {
  body: { artists: string[]; justShown: string[] };
  signal: AbortSignal;
  answer: (playlist: Playlist) => Promise<void>;
}

let calls: Call[];

beforeEach(() => {
  calls = [];
  vi.stubGlobal("fetch", (_url: string, options: { body: string; signal: AbortSignal }) => {
    return new Promise((resolve, reject) => {
      options.signal.addEventListener("abort", () => reject(options.signal.reason));
      calls.push({
        body: JSON.parse(options.body),
        signal: options.signal,
        answer: async (playlist) =>
          act(async () => resolve(new Response(JSON.stringify(playlist)))),
      });
    });
  });
});

const button = (name: string) => screen.getByRole("button", { name });
const lastCall = () => calls.at(-1)!;

it("builds from three real artists straight away", async () => {
  render(<App />);
  expect(lastCall().body).toEqual({
    artists: ["Daft Punk", "Tame Impala", "Gorillaz"],
    justShown: [],
  });

  await lastCall().answer(makePlaylist());

  expect(await screen.findByText("Electric Feel")).toBeInTheDocument();
  expect(screen.getByTestId("announcement")).toHaveTextContent("Playlist ready. 2 tracks");
});

it("asks a shuffle to avoid the tracks already shown", async () => {
  render(<App />);
  await lastCall().answer(makePlaylist());

  await userEvent.click(button("Shuffle again"));

  expect(lastCall().body.justShown).toEqual(["track-1", "track-2"]);
});

it("cancels the running build when a new one starts, and ignores its answer", async () => {
  render(<App />);
  const first = lastCall();

  await userEvent.type(screen.getByRole("textbox"), "mgmt");
  await userEvent.click(button("Build playlist"));
  expect(first.signal.aborted).toBe(true);
  expect(lastCall().body.artists).toEqual(["Daft Punk", "Tame Impala", "Gorillaz", "mgmt"]);

  await first.answer(makePlaylist({ tracks: [makeTrack({ title: "Too late" })] }));
  await lastCall().answer(
    makePlaylist({ artists: ["Daft Punk", "Tame Impala", "Gorillaz", "MGMT"] }),
  );
  expect(await screen.findByText("Electric Feel")).toBeInTheDocument();
  expect(screen.queryByText("Too late")).not.toBeInTheDocument();
  expect(button("Remove MGMT")).toBeInTheDocument();
});

it("cancels the build when the last artist goes", async () => {
  render(<App />);
  for (const name of ["Daft Punk", "Tame Impala", "Gorillaz"]) {
    await userEvent.click(button(`Remove ${name}`));
  }

  expect(lastCall().signal.aborted).toBe(true);
  expect(screen.getByRole("heading", { name: "No artists yet" })).toBeInTheDocument();
});

it("leaves one running build in strict mode, and none after the page closes", async () => {
  const { unmount } = render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
  await waitFor(() => expect(calls.filter((call) => !call.signal.aborted)).toHaveLength(1));

  unmount();

  expect(calls.every((call) => call.signal.aborted)).toBe(true);
});
