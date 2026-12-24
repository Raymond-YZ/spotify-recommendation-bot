import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { makePlaylist } from "../test-data";
import { Slope } from "./Slope";

const ARTISTS = [
  { name: "Daft Punk", slot: 0 },
  { name: "Tame Impala", slot: 1 },
  { name: "Gorillaz", slot: 2 },
];
const LAMPLIGHT = 'path[fill="#ffd05f"]';

it("draws one patterned road and one named house for each artist", () => {
  const { container } = render(
    <Slope artists={ARTISTS} tracks={[]} isBuilding>
      rows
    </Slope>,
  );

  expect(container.querySelectorAll(".roads.is-growing .road")).toHaveLength(3);
  expect(screen.getByText("Tame Impala")).toBeInTheDocument();
});

it("marks the artist's own track with a ring and lights the house of a shared one", () => {
  const { tracks } = makePlaylist();
  const { container } = render(
    <Slope artists={ARTISTS} tracks={tracks} isBuilding={false}>
      <i data-stop />
      <i data-stop />
    </Slope>,
  );

  expect(container.querySelectorAll("circle[r='9.5']")).toHaveLength(1);
  // The shared track's house and the one at the foot of the hill.
  expect(container.querySelectorAll(LAMPLIGHT)).toHaveLength(2);
});

it("leaves a house dark when only one artist is near the track", () => {
  const tracks = makePlaylist().tracks.map((track) => ({ ...track, near: ["Gorillaz"] }));
  const { container } = render(
    <Slope artists={ARTISTS} tracks={tracks} isBuilding={false}>
      <i data-stop />
      <i data-stop />
    </Slope>,
  );

  expect(container.querySelectorAll(LAMPLIGHT)).toHaveLength(1);
});

it("keeps the bare hill when there are no artists", () => {
  const { container } = render(
    <Slope artists={[]} tracks={[]} isBuilding>
      rows
    </Slope>,
  );

  expect(container.querySelector(".roads")).toBeNull();
  expect(container.querySelector(".hill")).toBeInTheDocument();
});
