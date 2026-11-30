-- Deny direct PostgREST access to legacy/runtime tables.
-- Cohort accesses these tables through its authenticated backend connection.
BEGIN;

ALTER TABLE public.agent_modes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_runtime_modes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cohort_api_branches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cohort_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cohort_lease_counters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cohort_leases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cohort_metadata ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cohort_objects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cohort_telemetry_installations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incident_sealed ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lease_counters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.metadata ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.objects ENABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES ON TABLE
    public.agent_modes,
    public.agent_runtime_modes,
    public.cohort_api_branches,
    public.cohort_events,
    public.cohort_lease_counters,
    public.cohort_leases,
    public.cohort_metadata,
    public.cohort_objects,
    public.cohort_telemetry_installations,
    public.incident_sealed,
    public.incidents,
    public.lease_counters,
    public.leases,
    public.metadata,
    public.objects
FROM anon, authenticated;

-- This function is invoked by the auth.users trigger, not through PostgREST.
REVOKE ALL ON FUNCTION public.cohort_provision_personal_workspace()
FROM PUBLIC, anon, authenticated;

COMMIT;
