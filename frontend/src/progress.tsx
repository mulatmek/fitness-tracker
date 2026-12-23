import { useEffect, useState } from "react";
import { Plus, Target, Trash2 } from "lucide-react";
import { api } from "./api";
import { Chart, Empty, ErrorBox, Field, Modal, useLoad } from "./components";
import { fields, units } from "./domain";
import { useT } from "./i18n";
import { Heading } from "./main";
import type { Exercise, Page } from "./types";
const bodyFields = [
  "weight_kg",
  "body_fat_pct",
  "waist_cm",
  "chest_cm",
  "left_arm_cm",
  "right_arm_cm",
  "left_leg_cm",
  "right_leg_cm",
];
const localDate = () => new Date().toLocaleDateString("en-CA");
export function Measurements() {
  const t = useT();
  const [rev, setRev] = useState(0),
    [editor, setEditor] = useState<any>(null);
  const [error, setError] = useState(""),
    [metric, setMetric] = useState("weight_kg");
  const [offset, setOffset] = useState(0),
    [items, setItems] = useState<any[]>([]);
  const { data, error: loadError } = useLoad<Page<any>>(
    "/measurements?offset=" + offset,
    rev,
  );
  useEffect(() => {
    if (data)
      setItems((old) => (offset ? [...old, ...data.items] : data.items));
  }, [data, offset]);
  const refresh = () => {
    setOffset(0);
    setRev((x) => x + 1);
  };
  return (
    <>
      <Heading
        title="Measurements"
        action={
          <button
            className="primary"
            onClick={() => setEditor({ activity_date: localDate(), notes: "" })}
          >
            <Plus size={17} />
            {t("Add measurement")}
          </button>
        }
      />
      <ErrorBox error={error || loadError} />
      <section className="card">
        <div className="section-title">
          <h2>{t("Progress")}</h2>
          <select
            aria-label={t("Metric")}
            value={metric}
            onChange={(e) => setMetric(e.target.value)}
          >
            {bodyFields.map((k) => (
              <option key={k} value={k}>
                {t(k)} ({units[k]})
              </option>
            ))}
          </select>
        </div>
        <Chart
          unit={units[metric]}
          points={[...items]
            .reverse()
            .filter((v) => v[metric] != null)
            .map((v) => ({ date: v.activity_date, value: Number(v[metric]) }))}
        />
      </section>
      <section className="card">
        {items.map((v) => (
          <div className="measurement-row" key={v.id}>
            <b>{v.activity_date}</b>
            <div className="measurement-values">
              {bodyFields
                .filter((k) => v[k] != null)
                .map((k) => (
                  <span key={k}>
                    <small>{t(k)}</small>
                    <b>
                      {Number(v[k])} {units[k]}
                    </b>
                  </span>
                ))}
            </div>
            <button onClick={() => setEditor(v)}>{t("Edit")}</button>
            <button
              className="icon"
              aria-label={t("Delete")}
              onClick={async () => {
                if (!confirm(t("Delete this item?"))) return;
                try {
                  await api("/measurements/" + v.id, "DELETE");
                  refresh();
                } catch (e) {
                  setError((e as Error).message);
                }
              }}
            >
              <Trash2 size={17} />
            </button>
          </div>
        ))}
        {data && !items.length && <Empty>{t("No measurements yet")}</Empty>}
        {data?.next_offset != null && (
          <button onClick={() => setOffset(data.next_offset!)}>
            {t("Load more")}
          </button>
        )}
      </section>
      {editor && (
        <MeasurementEditor
          initial={editor}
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
function MeasurementEditor({
  initial,
  close,
  saved,
}: {
  initial: any;
  close: () => void;
  saved: () => void;
}) {
  const t = useT();
  const [form, setForm] = useState(initial),
    [error, setError] = useState("");
  return (
    <Modal title={initial.id ? "Edit" : "Add measurement"} close={close}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            const body = {
              activity_date: form.activity_date,
              notes: form.notes,
              ...Object.fromEntries(
                bodyFields.map((k) => [
                  k,
                  form[k] == null || form[k] === "" ? null : Number(form[k]),
                ]),
              ),
              ...(initial.id ? { expected_version: initial.version } : {}),
            };
            await api(
              "/measurements" + (initial.id ? "/" + initial.id : ""),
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
          <Field label="Date">
            <input
              type="date"
              required
              value={form.activity_date}
              onChange={(e) =>
                setForm({ ...form, activity_date: e.target.value })
              }
            />
          </Field>
          {bodyFields.map((k) => (
            <Field key={k} label={k}>
              <div className="unit-input">
                <input
                  type="number"
                  inputMode="decimal"
                  min="0.01"
                  step="0.1"
                  max={
                    k === "body_fat_pct"
                      ? 99.9
                      : k === "weight_kg"
                        ? 700
                        : k.includes("arm") || k.includes("leg")
                          ? 200
                          : 400
                  }
                  value={form[k] ?? ""}
                  onChange={(e) => setForm({ ...form, [k]: e.target.value })}
                />
                <span>{units[k]}</span>
              </div>
            </Field>
          ))}
          <Field label="Notes">
            <input
              maxLength={2000}
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
            />
          </Field>
        </div>
        <ErrorBox error={error} />
        <button className="primary">{t("Save")}</button>
      </form>
    </Modal>
  );
}
export function Goals({ locale }: { locale: string }) {
  const t = useT();
  const [rev, setRev] = useState(0),
    [editor, setEditor] = useState<any>(null),
    [error, setError] = useState("");
  const { data, error: loadError } = useLoad<Page<any>>(
    "/goals?limit=100",
    rev,
  );
  return (
    <>
      <Heading
        title="Goals"
        action={
          <button
            className="primary"
            onClick={() =>
              setEditor({
                name: "",
                metric: "weight_kg",
                direction: "decrease",
                baseline_value: "",
                target_value: "",
                unit: "kg",
                start_date: localDate(),
                target_date: "",
                exercise_id: null,
              })
            }
          >
            <Plus size={17} />
            {t("Create goal")}
          </button>
        }
      />
      <ErrorBox error={error || loadError} />
      <div className="goal-grid">
        {data?.items.map((goal) => (
          <section className="card goal-card" key={goal.id}>
            <div className="section-title">
              <Target size={24} />
              {goal.currently_achieved ? (
                <span className="badge accent">{t("Achieved")}</span>
              ) : goal.achieved_at ? (
                <span className="badge">{t("Previously achieved")}</span>
              ) : null}
            </div>
            <h2>{goal.name}</h2>
            <p>
              {t(goal.metric)} ·{" "}
              {t(goal.direction === "decrease" ? "Decrease" : "Increase")}
            </p>
            <div className="goal-value">
              <b>
                {goal.observed_value != null
                  ? Number(goal.observed_value).toFixed(1)
                  : "—"}{" "}
                <small>{goal.unit}</small>
              </b>
              <span>
                / {Number(goal.target_value)} {goal.unit}
              </span>
            </div>
            <div className="progress-track">
              <div style={{ width: `${goal.progress_pct ?? 0}%` }} />
            </div>
            <div className="section-title muted">
              <small>
                {t("Baseline")}: {Number(goal.baseline_value)}
              </small>
              <small>
                {goal.progress_pct != null
                  ? Math.round(goal.progress_pct) + "%"
                  : t("No observations yet")}
              </small>
            </div>
            {goal.target_date && (
              <small>
                {t("Deadline")}: {goal.target_date}
              </small>
            )}
            <div className="actions">
              <button onClick={() => setEditor(goal)}>{t("Edit")}</button>
              <button
                onClick={async () => {
                  if (!confirm(t("Delete this item?"))) return;
                  try {
                    await api("/goals/" + goal.id, "DELETE");
                    setRev((x) => x + 1);
                  } catch (e) {
                    setError((e as Error).message);
                  }
                }}
              >
                {t("Archive")}
              </button>
            </div>
          </section>
        ))}
      </div>
      {data && !data.items.length && <Empty>{t("No goals yet")}</Empty>}
      {editor && (
        <GoalEditor
          initial={editor}
          locale={locale}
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
function GoalEditor({
  initial,
  locale,
  close,
  saved,
}: {
  initial: any;
  locale: string;
  close: () => void;
  saved: () => void;
}) {
  const t = useT();
  const [form, setForm] = useState(initial),
    [error, setError] = useState("");
  const { data } = useLoad<Page<Exercise>>("/exercises?limit=100");
  const exercise = data?.items.find((e) => e.id === form.exercise_id);
  const options = exercise
    ? [
        ...fields[exercise.tracking_mode],
        ...(exercise.tracking_mode === "DISTANCE_TIME" ? ["pace_min_km"] : []),
      ]
    : [...bodyFields, "workouts_per_week"];
  return (
    <Modal title={initial.id ? "Edit" : "Create goal"} close={close}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await api(
              "/goals" + (initial.id ? "/" + initial.id : ""),
              initial.id ? "PATCH" : "POST",
              {
                name: form.name,
                exercise_id: form.exercise_id || null,
                metric: form.metric,
                direction: form.direction,
                baseline_value: Number(form.baseline_value),
                target_value: Number(form.target_value),
                unit: units[form.metric],
                start_date: form.start_date,
                target_date: form.target_date || null,
                ...(initial.id ? { expected_version: initial.version } : {}),
              },
            );
            saved();
          } catch (e) {
            setError((e as Error).message);
          }
        }}
      >
        <div className="form-grid">
          <Field label="Name">
            <input
              required
              maxLength={120}
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </Field>
          <Field label="Select exercise">
            <select
              value={form.exercise_id || ""}
              onChange={(e) => {
                const selected = data?.items.find(
                  (v) => v.id === e.target.value,
                );
                setForm({
                  ...form,
                  exercise_id: e.target.value || null,
                  metric: selected
                    ? fields[selected.tracking_mode][0]
                    : "weight_kg",
                });
              }}
            >
              <option value="">
                {t("Measurements")} / {t("Sessions")}
              </option>
              {data?.items.map((e) => (
                <option key={e.id} value={e.id}>
                  {locale === "he" ? e.name_he || e.name : e.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Metric">
            <select
              value={form.metric}
              onChange={(e) => setForm({ ...form, metric: e.target.value })}
            >
              {options.map((k) => (
                <option key={k} value={k}>
                  {t(k)} ({units[k]})
                </option>
              ))}
            </select>
          </Field>
          <Field label="Direction">
            <select
              value={form.direction}
              onChange={(e) => setForm({ ...form, direction: e.target.value })}
            >
              <option value="increase">{t("Increase")}</option>
              <option value="decrease">{t("Decrease")}</option>
            </select>
          </Field>
          {["baseline_value", "target_value"].map((k, i) => (
            <Field key={k} label={i ? "Target" : "Baseline"}>
              <input
                type="number"
                min="0"
                step="0.1"
                required
                value={form[k]}
                onChange={(e) => setForm({ ...form, [k]: e.target.value })}
              />
            </Field>
          ))}
          {["start_date", "target_date"].map((k, i) => (
            <Field key={k} label={i ? "Deadline" : "Start"}>
              <input
                type="date"
                required={!i}
                value={form[k] || ""}
                onChange={(e) => setForm({ ...form, [k]: e.target.value })}
              />
            </Field>
          ))}
        </div>
        <ErrorBox error={error} />
        <button className="primary">{t("Save")}</button>
      </form>
    </Modal>
  );
}
export function Progress({ locale }: { locale: string }) {
  const t = useT();
  const { data: catalog } = useLoad<Page<Exercise>>("/exercises?limit=100");
  const [exerciseId, setExerciseId] = useState(""),
    [metric, setMetric] = useState("external_load_kg"),
    [days, setDays] = useState(30);
  const [offset, setOffset] = useState(0),
    [monthlyItems, setMonthlyItems] = useState<any[]>([]);
  const [bodyMetric, setBodyMetric] = useState("weight_kg");
  const { data: bodyMonths } = useLoad<Page<any>>(
    "/analytics/monthly?scope=body&metric=" + bodyMetric + "&limit=100",
  );
  const selected = exerciseId || catalog?.items[0]?.id || "";
  const exercise = catalog?.items.find((e) => e.id === selected);
  const { data, error } = useLoad<any>(
    `/analytics/progress?exercise_id=${selected || "00000000-0000-4000-8000-000000000000"}&metric=${metric}&days=${days}`,
  );
  const { data: monthly } = useLoad<Page<any>>(
    "/analytics/monthly?offset=" + offset,
  );
  const { data: muscles } = useLoad<any[]>("/analytics/muscles?days=" + days);
  const { data: adherence } = useLoad<any>("/analytics/adherence?days=" + days);
  useEffect(() => {
    if (monthly)
      setMonthlyItems((old) =>
        offset ? [...old, ...monthly.items] : monthly.items,
      );
  }, [monthly, offset]);
  const mode = exercise?.tracking_mode || "WEIGHT_REPS";
  const options = [
    ...fields[mode],
    ...(["WEIGHT_REPS", "ADDED_WEIGHT_REPS"].includes(mode)
      ? ["volume_kg", "estimated_1rm_kg"]
      : []),
    ...(mode === "DISTANCE_TIME" ? ["pace_min_km"] : []),
  ];
  return (
    <>
      <Heading title="Progress" />
      <section className="card">
        <div className="filters">
          <select
            aria-label={t("Select exercise")}
            value={selected}
            onChange={(e) => {
              setExerciseId(e.target.value);
              const entry = catalog?.items.find((x) => x.id === e.target.value);
              if (entry) setMetric(fields[entry.tracking_mode][0]);
            }}
          >
            {catalog?.items.map((e) => (
              <option value={e.id} key={e.id}>
                {locale === "he" ? e.name_he || e.name : e.name}
              </option>
            ))}
          </select>
          <select
            aria-label={t("Metric")}
            value={metric}
            onChange={(e) => setMetric(e.target.value)}
          >
            {options.map((k) => (
              <option value={k} key={k}>
                {t(k)}
              </option>
            ))}
          </select>
          <select
            aria-label={t("Date")}
            value={days}
            onChange={(e) => setDays(+e.target.value)}
          >
            {[7, 30, 60, 90].map((d) => (
              <option key={d} value={d}>
                {t("Last " + d + " days")}
              </option>
            ))}
          </select>
        </div>
        <ErrorBox error={selected ? error : ""} />
        <Chart points={data?.points || []} unit={data?.unit || units[metric]} />
        <details>
          <summary>{t("Earlier period")}</summary>
          <Chart points={data?.previous_points || []} unit={data?.unit} />
        </details>
        <p className="muted">
          {data?.coverage?.from} — {data?.coverage?.to} · {t("Working sets")}
        </p>
      </section>
      <div className="dashboard-grid">
        <section className="card">
          <h2>{t("Plan adherence")}</h2>
          <strong className="big-number">
            {adherence?.percentage != null
              ? Math.round(adherence.percentage) + "%"
              : "—"}
          </strong>
          <p>
            {adherence?.completed ?? 0} / {adherence?.expected ?? "—"}{" "}
            {t("Sessions")}
          </p>
        </section>
        <section className="card">
          <h2>{t("Muscle distribution")}</h2>
          {muscles?.length ? (
            muscles.map((m) => (
              <div className="muscle-row" key={m.muscle}>
                <span>{t(m.muscle)}</span>
                <div className="progress-track">
                  <div
                    style={{
                      width: `${(m.sets / Math.max(...muscles.map((x) => x.sets))) * 100}%`,
                    }}
                  />
                </div>
                <b>{m.sets}</b>
              </div>
            ))
          ) : (
            <Empty>{t("No data in this period")}</Empty>
          )}
        </section>
      </div>
      <section className="card">
        <div className="section-title">
          <h2>
            {t("Measurements")} · {t("Monthly archive")}
          </h2>
          <select
            aria-label={t("Metric")}
            value={bodyMetric}
            onChange={(e) => setBodyMetric(e.target.value)}
          >
            {bodyFields.map((k) => (
              <option key={k} value={k}>
                {t(k)}
              </option>
            ))}
          </select>
        </div>
        <Chart
          unit={units[bodyMetric]}
          points={[...(bodyMonths?.items || [])]
            .reverse()
            .map((r) => ({ date: r.month, value: Number(r.average) }))}
        />
      </section>
      <section className="card">
        <h2>{t("Monthly archive")}</h2>
        <p className="muted">
          {t(
            "Detailed workouts and measurements are retained for 90 calendar days. Monthly summaries remain indefinitely. Expired detail cannot be recovered from summaries.",
          )}
        </p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t("Date")}</th>
                <th>{t("Metric")}</th>
                <th>{t("Current")}</th>
                <th>{t("History")}</th>
              </tr>
            </thead>
            <tbody>
              {monthlyItems
                .filter((r) => r.scope === "training" || r.scope === "body")
                .map((r, i) => (
                  <tr key={i}>
                    <td>{r.month}</td>
                    <td>
                      {t(r.metric)} {r.scope === "body" ? "(avg)" : ""}
                    </td>
                    <td>
                      {Number(r.scope === "body" ? r.average : r.total).toFixed(
                        1,
                      )}{" "}
                      {units[r.metric] || ""}
                    </td>
                    <td>
                      <span className="badge">{t(r.coverage)}</span>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {monthly?.next_offset != null && (
          <button onClick={() => setOffset(monthly.next_offset!)}>
            {t("Load more")}
          </button>
        )}
      </section>
    </>
  );
}
