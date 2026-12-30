import { useState } from "react";
import { Activity, ChevronDown } from "lucide-react";
import { Chart, ErrorBox, useLoad } from "./components";

type Session = {
  date: string;
  name: string;
  volume: number;
  exercises: { name: string; sets: number; reps: number; kg: number }[];
};

const formatDate = new Intl.DateTimeFormat("en", {
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});

export function Demo() {
  const { data, error, loading } = useLoad<{ today: string; items: Session[] }>(
    "/workouts",
  );
  const [days, setDays] = useState(28);
  if (loading) return <div className="splash">Loading sample workouts…</div>;
  if (!data)
    return (
      <div className="splash">
        <ErrorBox error={error || "Demo unavailable"} />
        <button onClick={() => window.location.reload()}>Retry</button>
      </div>
    );
  const cutoff = Date.parse(data.today) - (days - 1) * 86400000;
  const sessions = data.items.filter((item) => Date.parse(item.date) >= cutoff);
  const points = sessions
    .map((item) => ({
      date: formatDate.format(Date.parse(item.date)),
      value: item.volume,
    }))
    .reverse();
  const volume = sessions.reduce((sum, item) => sum + item.volume, 0);
  return (
    <main className="demo">
      <div className="demo-brand">
        <Activity aria-hidden /> Forma <span>Read-only demo</span>
      </div>
      <div className="page-heading">
        <div>
          <h1>Training overview</h1>
          <p>
            Explore fictional workouts and progress. All records are read-only.
          </p>
        </div>
      </div>
      <section className="card">
        <div className="section-title">
          <h2>Training volume</h2>
          <select
            aria-label="Time period"
            value={days}
            onChange={(event) => setDays(Number(event.target.value))}
          >
            {[7, 14, 28].map((n) => (
              <option key={n} value={n}>
                Last {n} days
              </option>
            ))}
          </select>
        </div>
        <strong className="demo-total">{volume.toLocaleString("en")} kg</strong>
        <p>
          {sessions.length} {sessions.length === 1 ? "workout" : "workouts"} ·
          Weight × reps across all sets
        </p>
        <Chart points={points} unit="kg" />
      </section>
      <h2>Workout history</h2>
      {sessions.map((session, index) => (
        <details key={session.date} open={index === 0} className="card">
          <summary>
            <div>
              <p className="eyebrow">
                <time dateTime={session.date}>
                  {formatDate.format(Date.parse(session.date))}
                </time>
              </p>
              <strong>{session.name}</strong>
            </div>
            <span>{session.volume.toLocaleString("en")} kg</span>
            <ChevronDown aria-hidden size={18} />
          </summary>
          {session.exercises.map((exercise) => (
            <div className="demo-exercise" key={exercise.name}>
              <strong>{exercise.name}</strong>
              <span>
                {exercise.sets} sets × {exercise.reps} reps · {exercise.kg} kg
              </span>
            </div>
          ))}
        </details>
      ))}
    </main>
  );
}
