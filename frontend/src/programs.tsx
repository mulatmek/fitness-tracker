import { useState } from "react";
import {
  Archive,
  ArrowUpRight,
  Copy,
  Dumbbell,
  Plus,
  Search,
} from "lucide-react";
import { api } from "./api";
import {
  Empty,
  ErrorBox,
  ExercisePicker,
  Field,
  Modal,
  useLoad,
} from "./components";
import { fields, units } from "./domain";
import { useT } from "./i18n";
import { Heading } from "./main";
import type {
  Exercise,
  Mode,
  Page,
  Planned,
  Program,
  Template,
  Workout,
} from "./types";
export function ExerciseLibrary({ locale }: { locale: string }) {
  const t = useT();
  const [q, setQ] = useState(""),
    [muscle, setMuscle] = useState(""),
    [equipment, setEquipment] = useState(""),
    [mode, setMode] = useState(""),
    [rev, setRev] = useState(0),
    [editor, setEditor] = useState<Partial<Exercise> | null>(null),
    [detail, setDetail] = useState<Exercise | null>(null),
    [error, setError] = useState("");
  const { data, error: loadError } = useLoad<Page<Exercise>>(
    `/exercises?limit=100&q=${encodeURIComponent(q)}&muscle=${muscle}&equipment=${equipment}&tracking_mode=${mode}`,
    rev,
  );
  return (
    <>
      <Heading
        title="Exercises"
        action={
          <button
            className="primary"
            onClick={() =>
              setEditor({
                name: "",
                name_he: "",
                muscle: "chest",
                equipment: "none",
                tracking_mode: "WEIGHT_REPS",
                instructions: "",
                notes: "",
                increment_kg: 2.5,
              })
            }
          >
            <Plus size={18} />
            {t("New exercise")}
          </button>
        }
      />
      <div className="filters">
        <label className="search">
          <Search size={18} />
          <input
            placeholder={t("Search exercises")}
            aria-label={t("Search exercises")}
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </label>
        <select
          aria-label={t("Muscle")}
          value={muscle}
          onChange={(e) => setMuscle(e.target.value)}
        >
          <option value="">{t("All muscles")}</option>
          {["chest", "back", "legs", "shoulders", "arms", "core"].map((x) => (
            <option key={x} value={x}>
              {t(x)}
            </option>
          ))}
        </select>
        <select
          aria-label={t("Equipment")}
          value={equipment}
          onChange={(e) => setEquipment(e.target.value)}
        >
          <option value="">{t("All equipment")}</option>
          {[
            "barbell",
            "dumbbell",
            "machine",
            "cable",
            "bodyweight",
            "none",
            "bike",
          ].map((x) => (
            <option key={x} value={x}>
              {t(x)}
            </option>
          ))}
        </select>
        <select
          aria-label={t("Tracking mode")}
          value={mode}
          onChange={(e) => setMode(e.target.value)}
        >
          <option value="">{t("All modes")}</option>
          {Object.keys(fields).map((x) => (
            <option key={x} value={x}>
              {t(x)}
            </option>
          ))}
        </select>
      </div>
      <ErrorBox error={error || loadError} />
      <div className="exercise-grid">
        {data?.items.map((e) => (
          <button
            className="card exercise-card"
            key={e.id}
            onClick={() => setDetail(e)}
          >
            <div className="exercise-art">
              <Dumbbell size={47} strokeWidth={1.2} />
              <span className="badge">
                {t(e.owner_id ? "Custom" : "Built-in")}
              </span>
            </div>
            <h3>{locale === "he" ? e.name_he || e.name : e.name}</h3>
            <p>
              {t(e.muscle)} · {t(e.equipment)}
            </p>
            <small>{t(e.tracking_mode)}</small>
          </button>
        ))}
      </div>
      {data && !data.items.length && <Empty>{t("No exercises found")}</Empty>}
      {detail && (
        <Modal
          title={locale === "he" ? detail.name_he || detail.name : detail.name}
          close={() => setDetail(null)}
        >
          <p>
            {t(detail.tracking_mode)} · {t(detail.muscle)} ·{" "}
            {t(detail.equipment)}
          </p>
          <p>{detail.instructions}</p>
          <p>{detail.notes}</p>
          {detail.video_url && (
            <a
              href={detail.video_url}
              rel="noopener noreferrer"
              target="_blank"
            >
              {t("Video URL")} ↗
            </a>
          )}
          <div className="actions">
            <button
              onClick={() => {
                setEditor({
                  ...detail,
                  id: undefined,
                  owner_id: undefined,
                  name: detail.name + " (copy)",
                });
                setDetail(null);
              }}
            >
              <Copy size={16} />
              {t("Clone")}
            </button>
            {detail.owner_id && (
              <>
                <button
                  onClick={() => {
                    setEditor(detail);
                    setDetail(null);
                  }}
                >
                  {t("Edit")}
                </button>
                <button
                  onClick={async () => {
                    if (!confirm(t("Delete this item?"))) return;
                    try {
                      await api("/exercises/" + detail.id, "DELETE");
                      setDetail(null);
                      setRev((x) => x + 1);
                    } catch (e) {
                      setError((e as Error).message);
                    }
                  }}
                >
                  {t("Archive")}
                </button>
              </>
            )}
          </div>
        </Modal>
      )}
      {editor && (
        <ExerciseEditor
          value={editor}
          close={() => setEditor(null)}
          saved={() => {
            setEditor(null);
            setRev((x) => x + 1);
          }}
        />
      )}
    </>
  );
}
function ExerciseEditor({
  value,
  close,
  saved,
}: {
  value: Partial<Exercise>;
  close: () => void;
  saved: () => void;
}) {
  const [form, setForm] = useState(value),
    [error, setError] = useState("");
  const t = useT();
  return (
    <Modal title={value.id ? "Edit" : "New exercise"} close={close}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            const body = {
              name: form.name,
              name_he: form.name_he || "",
              muscle: form.muscle,
              equipment: form.equipment,
              tracking_mode: form.tracking_mode,
              instructions: form.instructions || "",
              notes: form.notes || "",
              increment_kg: form.increment_kg || 2.5,
              video_url: form.video_url || null,
            };
            await api(
              "/exercises" + (form.id ? "/" + form.id : ""),
              form.id ? "PATCH" : "POST",
              body,
            );
            saved();
          } catch (e) {
            setError((e as Error).message);
          }
        }}
      >
        <div className="form-grid">
          {[
            "name",
            "name_he",
            "muscle",
            "equipment",
            "instructions",
            "notes",
            "video_url",
          ].map((key, i) => (
            <Field
              key={key}
              label={
                [
                  "Name",
                  "Hebrew name",
                  "Muscle",
                  "Equipment",
                  "Instructions",
                  "Notes",
                  "Video URL",
                ][i]
              }
            >
              <input
                required={i === 0 || i === 2 || i === 3}
                value={String(form[key as keyof Exercise] || "")}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
              />
            </Field>
          ))}
          <Field label="Tracking mode">
            <select
              disabled={!!form.id}
              value={form.tracking_mode}
              onChange={(e) =>
                setForm({ ...form, tracking_mode: e.target.value as Mode })
              }
            >
              {Object.keys(fields).map((x) => (
                <option key={x} value={x}>
                  {t(x)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Increment (kg)">
            <input
              type="number"
              min="0.1"
              max="100"
              step="0.1"
              value={form.increment_kg}
              onChange={(e) =>
                setForm({ ...form, increment_kg: +e.target.value })
              }
            />
          </Field>
        </div>
        <ErrorBox error={error} />
        <button className="primary">{t("Save")}</button>
      </form>
    </Modal>
  );
}
export function Programs({
  locale,
  go,
}: {
  locale: string;
  go: (p: string) => void;
}) {
  const t = useT();
  const [archived, setArchived] = useState(false),
    [rev, setRev] = useState(0),
    [editor, setEditor] = useState<Partial<Program> | null>(null),
    [error, setError] = useState("");
  const { data, error: loadError } = useLoad<Page<Program>>(
    "/programs?limit=100&archived=" + archived,
    rev,
  );
  const refresh = () => setRev((x) => x + 1);
  async function action(p: Program, kind: string) {
    try {
      await api(
        `/programs/${p.id}${kind === "archive" ? "" : "/" + kind}`,
        kind === "archive" ? "DELETE" : "POST",
      );
      refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <>
      <Heading
        title="Programs"
        action={
          <button
            className="primary"
            onClick={() =>
              setEditor({
                name: "",
                mode: "ROTATION",
                weekly_target: null,
                templates: [{ name: "Workout A", weekdays: [], exercises: [] }],
              })
            }
          >
            <Plus size={18} />
            {t("Create program")}
          </button>
        }
      />
      <div className="tabs">
        <button
          className={!archived ? "active" : ""}
          onClick={() => setArchived(false)}
        >
          {t("Programs")}
        </button>
        <button
          className={archived ? "active" : ""}
          onClick={() => setArchived(true)}
        >
          {t("Archived")}
        </button>
      </div>
      <ErrorBox error={error || loadError} />
      <div className="program-grid">
        {data?.items.map((p) => (
          <section className="card" key={p.id}>
            <div className="section-title">
              <span className="badge">
                {t(p.mode === "WEEKLY" ? "Weekly" : "Rotation")}
              </span>
              {p.active && <span className="badge accent">{t("Active")}</span>}
            </div>
            <h2>{p.name}</h2>
            {p.templates.map((template, i) => (
              <div className="template-preview" key={i}>
                <span className="template-letter">
                  {String.fromCharCode(65 + i)}
                </span>
                <div>
                  <b>{template.name}</b>
                  <small>
                    {template.exercises.length} {t("Exercises")}
                  </small>
                </div>
                {!archived && (
                  <button
                    aria-label={t("Start workout")}
                    className="icon"
                    onClick={async () => {
                      try {
                        const w = await api<Workout>("/workouts", "POST", {
                          client_request_id: crypto.randomUUID(),
                          mode: "TEMPLATE",
                          template_id: template.id,
                        });
                        go("workout/" + w.id);
                      } catch (e) {
                        setError((e as Error).message);
                      }
                    }}
                  >
                    <ArrowUpRight size={20} />
                  </button>
                )}
              </div>
            ))}
            <div className="actions">
              <button onClick={() => action(p, "clone")}>
                <Copy size={15} />
                {t("Clone")}
              </button>
              {!archived && (
                <>
                  <button onClick={() => setEditor(p)}>{t("Edit")}</button>
                  {!p.active && (
                    <button onClick={() => action(p, "activate")}>
                      {t("Activate")}
                    </button>
                  )}
                  <button
                    onClick={() => {
                      if (confirm(t("Delete this item?"))) action(p, "archive");
                    }}
                    aria-label={t("Archive")}
                  >
                    <Archive size={15} />
                  </button>
                </>
              )}
            </div>
          </section>
        ))}
      </div>
      {data && !data.items.length && (
        <Empty>{t("Create your first program or start a free workout.")}</Empty>
      )}
      {editor && (
        <ProgramEditor
          initial={editor}
          locale={locale}
          close={() => setEditor(null)}
          saved={() => {
            setEditor(null);
            refresh();
          }}
        />
      )}
    </>
  );
}
function ProgramEditor({
  initial,
  locale,
  close,
  saved,
}: {
  initial: Partial<Program>;
  locale: string;
  close: () => void;
  saved: () => void;
}) {
  const t = useT();
  const [name, setName] = useState(initial.name || ""),
    [mode, setMode] = useState(initial.mode || "ROTATION"),
    [target, setTarget] = useState(initial.weekly_target || ""),
    [templates, setTemplates] = useState<Template[]>(
      structuredClone(initial.templates || []),
    ),
    [picker, setPicker] = useState<number | null>(null),
    [error, setError] = useState("");
  const { data: catalog } = useLoad<Page<Exercise>>("/exercises?limit=100");
  function changeTemplate(index: number, fn: (x: Template) => void) {
    setTemplates((items) => {
      const copy = structuredClone(items);
      fn(copy[index]);
      return copy;
    });
  }
  const days = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
  ];
  return (
    <Modal title={initial.id ? "Edit" : "Create program"} close={close}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            const body = {
              name,
              mode,
              weekly_target: target ? Number(target) : null,
              templates: templates.map((w) => ({
                name: w.name,
                weekdays: w.weekdays,
                exercises: w.exercises.map((e) => ({
                  exercise_id: e.exercise_id,
                  rest_sec: e.rest_sec,
                  group_id: e.group_id || null,
                  notes: e.notes || "",
                  sets: e.sets,
                })),
              })),
              ...(initial.id ? { expected_version: initial.version } : {}),
            };
            await api(
              "/programs" + (initial.id ? "/" + initial.id : ""),
              initial.id ? "PATCH" : "POST",
              body,
            );
            saved();
          } catch (e) {
            setError((e as Error).message);
          }
        }}
      >
        <div className="form-grid">
          <Field label="Program name">
            <input
              required
              maxLength={120}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </Field>
          <Field label="Type">
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as Program["mode"])}
            >
              <option value="ROTATION">{t("Rotation")}</option>
              <option value="WEEKLY">{t("Weekly")}</option>
            </select>
          </Field>
          <Field label="Weekly target (optional)">
            <input
              type="number"
              min="1"
              max="21"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </Field>
        </div>
        {templates.map((w, wi) => (
          <section className="editor-template" key={wi}>
            <div className="actions">
              <input
                required
                aria-label={t("Workout name")}
                value={w.name}
                onChange={(e) =>
                  changeTemplate(wi, (x) => {
                    x.name = e.target.value;
                  })
                }
              />
              <button
                type="button"
                onClick={() =>
                  setTemplates(templates.filter((_, i) => wi !== i))
                }
              >
                {t("Remove")}
              </button>
            </div>
            {mode === "WEEKLY" && (
              <div className="day-picker">
                {days.map((d, di) => (
                  <label key={d}>
                    <input
                      type="checkbox"
                      checked={w.weekdays.includes(di)}
                      onChange={(e) =>
                        changeTemplate(wi, (x) => {
                          x.weekdays = e.target.checked
                            ? [...x.weekdays, di]
                            : x.weekdays.filter((v) => v !== di);
                        })
                      }
                    />
                    {t(d)}
                  </label>
                ))}
              </div>
            )}
            {w.exercises.map((exercise, ei) => {
              const entry = catalog?.items.find(
                (v) => v.id === exercise.exercise_id,
              );
              const tracking = entry?.tracking_mode || "WEIGHT_REPS";
              return (
                <div className="planned-exercise" key={ei}>
                  <div className="section-title">
                    <h3>
                      {locale === "he"
                        ? entry?.name_he || entry?.name
                        : entry?.name}
                    </h3>
                    <button
                      type="button"
                      className="text-button"
                      onClick={() =>
                        changeTemplate(wi, (x) => {
                          x.exercises.splice(ei, 1);
                        })
                      }
                    >
                      {t("Remove")}
                    </button>
                  </div>
                  <div className="inline-inputs">
                    <Field label="Rest (sec)">
                      <input
                        type="number"
                        min="0"
                        max="3600"
                        value={exercise.rest_sec}
                        onChange={(e) =>
                          changeTemplate(wi, (x) => {
                            x.exercises[ei].rest_sec = +e.target.value;
                          })
                        }
                      />
                    </Field>
                    <Field label="Superset group">
                      <input
                        value={exercise.group_id || ""}
                        onChange={(e) =>
                          changeTemplate(wi, (x) => {
                            x.exercises[ei].group_id = e.target.value || null;
                          })
                        }
                      />
                    </Field>
                  </div>
                  {exercise.sets.map((set, si) => (
                    <div key={si} className="planned-set">
                      <span className="set-number">{si + 1}</span>
                      <select
                        aria-label={t("Type")}
                        value={set.set_type || "NORMAL"}
                        onChange={(e) =>
                          changeTemplate(wi, (x) => {
                            x.exercises[ei].sets[si].set_type = e.target.value;
                          })
                        }
                      >
                        {["NORMAL", "WARMUP", "DROP", "FAILURE"].map((v) => (
                          <option value={v} key={v}>
                            {t(v)}
                          </option>
                        ))}
                      </select>
                      {fields[tracking].map((field) => (
                        <Field key={field} label={field}>
                          <input
                            type="number"
                            min="0"
                            step={
                              field.endsWith("_kg") || field === "distance_km"
                                ? "0.1"
                                : "1"
                            }
                            aria-label={`${t(field)} (${units[field]})`}
                            placeholder={units[field]}
                            value={String(set[field as keyof Planned] ?? "")}
                            onChange={(e) =>
                              changeTemplate(wi, (x) => {
                                (x.exercises[ei].sets[si] as any)[field] =
                                  e.target.value === ""
                                    ? null
                                    : +e.target.value;
                              })
                            }
                          />
                        </Field>
                      ))}
                      {tracking.endsWith("REPS") &&
                        ["reps_min", "reps_max"].map((field, i) => (
                          <Field
                            key={field}
                            label={i ? "Reps maximum" : "Reps minimum"}
                          >
                            <input
                              type="number"
                              min="1"
                              value={String(set[field as keyof Planned] ?? "")}
                              onChange={(e) =>
                                changeTemplate(wi, (x) => {
                                  (x.exercises[ei].sets[si] as any)[field] =
                                    e.target.value === ""
                                      ? undefined
                                      : +e.target.value;
                                })
                              }
                            />
                          </Field>
                        ))}
                      {set.set_type === "DROP" && (
                        <>
                          <Field label="Drop group">
                            <input
                              value={set.group_id || ""}
                              required
                              onChange={(e) =>
                                changeTemplate(wi, (x) => {
                                  x.exercises[ei].sets[si].group_id =
                                    e.target.value;
                                })
                              }
                            />
                          </Field>
                          <Field label="Drop stage">
                            <input
                              type="number"
                              min="0"
                              required
                              value={set.drop_stage ?? 0}
                              onChange={(e) =>
                                changeTemplate(wi, (x) => {
                                  x.exercises[ei].sets[si].drop_stage =
                                    +e.target.value;
                                })
                              }
                            />
                          </Field>
                        </>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          changeTemplate(wi, (x) => {
                            x.exercises[ei].sets.splice(si, 1);
                          })
                        }
                        aria-label={t("Remove")}
                      >
                        ×
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    className="text-button"
                    onClick={() =>
                      changeTemplate(wi, (x) => {
                        x.exercises[ei].sets.push({ set_type: "NORMAL" });
                      })
                    }
                  >
                    + {t("Add set")}
                  </button>
                </div>
              );
            })}
            <button type="button" onClick={() => setPicker(wi)}>
              + {t("Add exercise")}
            </button>
          </section>
        ))}
        <div className="actions">
          <button
            type="button"
            onClick={() =>
              setTemplates([
                ...templates,
                {
                  name: "Workout " + String.fromCharCode(65 + templates.length),
                  weekdays: [],
                  exercises: [],
                },
              ])
            }
          >
            + {t("Add workout")}
          </button>
          <button className="primary">{t("Save")}</button>
        </div>
        <ErrorBox error={error} />
      </form>
      {picker !== null && (
        <ExercisePicker
          locale={locale}
          close={() => setPicker(null)}
          choose={(e) => {
            changeTemplate(picker, (w) => {
              w.exercises.push({
                exercise_id: e.id,
                rest_sec: 90,
                group_id: null,
                notes: "",
                sets: [
                  { set_type: "NORMAL" },
                  { set_type: "NORMAL" },
                  { set_type: "NORMAL" },
                ],
              });
            });
            setPicker(null);
          }}
        />
      )}
    </Modal>
  );
}
