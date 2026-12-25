import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { type ComponentProps, createRef } from "react";
import { expect, it, vi } from "vitest";
import { ArtistForm } from "./ArtistForm";

const inputRef = createRef<HTMLInputElement>();
const setUp = (changes: Partial<ComponentProps<typeof ArtistForm>> = {}) => {
  const props = {
    draft: "",
    notice: null,
    isBuilding: false,
    inputRef,
    onType: vi.fn(),
    onAdd: vi.fn(),
    onBuild: vi.fn(),
    ...changes,
  };
  return { props, ...render(<ArtistForm {...props} />) };
};
const box = () => screen.getByRole("textbox", { name: "Add an artist" });

it("adds with Enter and builds with the button", async () => {
  const { props } = setUp();

  await userEvent.type(box(), "M{Enter}");
  await userEvent.click(screen.getByRole("button", { name: "Build playlist" }));

  expect(props.onType).toHaveBeenCalledWith("M");
  expect(props.onAdd).toHaveBeenCalledOnce();
  expect(props.onBuild).toHaveBeenCalledOnce();
});

it("doesn't restart the build that is already running, unless the box has another artist", async () => {
  const { props, rerender } = setUp({ isBuilding: true });
  const button = screen.getByRole("button", { name: "Build playlist" });

  expect(button).toHaveAttribute("aria-disabled", "true");
  await userEvent.click(button);
  expect(props.onBuild).not.toHaveBeenCalled();

  rerender(<ArtistForm {...props} draft="MGMT" />);
  expect(button).toHaveAttribute("aria-disabled", "false");
  await userEvent.click(button);
  expect(props.onBuild).toHaveBeenCalledOnce();
});

it("ties an error to the box and moves there", () => {
  setUp({ notice: { text: "No such artist.", isError: true } });

  expect(box()).toBeInvalid();
  expect(box()).toHaveAccessibleDescription("No such artist.");
  expect(box()).toHaveFocus();
});

it("leaves the focus alone when the visitor has moved on", () => {
  const { props, rerender } = setUp();
  const link = document.body.appendChild(document.createElement("button"));
  link.focus();

  rerender(<ArtistForm {...props} notice={{ text: "No such artist.", isError: true }} />);

  expect(link).toHaveFocus();
  link.remove();
});
