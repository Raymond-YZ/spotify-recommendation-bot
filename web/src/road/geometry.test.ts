import { describe, expect, it } from "vitest";
import { drawRoads, planFrame } from "./geometry";

const COUNTS = [1, 2, 3, 4, 5];
const WIDTHS = [320, 390, 768, 821, 1080, 1440, 1920];
const isCompact = (width: number) => width <= 820;

describe.each(WIDTHS)("at %i px", (width) => {
  it.each(COUNTS)("keeps %i roads, houses and names on screen and off the playlist", (count) => {
    const frame = planFrame(width, isCompact(width), count);
    const padding = isCompact(width) ? 16 : 32;
    const contentLeft = Math.max(0, (width - 1080) / 2) + padding + frame.gutter;

    expect(frame.lanes).toHaveLength(count);
    for (const lane of frame.lanes) {
      const half = frame.houseWidth.stop / 2;
      expect(lane - half).toBeGreaterThanOrEqual(0);
      expect(lane + half).toBeLessThanOrEqual(contentLeft);
    }
    for (const centre of frame.labelCentres) {
      expect(centre - frame.labelWidth / 2).toBeGreaterThanOrEqual(0);
      expect(centre + frame.labelWidth / 2).toBeLessThanOrEqual(width);
    }
    for (const home of frame.homes) expect(home.y).toBeLessThan(frame.hillHeight);
  });
});

it("has no lanes or houses without artists", () => {
  expect(planFrame(1440, false, 0)).toMatchObject({ gutter: 0, lanes: [], homes: [] });
});

it("stands neighbouring houses at different heights from three artists on", () => {
  const [first, second, third] = planFrame(390, true, 3).homes;

  expect(second?.y).toBeGreaterThan(first?.y ?? 0);
  expect(third?.y).toBe(first?.y);
});

describe("roads", () => {
  const frame = planFrame(1440, false, 3);
  const page = { lanesEnd: 1500, height: 1700 };
  const [first = 0, second = 0, third = 0] = frame.lanes;

  it("meet on the lane of an artist they belong to", () => {
    const stops = [
      { y: 400, lanes: [1] },
      { y: 500, lanes: [0, 2] },
      { y: 600, lanes: [0, 1, 2] },
      { y: 700, lanes: [] },
    ];

    expect(drawRoads(frame, stops, page).meets).toEqual([second, first, second, null]);
  });

  it("arrive side by side at a shared stop, while others stay in their lane", () => {
    const { paths } = drawRoads(frame, [{ y: 500, lanes: [0, 2] }], page);

    expect(paths[0]).toContain(`${first - 4.5} 500`);
    expect(paths[2]).toContain(`${first + 4.5} 500`);
    expect(paths[1]).not.toContain(`${first}`);
  });

  it("stay in their lane until just before a distant stop", () => {
    const { paths } = drawRoads(frame, [{ y: 900, lanes: [0, 2] }], page);

    expect(paths[2]).toContain(`V790C${third} 845`);
  });

  it("run to the end of the playlist without stops, and always end together", () => {
    const { paths, goal } = drawRoads(frame, [], page);

    expect(goal).toEqual({ x: second, y: 1656 });
    expect(paths).toHaveLength(3);
    for (const path of paths) expect(path).toContain("V1550");
    expect(paths[1]?.endsWith("V1656")).toBe(true);
  });
});
