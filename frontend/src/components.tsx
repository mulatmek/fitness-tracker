import * as Dialog from "@radix-ui/react-dialog";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { X, ArrowUpRight, TimerReset } from "lucide-react";
import { api } from "./api";
import { clock, seconds } from "./domain";
import { useT } from "./i18n";
import type { Exercise, Page } from "./types";
export function useLoad<T>(path: string, revision = 0) {
  const query = useQuery<T, Error>({
    queryKey: [path, revision],
    queryFn: () => api<T>(path),
    placeholderData: keepPreviousData,
  });
  return {
    data: query.data ?? null,
    error: query.error?.message ?? "",
    loading: query.isPending,
  };
}
export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="field">
      <span>{useT()(label)}</span>
      {children}
    </label>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
export function ErrorBox({ error }: { error: string }) {
  return error ? (
    <div role="alert" className="error">
      {error}
    </div>
  ) : null;
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const t = useT();
  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open) close();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay" />
        <Dialog.Content className="dialog-content" aria-describedby={undefined}>
          <div className="modal-head">
            <Dialog.Title>{t(title)}</Dialog.Title>
            <Dialog.Close asChild>
              <button aria-label={t("Close")} className="icon">
                <X size={20} />
              </button>
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Chart({
  points,
  unit = "",
}: {
  points: { date: string; value: number }[];
  unit?: string;
}) {
  const t = useT();
  if (!points.length) return <Empty>{t("No data in this period")}</Empty>;
  const data = points.map((p) => ({ ...p, value: Number(p.value) }));
  return (
    <div className="chart">
      <div
        style={{ height: 220, width: "100%", minWidth: 0 }}
        role="img"
        aria-label={`${t("Progress")} (${unit})`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={data}
            margin={{ top: 15, right: 15, left: 0, bottom: 0 }}
          >
            <CartesianGrid stroke="var(--line)" vertical={false} />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 10, fill: "var(--muted)" }}
              minTickGap={45}
            />
            <YAxis
              width={40}
              tick={{ fontSize: 10, fill: "var(--muted)" }}
              domain={["auto", "auto"]}
            />
            <Tooltip
              contentStyle={{
                background: "var(--surface)",
                borderColor: "var(--line)",
                borderRadius: 8,
              }}
            />
            <Area
              type="linear"
              dataKey="value"
              stroke="var(--accent)"
              fill="var(--accent)"
              fillOpacity={0.12}
              strokeWidth={2}
              isAnimationActive={false}
              connectNulls={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <details>
        <summary>{t("History")}</summary>
        <table>
          <thead>
            <tr>
              <th>{t("Date")}</th>
              <th>{t("Metric")}</th>
            </tr>
          </thead>
          <tbody>
            {data.map((p, i) => (
              <tr key={i}>
                <td>{p.date}</td>
                <td>
                  {p.value.toFixed(2)} {unit}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}
export function ExercisePicker({
  choose,
  close,
  locale,
}: {
  choose: (e: Exercise) => void;
  close: () => void;
  locale: string;
}) {
  const [q, setQ] = useState("");
  const { data, error } = useLoad<Page<Exercise>>(
    "/exercises?limit=100&q=" + encodeURIComponent(q),
  );
  const t = useT();
  return (
    <Modal title="Select exercise" close={close}>
      <input
        autoFocus
        aria-label={t("Search exercises")}
        placeholder={t("Search exercises")}
        value={q}
        onChange={(e) => setQ(e.target.value)}
      />
      <ErrorBox error={error} />
      <div className="picker">
        {data?.items.map((e) => (
          <button key={e.id} className="picker-row" onClick={() => choose(e)}>
            <span>
              <b>{locale === "he" ? e.name_he || e.name : e.name}</b>
              <small>
                {t(e.muscle)} · {t(e.tracking_mode)}
              </small>
            </span>
            <ArrowUpRight size={18} />
          </button>
        ))}
      </div>
    </Modal>
  );
}
export function SessionClock({
  active,
  since,
}: {
  active: number;
  since: string | null;
}) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return <span className="digits">{clock(seconds(active, since, now))}</span>;
}
export function RestTimer() {
  const t = useT();
  const [duration, setDuration] = useState(90),
    [base, setBase] = useState(90),
    [deadline, setDeadline] = useState<number | null>(null),
    [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(timer);
  }, []);
  const remaining = deadline
    ? Math.max(0, Math.ceil((deadline - now) / 1000))
    : base;
  return (
    <div className="rest">
      <div>
        <TimerReset size={19} />
        <b>{t("Rest timer")}</b>
        <small>{t("No automatic timer")}</small>
      </div>
      <strong className="digits" aria-live="off">
        {clock(remaining)}
      </strong>
      <input
        aria-label={t("Rest (sec)")}
        type="number"
        min="1"
        max="3600"
        value={duration}
        onChange={(e) => {
          setDuration(+e.target.value);
          setBase(+e.target.value);
          setDeadline(null);
        }}
      />
      {deadline ? (
        <button
          onClick={() => {
            setBase(remaining);
            setDeadline(null);
          }}
        >
          {t("Pause")}
        </button>
      ) : (
        <button onClick={() => setDeadline(Date.now() + base * 1000)}>
          {t("Start")}
        </button>
      )}
      <button
        onClick={() => {
          setDeadline(null);
          setBase(duration);
        }}
      >
        {t("Reset")}
      </button>
      <button
        onClick={() => {
          setDeadline(null);
          setBase(0);
        }}
      >
        {t("Skip")}
      </button>
    </div>
  );
}
