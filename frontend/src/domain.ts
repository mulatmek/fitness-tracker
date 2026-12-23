import type { Mode, SetRow } from "./types.ts";
export const fields: Record<Mode, string[]> = {
  WEIGHT_REPS: ["external_load_kg", "reps"],
  BODYWEIGHT_REPS: ["reps"],
  ADDED_WEIGHT_REPS: ["added_load_kg", "reps"],
  ASSISTED_REPS: ["assistance_kg", "reps"],
  TIMED: ["duration_sec"],
  DISTANCE_TIME: ["distance_km", "duration_sec"],
  MOBILITY: ["duration_sec", "reps"],
};
export const units: Record<string, string> = {
  external_load_kg: "kg",
  added_load_kg: "kg",
  assistance_kg: "kg",
  reps: "reps",
  duration_sec: "sec",
  distance_km: "km",
  weight_kg: "kg",
  body_fat_pct: "%",
  waist_cm: "cm",
  chest_cm: "cm",
  left_arm_cm: "cm",
  right_arm_cm: "cm",
  left_leg_cm: "cm",
  right_leg_cm: "cm",
  pace_min_km: "min/km",
  workouts_per_week: "workouts/week",
  volume_kg: "kg·reps",
};
export function seconds(
  active: number,
  since: string | null,
  now = Date.now(),
) {
  return (
    active +
    (since ? Math.max(0, Math.floor((now - Date.parse(since)) / 1000)) : 0)
  );
}
export function clock(total: number) {
  return `${Math.floor(total / 60)
    .toString()
    .padStart(2, "0")}:${Math.floor(total % 60)
    .toString()
    .padStart(2, "0")}`;
}
export function setPayload(set: SetRow) {
  return Object.fromEntries(
    [
      "set_type",
      "group_id",
      "drop_stage",
      "external_load_kg",
      "added_load_kg",
      "assistance_kg",
      "reps",
      "duration_sec",
      "distance_km",
      "rest_sec",
      "rpe",
      "rir",
      "notes",
      "completed",
    ].map((k) => [k, set[k as keyof SetRow] ?? (k === "notes" ? "" : null)]),
  );
}
