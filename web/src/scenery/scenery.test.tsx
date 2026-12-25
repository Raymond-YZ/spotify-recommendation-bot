import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { Fir } from "./Fir";
import { House } from "./House";

const LAMPLIGHT = '[fill="#ffd05f"]';

it("lights the windows of a shared house only", () => {
  const { container, rerender } = render(
    <svg>
      <House x={0} y={0} width={64} />
    </svg>,
  );
  expect(container.querySelector(LAMPLIGHT)).toBeNull();

  rerender(
    <svg>
      <House x={0} y={0} width={64} isLit />
    </svg>,
  );
  expect(container.querySelector(LAMPLIGHT)).not.toBeNull();
});

it("stands a fir with its trunk on the given point", () => {
  const { container } = render(
    <svg>
      <Fir x={100} y={200} width={60} />
    </svg>,
  );

  expect(container.querySelector("g")).toHaveAttribute("transform", "translate(70 103) scale(0.5)");
});
