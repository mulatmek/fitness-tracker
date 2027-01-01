
CREATE TABLE fitness.profiles (
	display_name VARCHAR(100) NOT NULL,
	language VARCHAR(2) NOT NULL,
	theme VARCHAR(10) NOT NULL,
	timezone VARCHAR(100) NOT NULL,
	onboarding_completed BOOLEAN NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT singleton_profile CHECK (id = '00000000-0000-4000-8000-000000000001')
)

;

CREATE TABLE fitness.retention_runs (
	cutoff DATE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	counts JSONB NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id)
)

;

CREATE TABLE fitness.archive (
	month DATE NOT NULL,
	scope VARCHAR(200) NOT NULL,
	metric VARCHAR(60) NOT NULL,
	count INTEGER NOT NULL,
	total NUMERIC(20, 5) NOT NULL,
	minimum NUMERIC(20, 5) NOT NULL,
	maximum NUMERIC(20, 5) NOT NULL,
	first_value NUMERIC(20, 5) NOT NULL,
	last_value NUMERIC(20, 5) NOT NULL,
	first_at TIMESTAMP WITH TIME ZONE NOT NULL,
	last_at TIMESTAMP WITH TIME ZONE NOT NULL,
	best_at TIMESTAMP WITH TIME ZONE NOT NULL,
	minimum_at TIMESTAMP WITH TIME ZONE NOT NULL,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (owner_id, month, scope, metric),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_archive_owner_id ON fitness.archive (owner_id);

CREATE TABLE fitness.exercises (
	owner_id UUID,
	name VARCHAR(120) NOT NULL,
	name_he VARCHAR(120) NOT NULL,
	muscle VARCHAR(50) NOT NULL,
	secondary_muscles JSONB NOT NULL,
	equipment VARCHAR(50) NOT NULL,
	tracking_mode VARCHAR(30) NOT NULL,
	instructions TEXT NOT NULL,
	notes TEXT NOT NULL,
	video_url TEXT,
	increment_kg NUMERIC(8, 2) NOT NULL,
	archived BOOLEAN NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_exercises_owner_id ON fitness.exercises (owner_id);
CREATE INDEX ix_fitness_exercises_archived ON fitness.exercises (archived);

CREATE TABLE fitness.frequency_targets (
	program_key UUID NOT NULL,
	weekly_target INTEGER NOT NULL,
	start_date DATE NOT NULL,
	end_date DATE,
	archived_through DATE,
	timezone VARCHAR(100) NOT NULL,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	CHECK (weekly_target BETWEEN 1 AND 21),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_frequency_targets_owner_id ON fitness.frequency_targets (owner_id);
CREATE INDEX ix_fitness_frequency_targets_program_key ON fitness.frequency_targets (program_key);
CREATE UNIQUE INDEX one_open_frequency_target ON fitness.frequency_targets (owner_id) WHERE end_date IS NULL;

CREATE TABLE fitness.measurements (
	measured_at TIMESTAMP WITH TIME ZONE NOT NULL,
	activity_date DATE NOT NULL,
	timezone_snapshot VARCHAR(100) NOT NULL,
	weight_kg NUMERIC(8, 3),
	body_fat_pct NUMERIC(6, 3),
	waist_cm NUMERIC(8, 3),
	chest_cm NUMERIC(8, 3),
	left_arm_cm NUMERIC(8, 3),
	right_arm_cm NUMERIC(8, 3),
	left_leg_cm NUMERIC(8, 3),
	right_leg_cm NUMERIC(8, 3),
	notes TEXT NOT NULL,
	version INTEGER NOT NULL,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_measurements_owner_id ON fitness.measurements (owner_id);
CREATE INDEX ix_fitness_measurements_activity_date ON fitness.measurements (activity_date);

CREATE TABLE fitness.operations (
	resource_id UUID NOT NULL,
	request_id UUID NOT NULL,
	payload JSONB NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (resource_id, request_id),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_operations_owner_id ON fitness.operations (owner_id);
CREATE INDEX ix_fitness_operations_resource_id ON fitness.operations (resource_id);

CREATE TABLE fitness.plan_slots (
	template_key UUID NOT NULL,
	program_key UUID NOT NULL,
	due_date DATE NOT NULL,
	timezone VARCHAR(100) NOT NULL,
	name VARCHAR(120) NOT NULL,
	fulfilled_by UUID,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (template_key, due_date),
	UNIQUE (fulfilled_by),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_plan_slots_owner_id ON fitness.plan_slots (owner_id);
CREATE INDEX ix_fitness_plan_slots_due_date ON fitness.plan_slots (due_date);
CREATE INDEX ix_fitness_plan_slots_program_key ON fitness.plan_slots (program_key);
CREATE INDEX ix_fitness_plan_slots_template_key ON fitness.plan_slots (template_key);

CREATE TABLE fitness.programs (
	name VARCHAR(120) NOT NULL,
	mode VARCHAR(10) NOT NULL,
	active BOOLEAN NOT NULL,
	archived BOOLEAN NOT NULL,
	rotation_cursor INTEGER NOT NULL,
	weekly_target INTEGER,
	version INTEGER NOT NULL,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_programs_owner_id ON fitness.programs (owner_id);
CREATE UNIQUE INDEX one_active_program ON fitness.programs (owner_id) WHERE active AND NOT archived;

CREATE TABLE fitness.goals (
	name VARCHAR(120) NOT NULL,
	exercise_id UUID,
	metric VARCHAR(40) NOT NULL,
	direction VARCHAR(10) NOT NULL,
	baseline_value NUMERIC(14, 4) NOT NULL,
	target_value NUMERIC(14, 4) NOT NULL,
	unit VARCHAR(20) NOT NULL,
	start_date DATE NOT NULL,
	target_date DATE,
	state VARCHAR(10) NOT NULL,
	achieved_at TIMESTAMP WITH TIME ZONE,
	version INTEGER NOT NULL,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(exercise_id) REFERENCES fitness.exercises (id),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_goals_owner_id ON fitness.goals (owner_id);

CREATE TABLE fitness.templates (
	program_id UUID NOT NULL,
	name VARCHAR(120) NOT NULL,
	position INTEGER NOT NULL,
	effective_from DATE NOT NULL,
	weekdays JSONB NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(program_id) REFERENCES fitness.programs (id)
)

;
CREATE INDEX ix_fitness_templates_program_id ON fitness.templates (program_id);

CREATE TABLE fitness.workouts (
	client_request_id UUID NOT NULL,
	source_program_id UUID,
	source_template_id UUID,
	name VARCHAR(120) NOT NULL,
	state VARCHAR(12) NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE NOT NULL,
	finished_at TIMESTAMP WITH TIME ZONE,
	active_since TIMESTAMP WITH TIME ZONE,
	active_duration_sec INTEGER NOT NULL,
	activity_date DATE NOT NULL,
	timezone_snapshot VARCHAR(100) NOT NULL,
	notes TEXT NOT NULL,
	version INTEGER NOT NULL,
	owner_id UUID NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	CHECK (state IN ('ACTIVE','PAUSED','COMPLETED','PARTIAL')),
	UNIQUE (client_request_id),
	FOREIGN KEY(source_program_id) REFERENCES fitness.programs (id),
	FOREIGN KEY(owner_id) REFERENCES fitness.profiles (id)
)

;
CREATE INDEX ix_fitness_workouts_activity_date ON fitness.workouts (activity_date);
CREATE UNIQUE INDEX one_resumable_workout ON fitness.workouts (owner_id) WHERE state IN ('ACTIVE','PAUSED');
CREATE INDEX ix_fitness_workouts_owner_id ON fitness.workouts (owner_id);
CREATE INDEX workouts_owner_date ON fitness.workouts (owner_id, activity_date);

CREATE TABLE fitness.session_exercises (
	session_id UUID NOT NULL,
	exercise_id UUID NOT NULL,
	name VARCHAR(120) NOT NULL,
	name_he VARCHAR(120) NOT NULL,
	tracking_mode VARCHAR(30) NOT NULL,
	muscle VARCHAR(50) NOT NULL,
	position INTEGER NOT NULL,
	group_id VARCHAR(50),
	notes TEXT NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(session_id) REFERENCES fitness.workouts (id),
	FOREIGN KEY(exercise_id) REFERENCES fitness.exercises (id)
)

;
CREATE INDEX ix_fitness_session_exercises_exercise_id ON fitness.session_exercises (exercise_id);
CREATE INDEX ix_fitness_session_exercises_session_id ON fitness.session_exercises (session_id);

CREATE TABLE fitness.template_exercises (
	template_id UUID NOT NULL,
	exercise_id UUID NOT NULL,
	position INTEGER NOT NULL,
	rest_sec INTEGER NOT NULL,
	group_id VARCHAR(50),
	notes TEXT NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(template_id) REFERENCES fitness.templates (id),
	FOREIGN KEY(exercise_id) REFERENCES fitness.exercises (id)
)

;
CREATE INDEX ix_fitness_template_exercises_template_id ON fitness.template_exercises (template_id);

CREATE TABLE fitness.template_sets (
	template_exercise_id UUID NOT NULL,
	position INTEGER NOT NULL,
	targets JSONB NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(template_exercise_id) REFERENCES fitness.template_exercises (id)
)

;
CREATE INDEX ix_fitness_template_sets_template_exercise_id ON fitness.template_sets (template_exercise_id);

CREATE TABLE fitness.workout_sets (
	session_exercise_id UUID NOT NULL,
	position INTEGER NOT NULL,
	set_type VARCHAR(10) NOT NULL,
	group_id VARCHAR(50),
	drop_stage INTEGER,
	completed BOOLEAN NOT NULL,
	completed_at TIMESTAMP WITH TIME ZONE,
	external_load_kg NUMERIC(10, 3),
	added_load_kg NUMERIC(10, 3),
	assistance_kg NUMERIC(10, 3),
	reps INTEGER,
	duration_sec INTEGER,
	distance_km NUMERIC(10, 3),
	rest_sec INTEGER,
	rpe NUMERIC(4, 1),
	rir INTEGER,
	notes TEXT NOT NULL,
	planned_targets JSONB NOT NULL,
	previous JSONB NOT NULL,
	version INTEGER NOT NULL,
	id UUID NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (session_exercise_id, position) DEFERRABLE INITIALLY DEFERRED,
	CHECK (reps IS NULL OR reps >= 0),
	CHECK (duration_sec IS NULL OR duration_sec >= 0),
	CHECK (external_load_kg IS NULL OR external_load_kg >= 0),
	CHECK (added_load_kg IS NULL OR added_load_kg >= 0),
	CHECK (assistance_kg IS NULL OR assistance_kg >= 0),
	CHECK (distance_km IS NULL OR distance_km > 0),
	FOREIGN KEY(session_exercise_id) REFERENCES fitness.session_exercises (id)
)

;
CREATE INDEX ix_fitness_workout_sets_session_exercise_id ON fitness.workout_sets (session_exercise_id);
