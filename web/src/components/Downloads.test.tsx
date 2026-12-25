import { render, screen } from "@testing-library/react";
import { createRef } from "react";
import { expect, it, vi } from "vitest";
import { Downloads } from "./Downloads";
import { HowItWorks } from "./HowItWorks";
import { Credits } from "./Credits";

const RELEASE = "https://github.com/Raymond-YZ/spotify-recommendation-bot/releases/latest/download";
const linksFor = (userAgent: string) => {
  vi.stubGlobal("navigator", { userAgent, maxTouchPoints: 0 });
  render(<Downloads headingRef={createRef()} />);
  return screen
    .getAllByRole("link", { name: /^Download for/ })
    .map((link) => link.getAttribute("href"));
};

it("puts Windows first for a visitor on Windows", () => {
  expect(linksFor("Windows NT 10.0")).toEqual([
    `${RELEASE}/Common-Ground-Windows.zip`,
    `${RELEASE}/Common-Ground-macOS.zip`,
  ]);
});

it("puts macOS first for a visitor on a Mac", () => {
  expect(linksFor("Macintosh")[0]).toBe(`${RELEASE}/Common-Ground-macOS.zip`);
});

it("says what the app needs and how to open it", () => {
  linksFor("Windows NT 10.0");

  expect(screen.getByText(/Spotify Premium and your own Spotify Client ID/)).toBeInTheDocument();
  expect(screen.getByText(/isn’t signed/)).toBeInTheDocument();
  expect(screen.getByText(/More info, then Run anyway/)).toBeInTheDocument();
  expect(screen.getByText(/choose Open Anyway/)).toBeInTheDocument();
});

it("links to the source and credits the music services", () => {
  render(
    <>
      <HowItWorks />
      <Credits />
    </>,
  );

  expect(screen.getByRole("link", { name: /Source code/ })).toHaveAttribute(
    "href",
    "https://github.com/Raymond-YZ/spotify-recommendation-bot",
  );
  expect(screen.getByText(/isn’t made or endorsed by/)).toBeInTheDocument();
});
