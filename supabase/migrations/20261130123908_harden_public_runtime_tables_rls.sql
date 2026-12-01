-- Deny direct PostgREST access to legacy/runtime tables when they exist.
-- Fresh installations do not create the legacy tables; upgraded installations may
-- still have them. Cohort accesses runtime state through its backend connection.
BEGIN;

DO $migration$
DECLARE
    table_name TEXT;
    legacy_runtime_tables TEXT[] := ARRAY[
        'agent_modes',
        'agent_runtime_modes',
        'cohort_api_branches',
        'cohort_events',
        'cohort_lease_counters',
        'cohort_leases',
        'cohort_metadata',
        'cohort_objects',
        'cohort_telemetry_installations',
        'incident_sealed',
        'incidents',
        'lease_counters',
        'leases',
        'metadata',
        'objects'
    ];
BEGIN
    FOREACH table_name IN ARRAY legacy_runtime_tables LOOP
        IF to_regclass(format('public.%I', table_name)) IS NOT NULL THEN
            EXECUTE format(
                'ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',
                table_name
            );
            EXECUTE format(
                'REVOKE ALL PRIVILEGES ON TABLE public.%I FROM anon, authenticated',
                table_name
            );
        END IF;
    END LOOP;
END;
$migration$;

-- This function is invoked by the auth.users trigger, not through PostgREST.
REVOKE ALL ON FUNCTION public.cohort_provision_personal_workspace()
FROM PUBLIC, anon, authenticated;

COMMIT;
