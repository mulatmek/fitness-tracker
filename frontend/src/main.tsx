import { Demo } from "./demo";
import { BrowserRouter, useLocation, useNavigate } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "./query";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowUpRight,
  ChartNoAxesCombined,
  Check,
  ChevronRight,
  Dumbbell,
  Flame,
  History,
  House,
  Library,
  Menu,
  Plus,
  Settings as Gear,
  Target,
  Weight,
  X,
} from "lucide-react";
import { api, downloadJson } from "./api";
import { Chart, Empty, ErrorBox, Field, useLoad } from "./components";
import { LocaleContext, useT } from "./i18n";
import type { Profile, Workout } from "./types";
import { ExerciseLibrary, Programs } from "./programs";
import { WorkoutScreen, HistoryScreen } from "./workouts";
import { Goals, Measurements, Progress } from "./progress";
import "./style.css";
const routes = [
  ["", "Overview", House],
  ["programs", "Programs", Dumbbell],
  ["exercises", "Exercises", Library],
  ["progress", "Progress", ChartNoAxesCombined],
  ["history", "History", History],
  ["measurements", "Measurements", Weight],
  ["goals", "Goals", Target],
  ["settings", "Settings", Gear],
] as const;
function App() {
  const [revision, setRevision] = useState(0),
    [mobile, setMobile] = useState(false);
  const path = useLocation().pathname.slice(1);
  const routerNavigate = useNavigate();
  const {
    data: profile,
    error,
    loading,
  } = useLoad<Profile & { demo?: boolean }>("/profile", revision);
  const refresh = () => setRevision((x) => x + 1);
  function navigate(to: string) {
    if (
      document.querySelector("[data-unsaved=true]") &&
      !confirm("Unsaved changes. Leave this page?")
    )
      return;
    routerNavigate("/" + to);
    setMobile(false);
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    if (profile) {
      document.documentElement.lang = profile.language;
      document.documentElement.dir = profile.language === "he" ? "rtl" : "ltr";
      document.documentElement.dataset.theme = profile.theme;
    }
  }, [profile]);
  if (loading && !profile)
    return (
      <div className="splash">
        <div className="brandmark">
          <Activity />
        </div>
        <h1>Forma</h1>
        <p>Loading your workspace…</p>
      </div>
    );
  if (profile?.demo) return <Demo />;
  if (!profile)
    return (
      <div className="splash">
        <h1>Connection unavailable</h1>
        <p>
          Check the backend and database, then retry. Cold starts may take a
          minute.
        </p>
        <ErrorBox error={error} />
        <button className="primary" onClick={refresh}>
          Retry
        </button>
      </div>
    );
  return (
    <LocaleContext.Provider value={profile.language}>
      {!profile.onboarding_completed ? (
        <Onboarding profile={profile} refresh={refresh} />
      ) : (
        <div className="shell">
          <aside className={mobile ? "open" : ""}>
            <a
              href="/"
              className="brand"
              onClick={(e) => {
                e.preventDefault();
                navigate("");
              }}
            >
              <span className="brandmark">
                <Activity size={24} />
              </span>
              forma<span className="brand-dot">.</span>
            </a>
            <small className="nav-label">
              {profile.language === "he"
                ? "סביבת האימון שלך"
                : "YOUR TRAINING SPACE"}
            </small>
            <nav>
              {routes.map(([url, label, Icon]) => (
                <Nav
                  key={url}
                  url={url}
                  label={label}
                  Icon={Icon}
                  current={path}
                  go={navigate}
                />
              ))}
            </nav>
            <div className="sidebar-foot">
              <span className="avatar">
                {profile.display_name.slice(0, 1).toUpperCase()}
              </span>
              <div>
                <b>{profile.display_name}</b>
                <small>
                  {profile.language === "he"
                    ? "ממשיכים להתקדם"
                    : "Keep showing up"}
                </small>
              </div>
              <button
                className="icon mobile-only"
                aria-label="Close"
                onClick={() => setMobile(false)}
              >
                <X />
              </button>
            </div>
          </aside>
          <div className="workspace">
            <header className="topbar">
              <button
                className="icon mobile-only"
                aria-label="Menu"
                onClick={() => setMobile(true)}
              >
                <Menu />
              </button>
              <span>
                <Dumbbell size={15} />
                <Translated text="Local personal tracker · No login" />
              </span>
              <span className="today">
                {new Intl.DateTimeFormat(profile.language, {
                  weekday: "long",
                  month: "short",
                  day: "numeric",
                  timeZone: profile.timezone,
                }).format(new Date())}
                <span className="status-dot" />
              </span>
            </header>
            <main key={path}>
              {path.startsWith("workout/") ? (
                <WorkoutScreen
                  id={path.split("/")[1]}
                  profile={profile}
                  go={navigate}
                />
              ) : path === "programs" ? (
                <Programs locale={profile.language} go={navigate} />
              ) : path === "exercises" ? (
                <ExerciseLibrary locale={profile.language} />
              ) : path === "progress" ? (
                <Progress locale={profile.language} />
              ) : path === "history" ? (
                <HistoryScreen go={navigate} />
              ) : path === "measurements" ? (
                <Measurements />
              ) : path === "goals" ? (
                <Goals locale={profile.language} />
              ) : path === "settings" ? (
                <Settings profile={profile} refresh={refresh} />
              ) : (
                <Dashboard profile={profile} go={navigate} />
              )}
            </main>
            <footer>
              FORMA <span>·</span>{" "}
              <Translated text="Your work. Your progress." />
            </footer>
          </div>
        </div>
      )}
    </LocaleContext.Provider>
  );
}
function Translated({ text }: { text: string }) {
  return <>{useT()(text)}</>;
}
function Nav({
  url,
  label,
  Icon,
  current,
  go,
}: {
  url: string;
  label: string;
  Icon: typeof House;
  current: string;
  go: (p: string) => void;
}) {
  const t = useT();
  return (
    <a
      href={"/" + url}
      className={current === url ? "selected" : ""}
      onClick={(e) => {
        e.preventDefault();
        go(url);
      }}
    >
      <Icon size={19} />
      <span>{t(label)}</span>
      {current === url && <span className="nav-dot" />}
    </a>
  );
}
export function Heading({
  title,
  sub,
  action,
}: {
  title: string;
  sub?: string;
  action?: React.ReactNode;
}) {
  const t = useT();
  return (
    <div className="page-heading">
      <div>
        <p className="eyebrow">{t("Your work. Your progress.")}</p>
        <h1>{t(title)}</h1>
        {sub && <p>{t(sub)}</p>}
      </div>
      {action}
    </div>
  );
}
function Onboarding({
  profile,
  refresh,
}: {
  profile: Profile;
  refresh: () => void;
}) {
  const t = useT();
  const [form, setForm] = useState(profile),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  return (
    <div className="onboarding">
      <div className="intro">
        <span className="brandmark">
          <Activity />
        </span>
        <p className="eyebrow">FORMA / 01</p>
        <h1>{t("Make room for progress.")}</h1>
        <p>{t("A simple space for your training, one set at a time.")}</p>
        <div className="intro-art">
          <Dumbbell size={100} strokeWidth={1} />
          <div />
          <div />
        </div>
      </div>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          try {
            await api("/onboarding/complete", "POST", {
              display_name: form.display_name,
              timezone: form.timezone,
              language: form.language,
              theme: form.theme,
            });
            refresh();
          } catch (e) {
            setError((e as Error).message);
            setBusy(false);
          }
        }}
      >
        <h2>{t("Welcome to Forma")}</h2>
        <p>{t("You can add measurements, goals and a program after setup.")}</p>
        <Preferences form={form} setForm={setForm} />
        <ErrorBox error={error} />
        <button disabled={busy} className="primary">
          {t("Let’s begin")} <ArrowUpRight size={18} />
        </button>
      </form>
    </div>
  );
}
function Preferences({
  form,
  setForm,
}: {
  form: Profile;
  setForm: (p: Profile) => void;
}) {
  const t = useT();
  return (
    <div className="form-grid">
      <Field label="Display name">
        <input
          required
          maxLength={100}
          value={form.display_name}
          onChange={(e) => setForm({ ...form, display_name: e.target.value })}
        />
      </Field>
      <Field label="Timezone">
        <input
          required
          value={form.timezone}
          onChange={(e) => setForm({ ...form, timezone: e.target.value })}
          list="zones"
        />
        <datalist id="zones">
          {["Asia/Jerusalem", "UTC", "Europe/London", "America/New_York"].map(
            (z) => (
              <option key={z}>{z}</option>
            ),
          )}
        </datalist>
      </Field>
      <Field label="Language">
        <select
          value={form.language}
          onChange={(e) =>
            setForm({ ...form, language: e.target.value as "en" | "he" })
          }
        >
          <option value="en">English</option>
          <option value="he">עברית</option>
        </select>
      </Field>
      <Field label="Theme">
        <select
          value={form.theme}
          onChange={(e) =>
            setForm({ ...form, theme: e.target.value as "dark" | "light" })
          }
        >
          <option value="dark">{t("Dark")}</option>
          <option value="light">{t("Light")}</option>
        </select>
      </Field>
    </div>
  );
}
function Dashboard({
  profile,
  go,
}: {
  profile: Profile;
  go: (p: string) => void;
}) {
  const t = useT();
  const { data, error } = useLoad<any>("/analytics/dashboard");
  const { data: active } = useLoad<Workout>("/workouts/active");
  const { data: monthly } = useLoad<any>(
    "/analytics/monthly?scope=training&metric=duration_sec&limit=100",
  );
  const [starting, setStarting] = useState(false),
    [failure, setFailure] = useState("");
  async function start(template?: string) {
    setStarting(true);
    try {
      const w = await api<Workout>("/workouts", "POST", {
        client_request_id: crypto.randomUUID(),
        mode: template ? "TEMPLATE" : "FREE",
        ...(template ? { template_id: template } : {}),
      });
      go("workout/" + w.id);
    } catch (e) {
      setFailure((e as Error).message);
      setStarting(false);
    }
  }
  const week = data?.week || {};
  const sessions =
    Number(week.completed_sessions || 0) + Number(week.partial_sessions || 0);
  const cards = [
    ["Sessions", sessions, Dumbbell],
    ["Active minutes", Math.round(Number(week.duration_sec || 0) / 60), Flame],
    [
      "Plan adherence",
      data?.adherence?.percentage != null
        ? Math.round(data.adherence.percentage) + "%"
        : "—",
      Check,
    ],
    [
      "Latest weight",
      data?.latest_measurement?.weight_kg
        ? data.latest_measurement.weight_kg + " kg"
        : "—",
      Weight,
    ],
  ] as const;
  const chart = [...(monthly?.items || [])]
    .reverse()
    .filter((r: any) => r.scope === "training" && r.metric === "duration_sec")
    .map((r: any) => ({ date: r.month, value: Number(r.total) / 60 }));
  return (
    <>
      <Heading
        title="Build a little stronger."
        sub={
          profile.language === "he"
            ? `שלום, ${profile.display_name}`
            : `Welcome back, ${profile.display_name}`
        }
        action={
          <button
            className="primary"
            disabled={starting}
            onClick={() => (active ? go("workout/" + active.id) : start())}
          >
            <Plus size={18} />
            {t(active ? "Resume workout" : "Start workout")}
          </button>
        }
      />
      <ErrorBox error={error || failure} />
      <div className="section-title">
        <h2>{t("This week")}</h2>
        <span className="badge">
          7 {profile.language === "he" ? "ימים" : "DAYS"}
        </span>
      </div>
      <div className="stats">
        {cards.map(([label, value, Icon]) => (
          <article className="stat" key={label}>
            <div>
              <span>{t(label)}</span>
              <Icon size={18} />
            </div>
            <strong>{value}</strong>
            <small>{t("This week")}</small>
          </article>
        ))}
      </div>
      <div className="dashboard-grid">
        <section className="card next-card">
          <div className="section-title">
            <span className="eyebrow">{t("Next up")}</span>
            <Dumbbell />
          </div>
          <div className="abstract-barbell">
            <Dumbbell size={110} strokeWidth={1} />
          </div>
          <h2>
            {active
              ? active.name
              : data?.next_workout?.name || t("No program selected")}
          </h2>
          <p>
            {active
              ? t(active.state)
              : t("Create your first program or start a free workout.")}
          </p>
          <button
            disabled={starting}
            className="primary"
            onClick={() =>
              active
                ? go("workout/" + active.id)
                : data?.next_workout
                  ? start(data.next_workout.template_id)
                  : go("programs")
            }
          >
            {t(
              active
                ? "Resume workout"
                : data?.next_workout
                  ? "Start workout"
                  : "Create program",
            )}
            <ArrowUpRight size={18} />
          </button>
        </section>
        <section className="card">
          <div className="section-title">
            <h2>{t("Progress")}</h2>
            <button className="text-button" onClick={() => go("progress")}>
              {t("Progress")}
              <ArrowUpRight size={16} />
            </button>
          </div>
          <p className="muted">
            {t("Active minutes")} · {t("Monthly archive")}
          </p>
          <Chart points={chart} unit="min" />
        </section>
        <section className="card records">
          <div className="section-title">
            <h2>{t("Personal records")}</h2>
            <Target size={19} />
          </div>
          {data?.records?.length ? (
            data.records.map((r: any, i: number) => (
              <div className="record-row" key={i}>
                <span className="record-icon">
                  <Flame size={18} />
                </span>
                <div>
                  <b>{t(r.metric)}</b>
                  <small>{r.scope.split(":")[2]}</small>
                </div>
                <strong>
                  {Number(r.value).toFixed(1)} <small>{r.unit}</small>
                </strong>
              </div>
            ))
          ) : (
            <Empty>{t("No records yet. Your next workout is a start.")}</Empty>
          )}
        </section>
        <section className="card quick-links">
          {[
            ["programs", "Programs", Dumbbell],
            ["measurements", "Measurements", Weight],
            ["goals", "Goals", Target],
          ].map(([path, label, Icon]: any) => (
            <button key={path} onClick={() => go(path)}>
              <span className="quick-icon">
                <Icon size={22} />
              </span>
              <span>{t(label)}</span>
              <ChevronRight size={18} />
            </button>
          ))}
        </section>
      </div>
    </>
  );
}
function Settings({
  profile,
  refresh,
}: {
  profile: Profile;
  refresh: () => void;
}) {
  const t = useT();
  const [form, setForm] = useState(profile),
    [error, setError] = useState(""),
    [saved, setSaved] = useState(false);
  return (
    <>
      <Heading title="Settings" />
      <section className="card">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await api("/profile", "PATCH", {
                display_name: form.display_name,
                timezone: form.timezone,
                theme: form.theme,
                language: form.language,
              });
              setSaved(true);
              refresh();
            } catch (e) {
              setError((e as Error).message);
            }
          }}
        >
          <Preferences form={form} setForm={setForm} />
          <button className="primary">{t("Save preferences")}</button>
          {saved && <span className="success">{t("Preferences saved")}</span>}
        </form>
      </section>
      <section className="card">
        <h2>{t("Export your data")}</h2>
        <div className="actions">
          <button
            onClick={() => downloadJson().catch((e) => setError(e.message))}
          >
            {t("Download JSON backup")}
          </button>
          {["workouts", "measurements", "monthly", "records", "goals"].map(
            (d) => (
              <a
                className="button"
                key={d}
                href={"/api/v1/exports/csv?dataset=" + d}
                download
              >
                {t("Download CSV")} · {t(d)}
              </a>
            ),
          )}
        </div>
      </section>
      <section className="card">
        <h2>{t("Data retention")}</h2>
        <p>
          {t(
            "Detailed workouts and measurements are retained for 90 calendar days. Monthly summaries remain indefinitely. Expired detail cannot be recovered from summaries.",
          )}
        </p>
        <span className="badge">{t("Retention is disabled")}</span>
      </section>
      <section className="notice">
        <p>
          {t(
            "No login is enabled. Anyone with access to this app can read and change its data. Use real data only on a trusted local device or approved private network.",
          )}
        </p>
      </section>
      <ErrorBox error={error} />
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
