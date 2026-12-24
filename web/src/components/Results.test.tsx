import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { PlaylistError } from "../api/playlist";
import { type Action, initialState, reduce } from "../playlist/state";
import { makePlaylist } from "../test-data";
import { Results } from "./Results";

const start: Action = { type: "build started" };
const finish: Action = { type: "build finished", playlist: makePlaylist() };
const fail: Action = {
  type: "build failed",
  error: new PlaylistError("unavailable", "It is down."),
};
const remove: Action = { type: "removed", index: 0 };

const show = (...actions: Action[]) => {
  const handlers = { onBuild: vi.fn(), onRestart: vi.fn(), onOpenSample: vi.fn() };
  const state = actions.reduce(reduce, initialState);
  render(<Results state={state} sectionRef={createRef()} {...handlers} />);
  return handlers;
};
const button = (name: string) => screen.getByRole("button", { name });
const heading = () => screen.getByRole("heading", { level: 2 });

afterEach(() => void vi.useRealTimers());

it("explains a wait in steps, honestly", () => {
  vi.useFakeTimers();
  show(start);
  expect(screen.getByText(/Looking up who is near/)).toBeInTheDocument();
  expect(screen.getAllByRole("listitem")).toHaveLength(12);

  act(() => void vi.advanceTimersByTime(4_000));
  expect(screen.getByText(/one lookup a second/)).toBeInTheDocument();

  act(() => void vi.advanceTimersByTime(11_000));
  expect(screen.getByText(/longer than usual/)).toBeInTheDocument();
});

it("shuffles when ready, but not while loading", async () => {
  const ready = show(start, finish);
  await userEvent.click(button("Shuffle again"));
  expect(ready.onBuild).toHaveBeenCalledOnce();
  document.body.replaceChildren();

  const loading = show(start);
  await userEvent.click(button("Shuffle again"));
  expect(loading.onBuild).not.toHaveBeenCalled();
});

it("says whose playlist it still is when the artists have changed", () => {
  show(start, finish, remove);

  expect(
    screen.getByText(/still the one for Daft Punk, Tame Impala and Gorillaz/),
  ).toBeInTheDocument();
  expect(button("Update playlist")).toBeInTheDocument();
});

it("offers a retry and the sample after a failure, and moves the focus to the heading", async () => {
  const { onBuild, onOpenSample } = show(start, fail);
  expect(screen.getByText("It is down.")).toBeInTheDocument();

  await userEvent.click(button("Show a sample playlist"));
  expect(onOpenSample).toHaveBeenCalledOnce();
  expect(heading()).toHaveFocus();

  await userEvent.click(button("Try again"));
  expect(onBuild).toHaveBeenCalledOnce();
});

it("keeps the last playlist on the page when a shuffle fails", () => {
  show(start, finish, start, fail);

  expect(screen.getByText("It is down.")).toBeInTheDocument();
  expect(screen.getByText("Electric Feel")).toBeInTheDocument();
});

it("labels the sample and doesn't let it be copied", () => {
  show(start, fail, { type: "sample opened" });

  expect(heading()).toHaveTextContent("Sample playlist");
  expect(screen.getByText(/are invented/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Copy/ })).not.toBeInTheDocument();
  expect(button("Try your artists again")).toBeInTheDocument();
});

it("offers the first artists again when there are none", async () => {
  const { onRestart } = show(remove, remove, remove);

  await userEvent.click(button("Use Daft Punk, Tame Impala and Gorillaz"));

  expect(onRestart).toHaveBeenCalledOnce();
});

it("copies links on a computer and says what to do next", async () => {
  const user = userEvent.setup();
  show(start, finish);

  await user.click(button("Copy for Spotify"));

  expect(await navigator.clipboard.readText()).toBe(
    makePlaylist()
      .tracks.map((track) => track.url)
      .join("\n"),
  );
  expect(screen.getByRole("heading", { name: "2 track links copied" })).toBeInTheDocument();
  expect(screen.getByText(/Ctrl\+V, or Cmd\+V/)).toBeInTheDocument();

  await user.click(button("Close"));
  expect(screen.queryByText(/Ctrl\+V/)).not.toBeInTheDocument();
});

it("copies a typed list on a phone", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const user = userEvent.setup();
  show(start, finish);

  await user.click(button("Copy as text"));

  expect(await navigator.clipboard.readText()).toBe(
    "Daft Punk - One More Time\nMGMT - Electric Feel",
  );
  expect(screen.getByRole("link", { name: "Tune My Music" })).toHaveAttribute(
    "href",
    "https://www.tunemymusic.com/",
  );
});

it("selects the text when the browser refuses to copy", async () => {
  const user = userEvent.setup();
  vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("Refused"));
  show(start, finish);

  await user.click(button("Copy for Spotify"));

  const box = screen.getByRole<HTMLTextAreaElement>("textbox");
  expect(box).toHaveFocus();
  expect(box).toHaveAttribute("readonly");
  expect(box.selectionEnd - box.selectionStart).toBe(box.value.length);
});
