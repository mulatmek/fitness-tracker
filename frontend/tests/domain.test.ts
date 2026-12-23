import { describe, it, expect } from "vitest";
import { clock, fields, seconds, setPayload } from "../src/domain";
import { translate } from "../src/i18n";
import type { SetRow } from "../src/types";

describe("workout controls", () => {
  it("selects relevant fields for all seven modes", () => {
    expect(Object.keys(fields)).toHaveLength(7);
    expect(fields.ASSISTED_REPS).toEqual(["assistance_kg", "reps"]);
    expect(fields.DISTANCE_TIME).toEqual(["distance_km", "duration_sec"]);
    expect(fields.BODYWEIGHT_REPS).not.toContain("external_load_kg");
  });
  it("keeps timer values stable through reload and pause", () => {
    expect(
      seconds(40, "2026-12-23T10:00:00Z", Date.parse("2026-12-23T10:01:00Z")),
    ).toBe(100);
    expect(seconds(100, null)).toBe(100);
    expect(clock(100)).toBe("01:40");
  });
  it("sends actual fields without previous/planned snapshots", () => {
    const payload = setPayload({
      completed: false,
      notes: "",
      set_type: "NORMAL",
      reps: 5,
      previous: { reps: 8 },
      planned_targets: { reps: 10 },
    } as unknown as SetRow);
    expect(payload.reps).toBe(5);
    expect(payload.completed).toBe(false);
    expect(payload).not.toHaveProperty("previous");
    expect(payload).not.toHaveProperty("planned_targets");
  });
  it("translates system labels and preserves entered text", () => {
    expect(translate("Programs", "he")).toBe("תוכניות");
    expect(translate("Programs", "en")).toBe("Programs");
    expect(translate("My custom workout", "he")).toBe("My custom workout");
  });
});
