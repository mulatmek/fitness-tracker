CREATE VIEW fitness.facts AS
WITH work AS (
 SELECT w.id AS source_id,w.owner_id,w.activity_date,w.started_at AS occurred_at,
 e.exercise_id,e.tracking_mode,e.muscle,s.*,
 COALESCE(s.external_load_kg,s.added_load_kg) AS load
 FROM fitness.workouts w JOIN fitness.session_exercises e ON e.session_id=w.id
 JOIN fitness.workout_sets s ON s.session_exercise_id=e.id
 WHERE w.state IN ('COMPLETED','PARTIAL') AND s.completed AND s.set_type<>'WARMUP'
), exercise_facts AS (
 SELECT source_id,owner_id,activity_date,occurred_at,
 'exercise:'||exercise_id||':'||tracking_mode||
 CASE WHEN tracking_mode IN ('ASSISTED_REPS','DISTANCE_TIME')
 THEN ':context='||COALESCE(reps::text,distance_km::text,'unknown') ELSE '' END AS scope,
 v.metric,v.value
 FROM work CROSS JOIN LATERAL (VALUES
 ('external_load_kg',external_load_kg),('added_load_kg',added_load_kg),
 ('assistance_kg',assistance_kg),('reps',reps::numeric),
 ('duration_sec',duration_sec::numeric),('distance_km',distance_km),
 ('volume_kg',load*reps),('work_sets',1::numeric),
 ('estimated_1rm_kg',CASE WHEN reps=1 THEN load WHEN reps BETWEEN 2 AND 10 THEN load*(30+reps)/30.0 END),
 ('pace_min_km',CASE WHEN distance_km>0 AND duration_sec>0 THEN duration_sec/60.0/distance_km END)
 ) v(metric,value) WHERE v.value IS NOT NULL
)
SELECT * FROM exercise_facts
UNION ALL
SELECT source_id,owner_id,activity_date,occurred_at,'muscle:'||muscle,'work_sets',1::numeric FROM work
UNION ALL
SELECT id,owner_id,activity_date,started_at,'training',
 CASE WHEN state='COMPLETED' THEN 'completed_sessions' ELSE 'partial_sessions' END,1::numeric
 FROM fitness.workouts WHERE state IN ('COMPLETED','PARTIAL')
UNION ALL
SELECT id,owner_id,activity_date,started_at,'training','duration_sec',active_duration_sec::numeric
 FROM fitness.workouts WHERE state IN ('COMPLETED','PARTIAL')
UNION ALL
SELECT b.id,b.owner_id,b.activity_date,b.measured_at,'body',v.metric,v.value
 FROM fitness.measurements b CROSS JOIN LATERAL (VALUES
 ('weight_kg',weight_kg),('body_fat_pct',body_fat_pct),('waist_cm',waist_cm),
 ('chest_cm',chest_cm),('left_arm_cm',left_arm_cm),('right_arm_cm',right_arm_cm),
 ('left_leg_cm',left_leg_cm),('right_leg_cm',right_leg_cm)
 ) v(metric,value) WHERE v.value IS NOT NULL
UNION ALL
SELECT id,owner_id,due_date,due_date::timestamp AT TIME ZONE timezone,'adherence',
 'expected_workouts',1::numeric FROM fitness.plan_slots
 WHERE due_date <= (CURRENT_TIMESTAMP AT TIME ZONE timezone)::date
UNION ALL
SELECT id,owner_id,due_date,due_date::timestamp AT TIME ZONE timezone,'adherence',
 'fulfilled_workouts',1::numeric FROM fitness.plan_slots WHERE fulfilled_by IS NOT NULL
 AND due_date <= (CURRENT_TIMESTAMP AT TIME ZONE timezone)::date
UNION ALL
SELECT f.id,f.owner_id,day::date,day::timestamp AT TIME ZONE f.timezone,'adherence',
 'expected_workouts',f.weekly_target/7.0 FROM fitness.frequency_targets f
 CROSS JOIN LATERAL generate_series(greatest(f.start_date,coalesce(f.archived_through+1,f.start_date)),
 least(coalesce(f.end_date,(CURRENT_TIMESTAMP AT TIME ZONE f.timezone)::date),
 (CURRENT_TIMESTAMP AT TIME ZONE f.timezone)::date),interval '1 day') day
UNION ALL
SELECT w.id,w.owner_id,w.activity_date,w.started_at,'adherence','fulfilled_workouts',1::numeric
 FROM fitness.workouts w JOIN fitness.frequency_targets f ON f.program_key=w.source_program_id
 AND w.activity_date>=f.start_date AND (f.end_date IS NULL OR w.activity_date<=f.end_date)
 WHERE w.state='COMPLETED';

CREATE FUNCTION fitness.archive_expired(dry_run boolean DEFAULT true)
RETURNS jsonb LANGUAGE plpgsql SET search_path=pg_catalog,fitness AS $$
DECLARE boundary date; owner uuid; tally jsonb; archive_count bigint;
 workout_ids uuid[]; measurement_ids uuid[]; slot_ids uuid[];
