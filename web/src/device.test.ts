import { expect, it, vi } from "vitest";
import { visitorSystem } from "./device";

it.each([
  ["windows", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", 0],
  ["mac", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 0],
  ["other", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) an iPad", 5],
  ["other", "Mozilla/5.0 (X11; Linux x86_64)", 0],
])("recognises %s from %s", (system, userAgent, maxTouchPoints) => {
  vi.stubGlobal("navigator", { userAgent, maxTouchPoints });

  expect(visitorSystem()).toBe(system);
});
