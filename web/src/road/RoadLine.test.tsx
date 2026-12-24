import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { RoadLine } from "./RoadLine";

it("draws five lines that differ without their color", () => {
  const { container } = render(
    <svg>
      {[0, 1, 2, 3, 4].map((slot) => (
        <RoadLine key={slot} d="M0 0V9" slot={slot} />
      ))}
    </svg>,
  );

  const looks = [...container.querySelectorAll(".road")].map((road) =>
    [road.getAttribute("stroke-width"), road.getAttribute("stroke-dasharray")].join(),
  );
  expect(looks).toHaveLength(5);
  expect(new Set(looks).size).toBe(5);
});
