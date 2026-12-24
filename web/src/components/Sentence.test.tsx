import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useRef, useState } from "react";
import { expect, it } from "vitest";
import { Sentence } from "./Sentence";

function Page({ names }: { names: string[] }) {
  const [picks, setPicks] = useState(names.map((name, slot) => ({ name, slot })));
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <Sentence
        picks={picks}
        onRemove={(index) => setPicks(picks.filter((_, other) => other !== index))}
        fallbackFocus={input}
      />
      <input ref={input} />
    </>
  );
}

const sentence = () =>
  document.querySelector(".sentence")?.textContent?.replace(/\s+/g, " ").trim();

it.each([
  [["A"], "A."],
  [["A", "B"], "A and B."],
  [["A", "The B", "C"], "A, The B, and C."],
  [[], "the artists you add."],
])("reads as one sentence with %j", (names, ending) => {
  render(<Page names={names} />);

  expect(sentence()).toBe(`Build a playlist from the music shared by ${ending}`);
});

it("moves the focus to the neighbour of a removed artist, and to the box after the last", async () => {
  render(<Page names={["A", "B"]} />);

  await userEvent.click(screen.getByRole("button", { name: "Remove B" }));
  expect(screen.getByRole("button", { name: "Remove A" })).toHaveFocus();

  await userEvent.keyboard("{Enter}");
  expect(screen.getByRole("textbox")).toHaveFocus();
});

it.each([
  [["A", "B"], "Build a playlist from the music shared by A and B"],
  [[], "Build a playlist from the music shared by the artists you add"],
])("has a heading that makes sense on its own with %j", (names, heading) => {
  render(<Page names={names} />);

  expect(screen.getByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
  expect(screen.queryAllByRole("listitem")).toHaveLength(names.length);
});
