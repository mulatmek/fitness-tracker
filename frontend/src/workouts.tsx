import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Check,
  CheckCheck,
  ChevronLeft,
  Dumbbell,
  Pause,
  Play,
  Plus,
  Trash2,
} from "lucide-react";
import { api, operation } from "./api";
import {
  Empty,
  ErrorBox,
  ExercisePicker,
  Field,
  RestTimer,
  SessionClock,
  useLoad,
} from "./components";
import { clock, fields, setPayload, units } from "./domain";
import { useT } from "./i18n";
import { Heading } from "./main";
import type {
  Exercise,
  Page,
  Profile,
  SessionExercise,
  SetRow,
  Workout,
} from "./types";
export function WorkoutScreen({
  id,
  profile,
  go,
}: {
  id: string;
  profile: Profile;
  go: (p: string) => void;
}) {
  const t = useT();
  const [revision, setRevision] = useState(0);
  const { data: loaded, error: loadError } = useLoad<Workout>(
    "/workouts/" + id,
    revision,
  );
  const { data: recommendations } = useLoad<any[]>(
    "/workouts/" + id + "/recommendations",
  );
  const { data: summary } = useLoad<any>(
    "/workouts/" + id + "/summary",
    revision,
  );
  const [workout, setWorkout] = useState<Workout | null>(null),
    [picker, setPicker] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [suggestions, setSuggestions] = useState<Record<string, any>>({}),
    [dismissed, setDismissed] = useState<string[]>([]);
  useEffect(() => {
    if (loaded) setWorkout(loaded);
  }, [loaded]);
  const current = useRef<Workout | null>(null);
  current.current = workout;
  async function mutate(path: string, method: string, body?: unknown) {
    setBusy(true);
    setError("");
    try {
      const value = await api<Workout>(path, method, body);
      setWorkout(value);
      setRevision((x) => x + 1);
      return value;
    } catch (e) {
      setError((e as Error).message);
      throw e;
    } finally {
      setBusy(false);
    }
  }
  async function lifecycle(action: string, status?: string) {
    if (!workout) return;
    if (
      action === "finish" &&
      !confirm(
        status === "PARTIAL"
          ? t(
              "Unperformed sets will remain excluded from progress. Finish partial?",
            )
          : t("Finish workout") + "?",
      )
    )
      return;
    try {
      await mutate(`/workouts/${id}/${action}`, "POST", {
        ...operation(workout.version),
        ...(status ? { status } : {}),
        ...(status === "PARTIAL" ? { advance_rotation: false } : {}),
      });
    } catch {
      /* Error remains visible; no successful-save state is shown. */
    }
  }
  if (!workout)
    return (
      <>
        <Heading title="Active workout" />
        <ErrorBox error={loadError} />
        <button onClick={() => setRevision((x) => x + 1)}>{t("Retry")}</button>
      </>
    );
  const finalized =
    workout.state === "COMPLETED" || workout.state === "PARTIAL";
  const allSets = workout.exercises.flatMap((e) => e.sets),
    completed = allSets.filter((s) => s.completed).length;
  return (
    <>
      <button className="text-button" onClick={() => go("history")}>
        <ChevronLeft size={17} />
        {t("History")}
      </button>
      <Heading
        title={workout.name}
        sub={`${workout.activity_date} · ${t(workout.state)}`}
        action={
          <span className="workout-clock">
            <span className={workout.state === "ACTIVE" ? "status-dot" : ""} />
            <SessionClock
              active={workout.active_duration_sec}
              since={workout.active_since}
            />
          </span>
        }
      />
      <ErrorBox error={error || loadError} />
      <div className="workout-status">
        <span>
          {t("Completed sets")}{" "}
          <b>
            {completed}/{allSets.length}
          </b>
        </span>
        <div className="progress-track">
          <div
            style={{
              width: `${allSets.length ? (completed / allSets.length) * 100 : 0}%`,
            }}
          />
        </div>
        {!finalized && (
          <button
            disabled={busy}
            onClick={() =>
              lifecycle(workout.state === "PAUSED" ? "resume" : "pause")
            }
          >
            {workout.state === "PAUSED" ? (
              <Play size={15} />
            ) : (
              <Pause size={15} />
            )}{" "}
            {t(workout.state === "PAUSED" ? "Resume" : "Pause")}
          </button>
        )}
      </div>
      {finalized && summary && (
        <section className="card summary">
          <CheckCheck size={28} />
          <h2>{t("Workout summary")}</h2>
          <div className="summary-grid">
            <span>
              {t("Duration")}
              <b>{clock(summary.duration_sec)}</b>
            </span>
            <span>
              {t("Completed sets")}
              <b>{summary.completed_sets}</b>
            </span>
            {Object.entries(summary.volume_by_mode || {}).map(
              ([mode, volume]) => (
                <span key={mode}>
                  {t(mode)} · {t("Working volume")}
                  <b>{Number(volume).toFixed(1)} kg·reps</b>
                </span>
              ),
            )}
          </div>
          <p className="muted">
            {summary.previous
              ? `${t("Previous")}: ${summary.previous.completed_sets} ${t("Completed sets")}, ${clock(summary.previous.duration_sec)}`
              : t("No previous comparable workout")}
          </p>
        </section>
      )}
      {!finalized && <RestTimer />}
      <div className="workout-exercises">
        {workout.exercises.map((exercise, ei) => {
          const rec = recommendations?.find(
            (r) => r.session_exercise_id === exercise.id,
          );
          return (
            <section className="card logged-exercise" key={exercise.id}>
              <div className="section-title">
                <div className="exercise-title">
                  <span className="exercise-icon">
                    <Dumbbell size={23} />
                  </span>
                  <div>
                    <h2>
                      {profile.language === "he"
                        ? exercise.name_he || exercise.name
                        : exercise.name}
                    </h2>
                    <small>
                      {t(exercise.tracking_mode)} · {t(exercise.muscle)}
                    </small>
                  </div>
                </div>
                <div className="actions">
                  <button
                    disabled={busy || ei === 0}
                    aria-label={t("Move up")}
                    className="icon"
                    onClick={() =>
                      mutate(
                        `/workouts/${id}/exercises/${exercise.id}`,
                        "PATCH",
                        { ...operation(workout.version), position: ei - 1 },
                      ).catch(() => {})
                    }
                  >
                    <ArrowUp size={17} />
                  </button>
                  <button
                    className="icon"
                    aria-label={t("Remove")}
                    onClick={async () => {
                      if (!confirm(t("Delete this item?"))) return;
                      try {
                        await api(
                          `/workouts/${id}/exercises/${exercise.id}?expected_version=${workout.version}`,
                          "DELETE",
                        );
                        setRevision((x) => x + 1);
                      } catch (e) {
                        setError((e as Error).message);
                      }
                    }}
                  >
                    <Trash2 size={17} />
                  </button>
                </div>
              </div>
              <div className="inline-inputs">
                <GroupInput
                  exercise={exercise}
                  save={(value) =>
                    mutate(
                      `/workouts/${id}/exercises/${exercise.id}`,
                      "PATCH",
                      {
                        ...operation(current.current!.version),
                        group_id: value,
                      },
                    ).then(() => {})
                  }
                />
                <small>{t("Working sets")}</small>
              </div>
              {rec && !dismissed.includes(exercise.id) && !finalized && (
                <div className="suggestion">
                  <div>
                    <b>
                      {t("Suggestion")} ·{" "}
                      {t(rec.action === "increase" ? "Increase" : "Current")}{" "}
                      {Number(rec.proposed_value)} kg
                    </b>
                    <small>
                      {profile.language === "he"
                        ? rec.action === "increase"
                          ? "כל סטי העבודה הגיעו ליעד העליון."
                          : "שמירה על המשקל ובדיקת החזרות והמאמץ."
                        : rec.reason}
                    </small>
                  </div>
                  <button
                    onClick={() => {
                      setSuggestions({ ...suggestions, [exercise.id]: rec });
                      setDismissed([...dismissed, exercise.id]);
                    }}
                  >
                    {t("Accept")}
                  </button>
                  <button
                    className="text-button"
                    onClick={() => setDismissed([...dismissed, exercise.id])}
                  >
                    {t("Dismiss")}
                  </button>
                </div>
              )}
              {exercise.sets.map((set, index) => (
                <SetEditor
                  key={set.id}
                  item={set}
                  index={index}
                  exercise={exercise}
                  workoutId={id}
                  suggestion={suggestions[exercise.id]}
                  saved={(value) => {
                    setWorkout(value);
                    setRevision((x) => x + 1);
                  }}
                  remove={async () => {
                    if (!confirm(t("Delete this item?"))) return;
                    try {
                      await api(
                        `/workouts/${id}/sets/${set.id}?expected_version=${current.current!.version}`,
                        "DELETE",
                      );
                      setRevision((x) => x + 1);
                    } catch (e) {
                      setError((e as Error).message);
                    }
                  }}
                />
              ))}
              <button
                className="text-button"
                disabled={busy}
                onClick={async () => {
                  try {
                    await mutate(
                      `/workouts/${id}/exercises/${exercise.id}/sets`,
                      "POST",
                      {
                        id: crypto.randomUUID(),
                        ...operation(0),
                        set_type: "NORMAL",
                        completed: false,
                      },
                    );
                  } catch {
                    /* Parent error displayed. */
                  }
                }}
              >
                <Plus size={17} />
                {t("Add set")}
              </button>
            </section>
          );
        })}
      </div>
      <div className="actions workout-actions">
        <button disabled={busy} onClick={() => setPicker(true)}>
          <Plus size={17} />
          {t("Add exercise")}
        </button>
        {!finalized && (
          <>
            <button
              disabled={busy}
              onClick={() => lifecycle("finish", "PARTIAL")}
            >
              {t("Finish partial")}
            </button>
            <button
              className="primary"
              disabled={busy}
              onClick={() => lifecycle("finish", "COMPLETED")}
            >
              <Check size={18} />
              {t("Finish workout")}
            </button>
          </>
        )}
        <button
          onClick={async () => {
            try {
              await api(`/workouts/${id}/save-template`, "POST");
              go("programs");
            } catch (e) {
              setError((e as Error).message);
            }
          }}
        >
          {t("Save as template")}
        </button>
        <button
          className="danger text-button"
          onClick={async () => {
            if (!confirm(t("Discard workout?"))) return;
            try {
              await api("/workouts/" + id, "DELETE");
              go("history");
            } catch (e) {
              setError((e as Error).message);
            }
          }}
        >
          {t("Delete")}
        </button>
      </div>
      {picker && (
        <ExercisePicker
          locale={profile.language}
          close={() => setPicker(false)}
          choose={async (e: Exercise) => {
            setPicker(false);
            try {
              await mutate(`/workouts/${id}/exercises`, "POST", {
                ...operation(workout.version),
                id: crypto.randomUUID(),
                exercise_id: e.id,
              });
            } catch {
              /* Parent error displayed. */
            }
          }}
        />
      )}
    </>
  );
}
function GroupInput({
  exercise,
  save,
}: {
  exercise: SessionExercise;
  save: (value: string | null) => Promise<void>;
}) {
  const [value, setValue] = useState(exercise.group_id || ""),
    [error, setError] = useState("");
  return (
    <div>
      <Field label="Superset group">
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onBlur={() => {
            if (value !== (exercise.group_id || ""))
              save(value || null).catch((e) => setError(e.message));
          }}
        />
      </Field>
      <ErrorBox error={error} />
    </div>
  );
}
function SetEditor({
  item,
  index,
  exercise,
  workoutId,
  suggestion,
  saved,
  remove,
}: {
  item: SetRow;
  index: number;
  exercise: SessionExercise;
  workoutId: string;
  suggestion: any;
  saved: (w: Workout) => void;
  remove: () => void;
}) {
  const t = useT();
  const [draft, setDraft] = useState(item),
    [status, setStatus] = useState("Saved"),
    [failure, setFailure] = useState("");
  const [pending, setPending] = useState<any>(null);
  useEffect(() => {
    if (status === "Saved") setDraft(item);
  }, [item, status]);
  useEffect(() => {
    if (suggestion && !item.completed) {
      setDraft((d) => ({
        ...d,
        [suggestion.field]: suggestion.proposed_value,
      }));
      setStatus("Unsaved");
    }
  }, [suggestion, item.completed]);
  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (status !== "Saved") {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [status]);
  function change(key: string, value: unknown) {
    setDraft((d) => ({ ...d, [key]: value }));
    setStatus("Unsaved");
    setPending(null);
  }
  async function save(complete: boolean, retry = false) {
    const body =
      retry && pending
        ? pending
        : {
            ...setPayload(draft),
            completed: complete,
            ...operation(item.version),
          };
    setPending(body);
    setStatus("Saving…");
    setFailure("");
    try {
      const w = await api<Workout>(
        `/workouts/${workoutId}/sets/${item.id}`,
        "PATCH",
        body,
      );
      saved(w);
      setStatus("Saved");
      setPending(null);
    } catch (e) {
      setFailure((e as Error).message);
      setStatus("Save failed — retry");
    }
  }
  const previous = Object.keys(item.previous).length > 0;
  return (
    <div
      data-unsaved={status !== "Saved"}
      className={"set-editor " + (item.completed ? "is-complete" : "")}
    >
      <div className="set-top">
        <span className="set-number">
          {item.completed ? <Check size={15} /> : index + 1}
        </span>
        <select
          aria-label={t("Type")}
          value={draft.set_type}
          onChange={(e) => {
            change("set_type", e.target.value);
            if (e.target.value !== "DROP") change("drop_stage", null);
          }}
        >
          {["NORMAL", "WARMUP", "DROP", "FAILURE"].map((x) => (
            <option key={x} value={x}>
              {t(x)}
            </option>
          ))}
        </select>
        <small
          className={"save-status " + (status === "Saved" ? "success" : "")}
        >
          {t(status)}
        </small>
        <button aria-label={t("Remove")} className="icon" onClick={remove}>
          ×
        </button>
      </div>
      {previous ? (
        <small className="previous">
          {t("Previous")}:{" "}
          {fields[exercise.tracking_mode]
            .map((k) => `${item.previous[k] ?? "—"} ${units[k]}`)
            .join(" · ")}{" "}
          · {String(item.previous.date || "")}
        </small>
      ) : (
        <small className="previous">{t("No previous performance")}</small>
      )}
      <div className="set-fields">
        {fields[exercise.tracking_mode].map((key) => (
          <Field label={key} key={key}>
            <div className="unit-input">
              <input
                inputMode="decimal"
                type="number"
                min="0"
                step={
                  key.endsWith("_kg") || key === "distance_km" ? "0.1" : "1"
                }
                value={String(draft[key as keyof SetRow] ?? "")}
                onChange={(e) =>
                  change(key, e.target.value === "" ? null : +e.target.value)
                }
              />
              <span>{units[key]}</span>
            </div>
          </Field>
        ))}
        <button
          className={draft.completed ? "completed-button" : "primary"}
          disabled={status === "Saving…"}
          onClick={() => save(true)}
        >
          <Check size={18} />
          {t(draft.completed ? "Save set" : "Complete set")}
        </button>
      </div>
      <details>
        <summary>
          {t("Notes")} / RPE / RIR / {t("Drop group")}
        </summary>
        <div className="form-grid">
          {["rpe", "rir", "rest_sec"].map((k) => (
            <Field
              key={k}
              label={k === "rest_sec" ? "Rest (sec)" : k.toUpperCase()}
            >
              <input
                type="number"
                min={k === "rpe" ? 1 : 0}
                max={k === "rpe" ? 10 : k === "rir" ? 100 : 3600}
                value={String(draft[k as keyof SetRow] ?? "")}
                onChange={(e) =>
                  change(k, e.target.value === "" ? null : +e.target.value)
                }
              />
            </Field>
          ))}
          <Field label="Notes">
            <input
              value={draft.notes}
              maxLength={2000}
              onChange={(e) => change("notes", e.target.value)}
            />
          </Field>
          {draft.set_type === "DROP" && (
            <>
              <Field label="Drop group">
                <input
                  value={draft.group_id || ""}
                  onChange={(e) => change("group_id", e.target.value || null)}
                />
              </Field>
              <Field label="Drop stage">
                <input
                  type="number"
                  min="0"
                  max="20"
                  value={draft.drop_stage ?? 0}
                  onChange={(e) => change("drop_stage", +e.target.value)}
                />
              </Field>
            </>
          )}
        </div>
        <button
          onClick={() => save(draft.completed)}
          disabled={status === "Saving…"}
        >
          {t("Save set")}
        </button>
        {draft.completed && (
          <button disabled={status === "Saving…"} onClick={() => save(false)}>
            {t("Undo completion")}
          </button>
        )}
      </details>
      {failure && (
        <>
          <ErrorBox error={failure} />
          <button onClick={() => save(!!pending?.completed, true)}>
            {t("Retry")}
          </button>
        </>
      )}
    </div>
  );
}
export function HistoryScreen({ go }: { go: (path: string) => void }) {
  const t = useT();
  const [state, setState] = useState(""),
    [start, setStart] = useState(""),
    [end, setEnd] = useState(""),
    [offset, setOffset] = useState(0),
    [items, setItems] = useState<any[]>([]);
  const path = `/workouts/history?state=${state}&offset=${offset}${start ? "&start=" + start : ""}${end ? "&end=" + end : ""}`;
  const { data, error } = useLoad<Page<any>>(path);
  useEffect(() => {
    if (data)
      setItems((old) => (offset ? [...old, ...data.items] : data.items));
  }, [data, offset]);
  return (
    <>
      <Heading title="History" />
      <div className="filters">
        <select
          aria-label={t("Type")}
          value={state}
          onChange={(e) => {
            setState(e.target.value);
            setOffset(0);
          }}
        >
          <option value="">{t("All statuses")}</option>
          {["ACTIVE", "PAUSED", "COMPLETED", "PARTIAL"].map((x) => (
            <option key={x} value={x}>
              {t(x)}
            </option>
          ))}
        </select>
        <input
          aria-label={t("Start")}
          type="date"
          value={start}
          onChange={(e) => {
            setStart(e.target.value);
            setOffset(0);
          }}
        />
        <input
          aria-label={t("Date")}
          type="date"
          value={end}
          onChange={(e) => {
            setEnd(e.target.value);
            setOffset(0);
          }}
        />
      </div>
      <ErrorBox error={error} />
      <section className="card history-list">
        {items.map((w) => (
          <button
            className="history-row"
            key={w.id}
            onClick={() => go("workout/" + w.id)}
          >
            <span className="history-date">
              <b>{w.activity_date.slice(8)}</b>
              <small>{w.activity_date.slice(0, 7)}</small>
            </span>
            <span className="history-name">
              <b>{w.name}</b>
              <small>
                {w.summary.completed_sets} {t("Completed sets")} ·{" "}
                {clock(w.active_duration_sec)}
              </small>
            </span>
            <span
              className={"badge " + (w.state === "COMPLETED" ? "accent" : "")}
            >
              {t(w.state)}
            </span>
            <ChevronLeft size={16} className="flip" />
          </button>
        ))}
        {data && !items.length && <Empty>{t("No history yet")}</Empty>}
        {data?.next_offset != null && (
          <button onClick={() => setOffset(data.next_offset!)}>
            {t("Load more")}
          </button>
        )}
      </section>
      <button className="text-button" onClick={() => go("progress")}>
        {t("Monthly archive")} ↗
      </button>
    </>
  );
}
