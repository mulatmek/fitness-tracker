import type {
  Profile as ApiProfile,
  Exercise as ApiExercise,
  Set as ApiSet,
  SessionExercise as ApiSessionExercise,
  Workout as ApiWorkout,
} from "./generated";
export type Profile = ApiProfile;
export type Exercise = ApiExercise;
export type SetRow = ApiSet;
export type SessionExercise = ApiSessionExercise;
export type Workout = ApiWorkout;
export type Mode =
  | "WEIGHT_REPS"
  | "BODYWEIGHT_REPS"
  | "ADDED_WEIGHT_REPS"
  | "ASSISTED_REPS"
  | "TIMED"
  | "DISTANCE_TIME"
  | "MOBILITY";
export type Planned = Partial<
  Omit<
    SetRow,
    "previous" | "planned_targets" | "completed" | "version" | "id" | "position"
  >
> & {
  reps_min?: number;
  reps_max?: number;
};
export type Template = {
  id?: string;
  name: string;
  weekdays: number[];
  exercises: {
    exercise_id: string;
    rest_sec: number;
    group_id: string | null;
    notes: string;
    sets: Planned[];
  }[];
};
export type Program = {
  id: string;
  name: string;
  mode: "WEEKLY" | "ROTATION";
  active: boolean;
  archived: boolean;
  version: number;
  weekly_target: number | null;
  templates: Template[];
};
export type Page<T> = {
  items: T[];
  next_offset: number | null;
};
