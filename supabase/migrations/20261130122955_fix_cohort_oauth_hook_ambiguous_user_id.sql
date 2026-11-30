-- Fix ambiguous PL/pgSQL variable references in the Supabase OAuth token hook.
-- The previous hook used variable names that collide with table column names.
CREATE OR REPLACE FUNCTION public.cohort_custom_access_token_hook(event jsonb)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path TO ''
AS $function$
DECLARE
    claims JSONB := COALESCE(event->'claims', '{}'::jsonb);
    v_user_id UUID;
    v_organization_id UUID;
    v_membership_role TEXT;
    v_resource_url TEXT;
    v_scopes JSONB;
    v_client_id TEXT;
    v_authentication_method TEXT;
    v_can_workspace_read BOOLEAN := FALSE;
    v_can_workspace_write BOOLEAN := FALSE;
    v_can_leases_read BOOLEAN := FALSE;
    v_can_leases_write BOOLEAN := FALSE;
BEGIN
    v_client_id := NULLIF(claims->>'client_id', '');
    v_authentication_method := COALESCE(event->>'authentication_method', '');
    IF v_client_id IS NULL OR v_authentication_method NOT IN ('oauth', 'token_refresh') THEN
        RETURN jsonb_build_object('claims', claims);
    END IF;

    SELECT config.resource_url
      INTO v_resource_url
      FROM public.cohort_mcp_oauth_config AS config
     WHERE config.singleton = TRUE;

    IF v_resource_url IS NULL THEN
        RAISE EXCEPTION 'Cohort MCP OAuth resource URL is not configured';
    END IF;

    v_user_id := NULLIF(event->>'user_id', '')::UUID;

    IF v_user_id IS NOT NULL THEN
        SELECT
            grant_row.organization_id,
            membership.role,
            (
                membership.role <> 'custom'
                OR EXISTS (
                    SELECT 1 FROM public.cohort_role_permissions AS permission
                     WHERE permission.role_id = membership.custom_role_id
                       AND permission.permission_key = 'workspace:read'
                )
            ),
            (
                membership.role IN ('owner', 'admin', 'member')
                OR (
                    membership.role = 'custom'
                    AND EXISTS (
                        SELECT 1 FROM public.cohort_role_permissions AS permission
                         WHERE permission.role_id = membership.custom_role_id
                           AND permission.permission_key = 'workspace:write'
                    )
                )
            ),
            (
                membership.role <> 'custom'
                OR EXISTS (
                    SELECT 1 FROM public.cohort_role_permissions AS permission
                     WHERE permission.role_id = membership.custom_role_id
                       AND permission.permission_key = 'leases:read'
                )
            ),
            (
                membership.role IN ('owner', 'admin', 'member')
                OR (
                    membership.role = 'custom'
                    AND EXISTS (
                        SELECT 1 FROM public.cohort_role_permissions AS permission
                         WHERE permission.role_id = membership.custom_role_id
                           AND permission.permission_key = 'leases:write'
                    )
                )
            )
          INTO v_organization_id, v_membership_role, v_can_workspace_read, v_can_workspace_write,
               v_can_leases_read, v_can_leases_write
          FROM public.cohort_mcp_oauth_grants AS grant_row
          JOIN public.cohort_memberships AS membership
            ON membership.organization_id = grant_row.organization_id
           AND membership.user_id = grant_row.user_id
           AND membership.status = 'active'
         WHERE grant_row.user_id = v_user_id
           AND grant_row.client_id = v_client_id
           AND grant_row.revoked_at IS NULL
         LIMIT 1;

        IF v_organization_id IS NOT NULL AND v_membership_role IS NOT NULL THEN
            v_scopes := jsonb_build_array();
            IF v_can_workspace_read THEN
                v_scopes := v_scopes || jsonb_build_array('workspace:read');
            END IF;
            IF v_can_leases_read THEN
                v_scopes := v_scopes || jsonb_build_array('leases:read');
            END IF;
            IF v_can_workspace_write THEN
                v_scopes := v_scopes || jsonb_build_array('workspace:write');
            END IF;
            IF v_can_leases_write THEN
                v_scopes := v_scopes || jsonb_build_array('leases:write');
            END IF;
            claims := claims || jsonb_build_object(
                'organization_id', v_organization_id::TEXT,
                'cohort_scopes', v_scopes
            );
        END IF;
    END IF;

    claims := jsonb_set(claims, '{aud}', to_jsonb(v_resource_url), TRUE);
    RETURN jsonb_build_object('claims', claims);
END;
$function$;
