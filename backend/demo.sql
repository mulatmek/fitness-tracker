-- Run once as an operator on a fresh, isolated demo project.
BEGIN;
CREATE SCHEMA fitness_demo;
REVOKE ALL ON SCHEMA fitness_demo FROM PUBLIC;
CREATE TABLE fitness_demo.samples (
  days_ago smallint CHECK (days_ago BETWEEN 0 AND 27),
  session_name text NOT NULL,
  exercise text NOT NULL,
  sets smallint NOT NULL CHECK (sets > 0),
  reps smallint NOT NULL CHECK (reps > 0),
  kg smallint NOT NULL CHECK (kg > 0),
  PRIMARY KEY (days_ago, exercise)
);
INSERT INTO fitness_demo.samples
SELECT week * 7 + age, session_name, exercise, 3, reps, base_kg - 2 * week
FROM generate_series(0, 3) AS weeks(week)
CROSS JOIN (VALUES
  (1, 'Upper body', 'Bench press', 8, 60),
  (1, 'Upper body', 'Barbell row', 10, 48),
  (3, 'Lower body', 'Back squat', 8, 80),
  (3, 'Lower body', 'Romanian deadlift', 10, 64),
  (5, 'Full body', 'Front squat', 8, 56),
  (5, 'Full body', 'Overhead press', 8, 34)
) AS plan(age, session_name, exercise, reps, base_kg);
CREATE ROLE fitness_demo_reader LOGIN NOINHERIT;
ALTER ROLE fitness_demo_reader SET default_transaction_read_only = on;
GRANT USAGE ON SCHEMA fitness_demo TO fitness_demo_reader;
GRANT SELECT ON fitness_demo.samples TO fitness_demo_reader;
COMMIT;
