import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { SAMPLE_PLAYLIST } from "../playlist/sample";
import { makeTrack } from "../test-data";
import { TrackRow } from "./TrackRow";

it("shows the track and links to it", () => {
  const { container } = render(<TrackRow track={makeTrack({ near: ["A", "B"] })} />);

  expect(screen.getByText("One More Time")).toBeInTheDocument();
  expect(screen.getByText("Near A and B")).toBeInTheDocument();
  expect(screen.getByText("3:20")).toBeInTheDocument();
  expect(
    screen.getByRole("link", { name: "Open in Spotify: One More Time by Daft Punk" }),
  ).toHaveAttribute("href", "https://open.spotify.com/track/track-1");
  expect(container.querySelector("img")).toHaveAttribute("src", "https://i.scdn.co/image/1");
});

it("keeps the cover's place when it is missing or fails to load", () => {
  const { container, rerender } = render(<TrackRow track={makeTrack()} />);
  fireEvent.error(container.querySelector("img")!);
  expect(container.querySelector(".cover.is-missing")).toBeInTheDocument();

  rerender(<TrackRow track={makeTrack({ coverUrl: null })} />);
  expect(container.querySelector(".cover.is-missing")).toBeInTheDocument();
});

it("draws a cover for a sample track and doesn't link to it", () => {
  const { container } = render(<TrackRow track={SAMPLE_PLAYLIST.tracks[0]!} />);

  expect(container.querySelector("svg.cover")).toBeInTheDocument();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});