BEGIN
 PERFORM pg_advisory_xact_lock(794102338);
 SELECT id, (CURRENT_TIMESTAMP AT TIME ZONE timezone)::date-89 INTO owner,boundary
 FROM fitness.profiles FOR UPDATE;
 SELECT jsonb_build_object('cutoff',boundary,'sessions',
 (SELECT count(*) FROM fitness.workouts WHERE activity_date<boundary AND state IN ('COMPLETED','PARTIAL')),
 'measurements',(SELECT count(*) FROM fitness.measurements WHERE activity_date<boundary),
 'open_exceptions',(SELECT count(*) FROM fitness.workouts WHERE activity_date<boundary AND state IN ('ACTIVE','PAUSED')),
 'affected_months',(SELECT jsonb_agg(DISTINCT date_trunc('month',activity_date)::date)
 FROM fitness.facts WHERE activity_date<boundary)) INTO tally;
 IF dry_run THEN RETURN tally; END IF;
 SELECT array_agg(id) INTO workout_ids FROM (SELECT id FROM fitness.workouts
 WHERE owner_id=owner AND activity_date<boundary AND state IN ('COMPLETED','PARTIAL')
 ORDER BY activity_date,id LIMIT 500 FOR UPDATE) batch;
 SELECT array_agg(id) INTO measurement_ids FROM (SELECT id FROM fitness.measurements
 WHERE owner_id=owner AND activity_date<boundary ORDER BY activity_date,id LIMIT 1000 FOR UPDATE) batch;
 SELECT array_agg(id) INTO slot_ids FROM (SELECT id FROM fitness.plan_slots
 WHERE owner_id=owner AND due_date<boundary ORDER BY due_date,id LIMIT 1000 FOR UPDATE) batch;

 INSERT INTO fitness.archive(id,owner_id,month,scope,metric,count,total,minimum,maximum,
 first_value,last_value,first_at,last_at,best_at,minimum_at)
 SELECT gen_random_uuid(),owner_id,date_trunc('month',activity_date)::date,scope,metric,
 count(*),sum(value),min(value),max(value),
 (array_agg(value ORDER BY occurred_at,source_id))[1],
 (array_agg(value ORDER BY occurred_at DESC,source_id DESC))[1],min(occurred_at),max(occurred_at),
 (array_agg(occurred_at ORDER BY value DESC,occurred_at,source_id))[1],
 (array_agg(occurred_at ORDER BY value ASC,occurred_at,source_id))[1]
 FROM fitness.facts WHERE activity_date<boundary AND owner_id=owner AND (
 source_id=ANY(workout_ids) OR source_id=ANY(measurement_ids) OR source_id=ANY(slot_ids)
 OR (scope='adherence' AND source_id IN (SELECT id FROM fitness.frequency_targets WHERE owner_id=owner)))
 GROUP BY owner_id,date_trunc('month',activity_date)::date,scope,metric
 ON CONFLICT(owner_id,month,scope,metric) DO UPDATE SET
 count=archive.count+EXCLUDED.count,total=archive.total+EXCLUDED.total,
 minimum=least(archive.minimum,EXCLUDED.minimum),maximum=greatest(archive.maximum,EXCLUDED.maximum),
 first_value=CASE WHEN EXCLUDED.first_at<archive.first_at THEN EXCLUDED.first_value ELSE archive.first_value END,
 last_value=CASE WHEN EXCLUDED.last_at>=archive.last_at THEN EXCLUDED.last_value ELSE archive.last_value END,
 first_at=least(archive.first_at,EXCLUDED.first_at),last_at=greatest(archive.last_at,EXCLUDED.last_at),
 best_at=CASE WHEN EXCLUDED.maximum>archive.maximum THEN EXCLUDED.best_at ELSE archive.best_at END,
 minimum_at=CASE WHEN EXCLUDED.minimum<archive.minimum THEN EXCLUDED.minimum_at ELSE archive.minimum_at END;
 GET DIAGNOSTICS archive_count = ROW_COUNT;
 DELETE FROM fitness.workout_sets WHERE session_exercise_id IN (
 SELECT e.id FROM fitness.session_exercises e JOIN fitness.workouts w ON w.id=e.session_id
 WHERE w.id=ANY(workout_ids));
 DELETE FROM fitness.session_exercises WHERE session_id IN (
 SELECT id FROM fitness.workouts WHERE id=ANY(workout_ids));
 DELETE FROM fitness.workouts WHERE id=ANY(workout_ids);
 DELETE FROM fitness.measurements WHERE id=ANY(measurement_ids);
 DELETE FROM fitness.plan_slots WHERE id=ANY(slot_ids);
 UPDATE fitness.frequency_targets SET archived_through=least(boundary-1,coalesce(end_date,boundary-1))
 WHERE owner_id=owner AND start_date<boundary AND (archived_through IS NULL OR archived_through<least(boundary-1,coalesce(end_date,boundary-1)));
 DELETE FROM fitness.operations WHERE created_at<CURRENT_TIMESTAMP-interval '7 days';
 DELETE FROM fitness.retention_runs WHERE created_at<CURRENT_TIMESTAMP-interval '30 days';
 INSERT INTO fitness.retention_runs(id,cutoff,created_at,counts)
 VALUES(gen_random_uuid(),boundary,CURRENT_TIMESTAMP,tally||jsonb_build_object('aggregate_rows',archive_count));
 RETURN tally;
END $$;
REVOKE ALL ON SCHEMA fitness FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA fitness FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION fitness.archive_expired(boolean) FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN
   REVOKE ALL ON SCHEMA fitness FROM anon;
   REVOKE ALL ON ALL TABLES IN SCHEMA fitness FROM anon;
 END IF;
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN
   REVOKE ALL ON SCHEMA fitness FROM authenticated;
   REVOKE ALL ON ALL TABLES IN SCHEMA fitness FROM authenticated;
 END IF;
END $$;
