/**
 * Generated from the Sentinel backend OpenAPI document by scripts/generate-api.mjs.
 * Do not edit by hand: run `npm run generate:api` instead.
 */

export interface paths {
    "/api/v1/version": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Version */
        get: operations["get_version_api_v1_version_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/api-keys": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Api Keys
         * @description Your keys, newest first. Expired keys are listed until you revoke them.
         */
        get: operations["list_api_keys_api_v1_api_keys_get"];
        put?: never;
        /**
         * Create Api Key
         * @description Create a key. Copy it from the response: it is not shown again.
         */
        post: operations["create_api_key_api_v1_api_keys_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/api-keys/{key_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Revoke Api Key
         * @description Revoke a key. It stops working immediately.
         */
        delete: operations["revoke_api_key_api_v1_api_keys__key_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Auth Options
         * @description Public: whether the sign-in screen should offer self-registration.
         */
        get: operations["auth_options_api_v1_auth_options_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Register
         * @description Create an account with its own, empty workspace, unless ``SELF_REGISTRATION_ENABLED=false``.
         *
         *     ``personal``: a workspace of one. ``team``: a team whose owner is the new account and
         *     who can then invite others. Joining an existing team takes an invitation.
         */
        post: operations["register_api_v1_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Login */
        post: operations["login_api_v1_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Me */
        get: operations["get_me_api_v1_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/me/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Change Password
         * @description Change your own password. Returns a fresh token; tokens issued earlier stop working.
         *
         *     Wrong current passwords count as failed sign-ins, so this route cannot be used to
         *     guess a password past the login throttle. Personal API keys are not revoked.
         */
        post: operations["change_password_api_v1_auth_me_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Findings */
        get: operations["list_findings_api_v1_findings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Findings
         * @description Every finding matching the list filters, as a CSV download (#148). No secret values.
         */
        get: operations["export_findings_api_v1_findings_export_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Findings Summary */
        get: operations["get_findings_summary_api_v1_findings_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/trends": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Findings Trends
         * @description Daily counts for the last ``days`` days (UTC), oldest first, ending today (#146).
         */
        get: operations["get_findings_trends_api_v1_findings_trends_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Finding */
        get: operations["get_finding_api_v1_findings__finding_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/related": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Related Findings
         * @description Where else the same secret value was found: other files, branches or repositories.
         *
         *     Occurrences are linked by a keyed fingerprint of the value, which is never returned.
         */
        get: operations["list_related_findings_api_v1_findings__finding_id__related_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/remediation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Finding Remediation
         * @description How to fix the finding: ordered steps for its secret type and current state.
         */
        get: operations["get_finding_remediation_api_v1_findings__finding_id__remediation_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Finding Status */
        patch: operations["update_finding_status_api_v1_findings__finding_id__status_patch"];
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/owner": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Finding Owner */
        patch: operations["update_finding_owner_api_v1_findings__finding_id__owner_patch"];
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/notes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Finding Note */
        post: operations["add_finding_note_api_v1_findings__finding_id__notes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Finding Events */
        get: operations["list_finding_events_api_v1_findings__finding_id__events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/ai-analysis/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Ai Status
         * @description Whether AI-assisted analysis is on, so clients can offer it.
         */
        get: operations["get_ai_status_api_v1_findings_ai_analysis_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/ai-analysis": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Ai Analysis
         * @description The latest AI analysis of the finding.
         */
        get: operations["get_ai_analysis_api_v1_findings__finding_id__ai_analysis_get"];
        put?: never;
        /**
         * Request Ai Analysis
         * @description Ask the AI provider to assess the finding (one API request). Sends no secret values.
         */
        post: operations["request_ai_analysis_api_v1_findings__finding_id__ai_analysis_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/governance/report": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Report
         * @description Every enabled policy, evaluated against the open findings now.
         */
        get: operations["get_report_api_v1_governance_report_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/governance/policies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Policies */
        get: operations["list_policies_api_v1_governance_policies_get"];
        put?: never;
        /** Create Policy */
        post: operations["create_policy_api_v1_governance_policies_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/governance/policies/recommended": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add Recommended Policies
         * @description Add the recommended policies that are not there yet (matched by name).
         */
        post: operations["add_recommended_policies_api_v1_governance_policies_recommended_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/governance/policies/{policy_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Policy */
        delete: operations["delete_policy_api_v1_governance_policies__policy_id__delete"];
        options?: never;
        head?: never;
        /** Update Policy */
        patch: operations["update_policy_api_v1_governance_policies__policy_id__patch"];
        trace?: never;
    };
    "/api/v1/integrations/{platform}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Receive Event
         * @description Scan the pushed branch or pull request and report a commit status when done.
         */
        post: operations["receive_event_api_v1_integrations__platform__events_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Invites
         * @description Invitations that can still be accepted, newest first.
         */
        get: operations["list_invites_api_v1_invites_get"];
        put?: never;
        /**
         * Create Invite
         * @description Invite someone. A new invitation for the same email replaces the earlier one.
         */
        post: operations["create_invite_api_v1_invites_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invites/{invite_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete Invite
         * @description Withdraw an invitation: its link stops working.
         */
        delete: operations["delete_invite_api_v1_invites__invite_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/invites/lookup": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Look Up Invite
         * @description What the invitation is for, to show before accepting it.
         */
        post: operations["look_up_invite_api_v1_auth_invites_lookup_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/invites/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Accept Invite
         * @description Create the invited account in the team. The email and role come from the invitation.
         */
        post: operations["accept_invite_api_v1_auth_invites_accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/kubernetes/contexts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Contexts
         * @description Context names in the server's kubeconfig, to build ``kubernetes://<context>`` URLs.
         */
        get: operations["list_contexts_api_v1_kubernetes_contexts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/kubernetes/targets/{target_id}/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Check Connection
         * @description Connect to the target's cluster and list what a scan would cover. Changes nothing.
         */
        post: operations["check_connection_api_v1_kubernetes_targets__target_id__check_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/aws/profiles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Profiles
         * @description Profile names in the server's AWS configuration, to build ``aws://<profile>`` URLs.
         */
        get: operations["list_profiles_api_v1_aws_profiles_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/aws/targets/{target_id}/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Check Aws Connection
         * @description Sign in to the target's account and say what a scan could read. Changes nothing.
         */
        post: operations["check_aws_connection_api_v1_aws_targets__target_id__check_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plugins": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Plugins */
        get: operations["list_plugins_api_v1_plugins_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Rules */
        get: operations["list_rules_api_v1_rules_get"];
        put?: never;
        /**
         * Create Rule
         * @description Add a rule. It runs in every scan started from now on, next to Gitleaks' own.
         */
        post: operations["create_rule_api_v1_rules_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/rules/{rule_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Rule */
        get: operations["get_rule_api_v1_rules__rule_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete Rule
         * @description Remove a rule. Findings it already produced are kept.
         */
        delete: operations["delete_rule_api_v1_rules__rule_id__delete"];
        options?: never;
        head?: never;
        /** Update Rule */
        patch: operations["update_rule_api_v1_rules__rule_id__patch"];
        trace?: never;
    };
    "/api/v1/scans": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Scans */
        get: operations["list_scans_api_v1_scans_get"];
        put?: never;
        /** Start Scan */
        post: operations["start_scan_api_v1_scans_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/scans/{scan_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Scan Status */
        get: operations["get_scan_status_api_v1_scans__scan_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/scans/{scan_id}/platform-check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Platform Check
         * @description The push or pull request that started this scan, and the commit status reported.
         */
        get: operations["get_platform_check_api_v1_scans__scan_id__platform_check_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/scans/{scan_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Scan
         * @description Cancel a pending or running scan. Its findings are not recorded.
         */
        post: operations["cancel_scan_api_v1_scans__scan_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Server Settings
         * @description The configuration this server is running with. Secrets are reported as set or not.
         */
        get: operations["get_server_settings_api_v1_settings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/targets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Targets */
        get: operations["list_targets_api_v1_targets_get"];
        put?: never;
        /** Register Target */
        post: operations["register_target_api_v1_targets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/targets/{target_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Target */
        get: operations["get_target_api_v1_targets__target_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete Target
         * @description Delete a target and its scan history. Its findings are kept, detached from it.
         */
        delete: operations["delete_target_api_v1_targets__target_id__delete"];
        options?: never;
        head?: never;
        /**
         * Update Target
         * @description Change a target's provider, URL or default branch.
         *
         *     Scans that have already started keep the old values.
         */
        patch: operations["update_target_api_v1_targets__target_id__patch"];
        trace?: never;
    };
    "/api/v1/users": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Users
         * @description Everyone in your team.
         */
        get: operations["list_users_api_v1_users_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/users/{user_id}/role": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update User Role */
        patch: operations["update_user_role_api_v1_users__user_id__role_patch"];
        trace?: never;
    };
    "/api/v1/users/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Remove User
         * @description Remove someone from the team and delete their account and API keys.
         *
         *     Their access ends at once. The team's data stays, including their name in its history.
         */
        delete: operations["remove_user_api_v1_users__user_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/webhooks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Webhooks */
        get: operations["list_webhooks_api_v1_webhooks_get"];
        put?: never;
        /**
         * Create Webhook
         * @description Add a webhook. Copy the secret from the response: it is not shown again.
         */
        post: operations["create_webhook_api_v1_webhooks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/webhooks/{webhook_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Webhook */
        delete: operations["delete_webhook_api_v1_webhooks__webhook_id__delete"];
        options?: never;
        head?: never;
        /** Update Webhook */
        patch: operations["update_webhook_api_v1_webhooks__webhook_id__patch"];
        trace?: never;
    };
    "/api/v1/webhooks/{webhook_id}/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Test Webhook
         * @description Send a ``ping`` event now, even if the webhook is disabled; the result is stored.
         */
        post: operations["test_webhook_api_v1_webhooks__webhook_id__test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health Check */
        get: operations["health_check_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /**
         * AIAnalysisResponse
         * @description The model's assessment of a finding. Advice only: it changes nothing on the finding.
         */
        AIAnalysisResponse: {
            /**
             * Finding Id
             * Format: uuid
             */
            finding_id: string;
            /** Model */
            model: string;
            /**
             * Verdict
             * @enum {string}
             */
            verdict: "likely_real" | "likely_false_positive" | "uncertain";
            /**
             * Priority
             * @enum {string}
             */
            priority: "low" | "medium" | "high" | "critical";
            /** Summary */
            summary: string;
            /** Reasoning */
            reasoning: string;
            /** Remediation Steps */
            remediation_steps: string[];
            /** Requested By */
            requested_by: string;
            /** Input Tokens */
            input_tokens: number;
            /** Output Tokens */
            output_tokens: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** AIStatusResponse */
        AIStatusResponse: {
            /** Enabled */
            enabled: boolean;
            /**
             * Provider
             * @description Who receives the finding's metadata, such as Claude
             */
            provider: string;
            /** Model */
            model: string;
        };
        /** ApiKeyCreateRequest */
        ApiKeyCreateRequest: {
            /** Name */
            name: string;
            /** Expires In Days */
            expires_in_days?: number | null;
        };
        /** ApiKeyCreatedResponse */
        ApiKeyCreatedResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Prefix */
            prefix: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Expires At */
            expires_at: string | null;
            /** Last Used At */
            last_used_at: string | null;
            /** Key */
            key: string;
        };
        /** ApiKeyListResponse */
        ApiKeyListResponse: {
            /** Items */
            items: components["schemas"]["ApiKeyResponse"][];
        };
        /** ApiKeyResponse */
        ApiKeyResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Prefix */
            prefix: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Expires At */
            expires_at: string | null;
            /** Last Used At */
            last_used_at: string | null;
        };
        /**
         * AuthOptionsResponse
         * @description What the sign-in screen may offer. Public: contains no user data.
         */
        AuthOptionsResponse: {
            /** Self Registration */
            self_registration: boolean;
        };
        /** AwsCheckResponse */
        AwsCheckResponse: {
            /** Ok */
            ok: boolean;
            /** Account */
            account?: string | null;
            /** Arn */
            arn?: string | null;
            /**
             * Regions
             * @default []
             */
            regions: string[];
            /**
             * Bucket Count
             * @default 0
             */
            bucket_count: number;
            /**
             * Services
             * @default []
             */
            services: components["schemas"]["AwsServiceAccess"][];
            /** Error */
            error?: string | null;
        };
        /** AwsProfilesResponse */
        AwsProfilesResponse: {
            /** Enabled */
            enabled: boolean;
            /** Profiles */
            profiles: string[];
        };
        /** AwsServiceAccess */
        AwsServiceAccess: {
            /** Name */
            name: string;
            /** Ok */
            ok: boolean;
        };
        /** ConnectionCheckResponse */
        ConnectionCheckResponse: {
            /** Ok */
            ok: boolean;
            /** Server Version */
            server_version?: string | null;
            /**
             * Namespaces
             * @default []
             */
            namespaces: string[];
            /**
             * Namespace Count
             * @default 0
             */
            namespace_count: number;
            /** Error */
            error?: string | null;
        };
        /** ContextListResponse */
        ContextListResponse: {
            /** Enabled */
            enabled: boolean;
            /** Contexts */
            contexts: string[];
            /** Current */
            current: string | null;
            /** Error */
            error?: string | null;
        };
        /** DetectionRule */
        DetectionRule: {
            /** Id */
            id: string;
            /** Description */
            description: string;
            /** Regex */
            regex: string;
            /** Keywords */
            keywords?: string[];
            /** Entropy */
            entropy?: number | null;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Created At */
            created_at?: string | null;
            /** Updated At */
            updated_at?: string | null;
        };
        /**
         * ExposureLevel
         * @enum {string}
         */
        ExposureLevel: "local" | "internal" | "public";
        /**
         * ExposureSource
         * @description Where a scan's exposure came from.
         * @enum {string}
         */
        ExposureSource: "requested" | "detected" | "default";
        /**
         * FileContext
         * @description What kind of file a finding is in. Checked in this order; the first match wins.
         * @enum {string}
         */
        FileContext: "test" | "example" | "documentation" | "ci" | "infrastructure" | "deployment" | "configuration" | "source" | "unknown";
        /**
         * FindingEventListResponse
         * @description A finding's audit trail, newest event first.
         */
        FindingEventListResponse: {
            /** Items */
            items: components["schemas"]["FindingEventResponse"][];
        };
        /**
         * FindingEventResponse
         * @description One entry in a finding's audit trail.
         */
        FindingEventResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Finding Id
             * Format: uuid
             */
            finding_id: string;
            type: components["schemas"]["FindingEventType"];
            /**
             * Actor
             * @description User email, 'system', or 'scan:<scan id>' for rescans
             */
            actor: string;
            /**
             * Comment
             * @description Status change comment, or the note text
             */
            comment: string | null;
            from_status: components["schemas"]["FindingStatus"] | null;
            to_status: components["schemas"]["FindingStatus"] | null;
            /** From Owner */
            from_owner: string | null;
            /** To Owner */
            to_owner: string | null;
            from_verification: components["schemas"]["VerificationStatus"] | null;
            to_verification: components["schemas"]["VerificationStatus"] | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /**
         * FindingEventType
         * @enum {string}
         */
        FindingEventType: "status_changed" | "owner_changed" | "note_added" | "verification_changed";
        /**
         * FindingListResponse
         * @description Paginated collection of findings.
         */
        FindingListResponse: {
            /** Items */
            items: components["schemas"]["FindingResponse"][];
            /** Total */
            total: number;
            /** Limit */
            limit: number;
            /** Offset */
            offset: number;
        };
        /**
         * FindingNoteCreateRequest
         * @description A remediation note to attach to a finding.
         */
        FindingNoteCreateRequest: {
            /** Note */
            note: string;
        };
        /**
         * FindingOwnerUpdateRequest
         * @description New owner for a finding. ``null`` or an empty string clears it.
         */
        FindingOwnerUpdateRequest: {
            /** Owner */
            owner: string | null;
        };
        /**
         * FindingResponse
         * @description Public API representation of a Finding. Excludes secret material.
         */
        FindingResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Secret Id
             * Format: uuid
             */
            secret_id: string;
            /** @description Kind of secret detected; never the secret itself */
            secret_type?: components["schemas"]["SecretType"] | null;
            source: components["schemas"]["FindingSource"];
            /** Repository */
            repository: string;
            /** File Path */
            file_path: string | null;
            /** Line Number */
            line_number: number | null;
            /** Confidence */
            confidence: number;
            /** Risk Score */
            risk_score: number | null;
            severity: components["schemas"]["Severity"];
            status: components["schemas"]["FindingStatus"];
            /** Owner */
            owner: string | null;
            /** @description What rescans found since the last status change: verified (remediated and gone from the current tree), regressed (detected again after remediation and reopened) or not_detected (open, but missing from the latest scan). null when there is nothing to report */
            verification_status: components["schemas"]["VerificationStatus"] | null;
            /**
             * Verification Scan Id
             * @description The scan that set verification_status
             */
            verification_scan_id: string | null;
            /** Verification Updated At */
            verification_updated_at: string | null;
            /** @description Whether the credential's provider accepted it at the last check: active, inactive or unknown. null when it was never checked (secret validation off, or no validator for this kind of credential) */
            liveness?: components["schemas"]["Liveness"] | null;
            /** Liveness Checked At */
            liveness_checked_at?: string | null;
            /** @description What kind of file it is in: test, example, documentation, ci, infrastructure, deployment, configuration, source or unknown. null for findings recorded before context analysis */
            file_context?: components["schemas"]["FileContext"] | null;
            /**
             * In Current Tree
             * @description Whether the latest scan found it in the current tree; false means it is only in Git history. null when the scanner could not tell
             */
            in_current_tree?: boolean | null;
            /**
             * Commit Sha
             * @description Earliest commit known to contain the secret
             */
            commit_sha?: string | null;
            /**
             * Commit Author
             * @description Author of that commit
             */
            commit_author?: string | null;
            /**
             * Committed At
             * @description Date of that commit
             */
            committed_at?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /**
             * Allowed Transitions
             * @description Statuses this finding may move to next, from the lifecycle rules.
             */
            readonly allowed_transitions: components["schemas"]["FindingStatus"][];
        };
        /**
         * FindingSource
         * @enum {string}
         */
        FindingSource: "git" | "kubernetes" | "cloud" | "cicd";
        /**
         * FindingStatus
         * @enum {string}
         */
        FindingStatus: "discovered" | "confirmed" | "false_positive" | "remediated";
        /**
         * FindingStatusUpdateRequest
         * @description Requested status change for a finding, with an optional reason.
         */
        FindingStatusUpdateRequest: {
            status: components["schemas"]["FindingStatus"];
            /** Comment */
            comment?: string | null;
        };
        /** FindingSummaryResponse */
        FindingSummaryResponse: {
            /** Total */
            total: number;
            /** By Severity */
            by_severity: {
                [key: string]: number;
            };
            /** By Status */
            by_status: {
                [key: string]: number;
            };
            /** By Target */
            by_target: components["schemas"]["FindingTargetCount"][];
        };
        /** FindingTargetCount */
        FindingTargetCount: {
            /** Target Id */
            target_id: string;
            /** Count */
            count: number;
        };
        /** FindingTrendDay */
        FindingTrendDay: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Opened */
            opened: number;
            /** Resolved */
            resolved: number;
            /** Reopened */
            reopened: number;
            /** Open */
            open: number;
        };
        /** FindingTrendsResponse */
        FindingTrendsResponse: {
            /** Days */
            days: components["schemas"]["FindingTrendDay"][];
        };
        /** GovernanceReport */
        GovernanceReport: {
            /**
             * Generated At
             * Format: date-time
             */
            generated_at: string;
            /** Policy Count */
            policy_count: number;
            /** Compliant Count */
            compliant_count: number;
            /** Policies */
            policies: components["schemas"]["PolicyReport"][];
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** InviteAcceptRequest */
        InviteAcceptRequest: {
            /** Token */
            token: string;
            /** Password */
            password: string;
        };
        /** InviteCreateRequest */
        InviteCreateRequest: {
            /** Email */
            email: string;
            /** @default viewer */
            role: components["schemas"]["Role"];
        };
        /** InviteCreatedResponse */
        InviteCreatedResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            role: components["schemas"]["Role"];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Token */
            token: string;
        };
        /** InviteDetailsResponse */
        InviteDetailsResponse: {
            /** Team */
            team: string;
            /** Email */
            email: string;
            role: components["schemas"]["Role"];
        };
        /** InviteListResponse */
        InviteListResponse: {
            /** Items */
            items: components["schemas"]["InviteResponse"][];
        };
        /** InviteResponse */
        InviteResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            role: components["schemas"]["Role"];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** InviteTokenRequest */
        InviteTokenRequest: {
            /** Token */
            token: string;
        };
        /**
         * Liveness
         * @description Whether a detected credential is accepted by its provider (#156).
         *
         *     ``unknown``: the check could not tell (network error, rate limit, unexpected answer).
         * @enum {string}
         */
        Liveness: "active" | "inactive" | "unknown";
        /** LoginRequest */
        LoginRequest: {
            /** Email */
            email: string;
            /** Password */
            password: string;
            account_type?: components["schemas"]["WorkspaceKind"] | null;
        };
        /** PasswordChangeRequest */
        PasswordChangeRequest: {
            /** Current Password */
            current_password: string;
            /** New Password */
            new_password: string;
        };
        /**
         * Platform
         * @enum {string}
         */
        Platform: "github" | "gitlab" | "bitbucket";
        /**
         * PlatformCheckResponse
         * @description The Git platform event that started a scan, and the status reported back.
         */
        PlatformCheckResponse: {
            /**
             * Platform
             * @description github, gitlab or bitbucket
             */
            platform: string;
            /**
             * Repository
             * @description owner/name on the platform
             */
            repository: string;
            /** Branch */
            branch: string;
            /** Commit Sha */
            commit_sha: string;
            /**
             * Pull Request
             * @description Pull or merge request number, if any
             */
            pull_request: number | null;
            /**
             * State
             * @description pending, success, failure or error
             */
            state: string;
            /** Description */
            description: string | null;
            /**
             * Reported At
             * @description When the platform last accepted it
             */
            reported_at: string | null;
            /**
             * Report Error
             * @description Why the last report was not accepted, e.g. 'HTTP 403' or 'no token'
             */
            report_error: string | null;
        };
        /** PlatformEventResponse */
        PlatformEventResponse: {
            /** Status */
            status: string;
            /** Reason */
            reason?: string | null;
            /** Scan Id */
            scan_id?: string | null;
        };
        /**
         * PluginKind
         * @enum {string}
         */
        PluginKind: "scanner" | "notifier";
        /** PluginListResponse */
        PluginListResponse: {
            /** Items */
            items: components["schemas"]["PluginResponse"][];
            /** Allowed */
            allowed: string[];
            /** Missing */
            missing: string[];
        };
        /** PluginResponse */
        PluginResponse: {
            /** Name */
            name: string;
            kind: components["schemas"]["PluginKind"];
            state: components["schemas"]["PluginState"];
            /** Package */
            package: string | null;
            /** Version */
            version: string | null;
            /** Error */
            error: string | null;
        };
        /**
         * PluginState
         * @enum {string}
         */
        PluginState: "loaded" | "failed" | "available";
        /** PolicyCreateRequest */
        PolicyCreateRequest: {
            /** Name */
            name: string;
            kind: components["schemas"]["PolicyKind"];
            /** Params */
            params?: {
                [key: string]: unknown;
            };
            /** Sources */
            sources?: components["schemas"]["FindingSource"][];
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
        };
        /**
         * PolicyKind
         * @enum {string}
         */
        PolicyKind: "remediation_sla" | "ownership_required" | "no_active_credentials" | "no_reused_credentials";
        /** PolicyListResponse */
        PolicyListResponse: {
            /** Items */
            items: components["schemas"]["PolicyResponse"][];
        };
        /** PolicyReport */
        PolicyReport: {
            policy: components["schemas"]["PolicyResponse"];
            /** Compliant */
            compliant: boolean;
            /** In Scope */
            in_scope: number;
            /** Violations */
            violations: number;
            /** By Source */
            by_source: components["schemas"]["SourceResult"][];
            /** Sample */
            sample: components["schemas"]["ViolatingFinding"][];
        };
        /** PolicyResponse */
        PolicyResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            kind: components["schemas"]["PolicyKind"];
            /** Params */
            params: {
                [key: string]: unknown;
            };
            /**
             * Sources
             * @description Sources covered; empty means all
             */
            sources: components["schemas"]["FindingSource"][];
            /** Enabled */
            enabled: boolean;
            /** Description */
            description: string;
        };
        /** PolicyUpdateRequest */
        PolicyUpdateRequest: {
            /** Name */
            name?: string | null;
            /** Params */
            params?: {
                [key: string]: unknown;
            } | null;
            /** Sources */
            sources?: components["schemas"]["FindingSource"][] | null;
            /** Enabled */
            enabled?: boolean | null;
        };
        /** RegisterRequest */
        RegisterRequest: {
            /** Email */
            email: string;
            /** Password */
            password: string;
            /** @default personal */
            account_type: components["schemas"]["WorkspaceKind"];
            /** Team Name */
            team_name?: string | null;
        };
        /**
         * RelatedFindingsResponse
         * @description Other findings of the same secret value: the credential found elsewhere.
         */
        RelatedFindingsResponse: {
            /** Items */
            items: components["schemas"]["FindingResponse"][];
            /** Total */
            total: number;
        };
        /**
         * RemediationResponse
         * @description How to fix a finding, from its secret type and where it stands (#129).
         */
        RemediationResponse: {
            /**
             * Finding Id
             * Format: uuid
             */
            finding_id: string;
            secret_type: components["schemas"]["SecretType"];
            /** Title */
            title: string;
            /** Summary */
            summary: string;
            /** Steps */
            steps: string[];
        };
        /**
         * RepositoryProvider
         * @description Hosting provider of a Git repository. Extend as new providers are supported.
         * @enum {string}
         */
        RepositoryProvider: "github" | "gitlab" | "bitbucket" | "generic_git" | "kubernetes" | "aws";
        /**
         * RepositoryTarget
         * @description A Git repository that Sentinel can scan.
         *
         *     ``url`` may be a remote URL (https/http/ssh/git or scp-like ``git@host:org/repo``),
         *     a ``file://`` URL, or an absolute local path. Embedded credentials are rejected.
         */
        RepositoryTarget: {
            /**
             * Id
             * @description Stable identifier referenced by scan jobs/configurations
             */
            id: string;
            provider: components["schemas"]["RepositoryProvider"];
            /**
             * Url
             * @description Repository URL or local location
             */
            url: string;
            /** Default Branch */
            default_branch?: string | null;
        };
        /**
         * Role
         * @enum {string}
         */
        Role: "admin" | "analyst" | "viewer";
        /** RoleUpdateRequest */
        RoleUpdateRequest: {
            role: components["schemas"]["Role"];
        };
        /** RuleCreateRequest */
        RuleCreateRequest: {
            /** Id */
            id: string;
            /** Description */
            description: string;
            /** Regex */
            regex: string;
            /** Keywords */
            keywords?: string[];
            /** Entropy */
            entropy?: number | null;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
        };
        /** RuleListResponse */
        RuleListResponse: {
            /** Items */
            items: components["schemas"]["DetectionRule"][];
        };
        /**
         * RuleUpdateRequest
         * @description Fields to change; omitted ones keep their value. The id is fixed.
         */
        RuleUpdateRequest: {
            /** Description */
            description?: string | null;
            /** Regex */
            regex?: string | null;
            /** Keywords */
            keywords?: string[] | null;
            /** Entropy */
            entropy?: number | null;
            /** Enabled */
            enabled?: boolean | null;
        };
        /**
         * ScanCreateRequest
         * @description Request body for starting a scan of a registered repository target.
         */
        ScanCreateRequest: {
            /** Target Id */
            target_id: string;
            /**
             * Scanners
             * @default [
             *       "git"
             *     ]
             */
            scanners: string[];
            options?: components["schemas"]["ScanOptions"];
            /** @description Who can read the repository: local, internal or public. Omit to let Sentinel work it out (public GitHub, GitLab and Bitbucket repositories are detected) */
            exposure?: components["schemas"]["ExposureLevel"] | null;
            /**
             * High Impact Resource
             * @default false
             */
            high_impact_resource: boolean;
        };
        /**
         * ScanExecutionStatus
         * @enum {string}
         */
        ScanExecutionStatus: "pending" | "running" | "completed" | "failed" | "cancelled";
        /**
         * ScanListResponse
         * @description Paginated scan history, newest first.
         */
        ScanListResponse: {
            /** Items */
            items: components["schemas"]["ScanStatusResponse"][];
            /** Total */
            total: number;
            /** Limit */
            limit: number;
            /** Offset */
            offset: number;
        };
        /**
         * ScanOptions
         * @description Scan behaviours that a configuration may enable. Unknown options are rejected.
         */
        ScanOptions: {
            /**
             * Scan History
             * @description Scan the full commit history instead of only the current tree
             * @default false
             */
            scan_history: boolean;
            /**
             * Branch
             * @description Scan this branch instead of the target's default branch (remote targets only). A branch scan does not verify remediations, since other branches may differ
             */
            branch?: string | null;
        };
        /**
         * ScanResponse
         * @description Returned when a scan is accepted. Never echoes the repository location.
         */
        ScanResponse: {
            /**
             * Scan Id
             * Format: uuid
             */
            scan_id: string;
            /**
             * Execution Id
             * Format: uuid
             */
            execution_id: string;
            /** Target Id */
            target_id: string;
            status: components["schemas"]["ScanExecutionStatus"];
        };
        /**
         * ScanStatusResponse
         * @description Current state of a scan execution. Contains no scanner output or secret material.
         */
        ScanStatusResponse: {
            /**
             * Scan Id
             * Format: uuid
             */
            scan_id: string;
            /**
             * Execution Id
             * Format: uuid
             */
            execution_id: string;
            /** Target Id */
            target_id: string;
            status: components["schemas"]["ScanExecutionStatus"];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Started At */
            started_at: string | null;
            /** Completed At */
            completed_at: string | null;
            /** Failed At */
            failed_at: string | null;
            /** Cancelled At */
            cancelled_at: string | null;
            /** Finding Count */
            finding_count: number;
            /** Error */
            error: string | null;
            /** @description The exposure the findings were scored with; null until the scan runs */
            exposure?: components["schemas"]["ExposureLevel"] | null;
            /** @description requested (set when the scan was started), detected (worked out by exposure analysis) or default (could not be determined, so internal was assumed) */
            exposure_source?: components["schemas"]["ExposureSource"] | null;
            /**
             * Exposure Reason
             * @description Why, in a sentence
             */
            exposure_reason?: string | null;
        };
        /**
         * SecretType
         * @enum {string}
         */
        SecretType: "api_key" | "access_token" | "cloud_credential" | "private_key" | "database_credential" | "auth_token" | "generic_credential" | "unknown";
        /** ServerSettingsResponse */
        ServerSettingsResponse: {
            /** Environment */
            environment: string;
            /** Production */
            production: boolean;
            /** Sections */
            sections: components["schemas"]["SettingSection"][];
        };
        /** SettingItem */
        SettingItem: {
            /** Name */
            name: string;
            /** Label */
            label: string;
            /** Value */
            value: boolean | number | string | string[] | null;
            /**
             * Secret
             * @default false
             */
            secret: boolean;
        };
        /** SettingSection */
        SettingSection: {
            /** Title */
            title: string;
            /** Items */
            items: components["schemas"]["SettingItem"][];
        };
        /**
         * Severity
         * @enum {string}
         */
        Severity: "low" | "medium" | "high" | "critical";
        /** SourceResult */
        SourceResult: {
            source: components["schemas"]["FindingSource"];
            /** In Scope */
            in_scope: number;
            /** Violations */
            violations: number;
        };
        /**
         * TargetListResponse
         * @description All registered repository scan targets, ordered by ID.
         */
        TargetListResponse: {
            /** Items */
            items: components["schemas"]["RepositoryTarget"][];
        };
        /**
         * TargetUpdateRequest
         * @description Fields of a target that can change. Omitted fields keep their value; the ID is fixed.
         */
        TargetUpdateRequest: {
            provider?: components["schemas"]["RepositoryProvider"] | null;
            /** Url */
            url?: string | null;
            /** Default Branch */
            default_branch?: string | null;
        };
        /** TokenResponse */
        TokenResponse: {
            /** Access Token */
            access_token: string;
            /**
             * Token Type
             * @default bearer
             */
            token_type: string;
            /** Expires In */
            expires_in: number;
        };
        /** UserListResponse */
        UserListResponse: {
            /** Items */
            items: components["schemas"]["UserResponse"][];
        };
        /** UserResponse */
        UserResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /** Role */
            role: string;
            /** Is Active */
            is_active: boolean;
            /** Is Owner */
            is_owner: boolean;
            workspace: components["schemas"]["WorkspaceResponse"];
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /**
         * VerificationStatus
         * @description What rescans found out about a finding (#98). Set only by scans.
         *
         *     ``verified``: remediated, and no longer in the target's current tree.
         *     ``regressed``: was remediated, then detected in the current tree again; reopened.
         *     ``not_detected``: still open, but the latest scan did not detect it.
         * @enum {string}
         */
        VerificationStatus: "verified" | "regressed" | "not_detected";
        /** ViolatingFinding */
        ViolatingFinding: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            source: components["schemas"]["FindingSource"];
            /** Repository */
            repository: string;
            /** File Path */
            file_path: string | null;
            /** Line Number */
            line_number: number | null;
            severity: components["schemas"]["Severity"];
            /** Owner */
            owner: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** WebhookCreateRequest */
        WebhookCreateRequest: {
            /** Name */
            name: string;
            /** Url */
            url: string;
            /** Events */
            events: components["schemas"]["WebhookEvent"][];
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
        };
        /** WebhookCreatedResponse */
        WebhookCreatedResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Url */
            url: string;
            /** Events */
            events: components["schemas"]["WebhookEvent"][];
            /** Enabled */
            enabled: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Delivery At */
            last_delivery_at: string | null;
            /** Last Status Code */
            last_status_code: number | null;
            /** Last Error */
            last_error: string | null;
            /** Secret */
            secret: string;
        };
        /**
         * WebhookEvent
         * @enum {string}
         */
        WebhookEvent: "scan.completed" | "scan.failed";
        /** WebhookListResponse */
        WebhookListResponse: {
            /** Items */
            items: components["schemas"]["WebhookResponse"][];
        };
        /** WebhookResponse */
        WebhookResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Url */
            url: string;
            /** Events */
            events: components["schemas"]["WebhookEvent"][];
            /** Enabled */
            enabled: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Delivery At */
            last_delivery_at: string | null;
            /** Last Status Code */
            last_status_code: number | null;
            /** Last Error */
            last_error: string | null;
        };
        /**
         * WebhookUpdateRequest
         * @description Fields to change; omitted ones keep their value. The secret cannot be changed.
         */
        WebhookUpdateRequest: {
            /** Name */
            name?: string | null;
            /** Url */
            url?: string | null;
            /** Events */
            events?: components["schemas"]["WebhookEvent"][] | null;
            /** Enabled */
            enabled?: boolean | null;
        };
        /**
         * WorkspaceKind
         * @enum {string}
         */
        WorkspaceKind: "personal" | "team";
        /** WorkspaceResponse */
        WorkspaceResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            kind: components["schemas"]["WorkspaceKind"];
            /** Name */
            name: string;
            /** Server Access */
            server_access: boolean;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    get_version_api_v1_version_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
    list_api_keys_api_v1_api_keys_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiKeyListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The request was authenticated with an API key */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    create_api_key_api_v1_api_keys_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ApiKeyCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiKeyCreatedResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The request was authenticated with an API key */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description You already have 25 keys */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_api_key_api_v1_api_keys__key_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The request was authenticated with an API key */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description You have no key with this id */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    auth_options_api_v1_auth_options_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthOptionsResponse"];
                };
            };
        };
    };
    register_api_v1_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RegisterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
            /** @description Self-registration is disabled */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    login_api_v1_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenResponse"];
                };
            };
            /** @description The account is of the other type */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too many failed sign-in attempts; retry after the Retry-After seconds */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    /**
                     * @example {
                     *       "detail": "Too many failed sign-in attempts."
                     *     }
                     */
                    "application/json": unknown;
                };
            };
        };
    };
    get_me_api_v1_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
        };
    };
    change_password_api_v1_auth_me_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordChangeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenResponse"];
                };
            };
            /** @description The current password is wrong, or the new one is the same */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The request was authenticated with an API key */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too many failed sign-in attempts; retry after the Retry-After seconds */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    /**
                     * @example {
                     *       "detail": "Too many failed sign-in attempts."
                     *     }
                     */
                    "application/json": unknown;
                };
            };
        };
    };
    list_findings_api_v1_findings_get: {
        parameters: {
            query?: {
                limit?: number;
                offset?: number;
                severity?: components["schemas"]["Severity"] | null;
                status?: components["schemas"]["FindingStatus"] | null;
                source?: components["schemas"]["FindingSource"] | null;
                repository?: string | null;
                owner?: string | null;
                /** @description Only findings whose last liveness check had this result */
                liveness?: components["schemas"]["Liveness"] | null;
                /** @description Case-insensitive text to find in the repository, file path, owner or secret type */
                q?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_findings_api_v1_findings_export_get: {
        parameters: {
            query?: {
                severity?: components["schemas"]["Severity"] | null;
                status?: components["schemas"]["FindingStatus"] | null;
                source?: components["schemas"]["FindingSource"] | null;
                repository?: string | null;
                owner?: string | null;
                /** @description Only findings whose last liveness check had this result */
                liveness?: components["schemas"]["Liveness"] | null;
                /** @description Case-insensitive text to find in the repository, file path, owner or secret type */
                q?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Matching findings as CSV, newest first. `X-Total-Count` is the number of rows; `X-Truncated: true` if the export stopped at 100000 rows. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": unknown;
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_findings_summary_api_v1_findings_summary_get: {
        parameters: {
            query?: {
                target_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingSummaryResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_findings_trends_api_v1_findings_trends_get: {
        parameters: {
            query?: {
                days?: number;
                target_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingTrendsResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_finding_api_v1_findings__finding_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_related_findings_api_v1_findings__finding_id__related_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RelatedFindingsResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_finding_remediation_api_v1_findings__finding_id__remediation_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RemediationResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_finding_status_api_v1_findings__finding_id__status_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingStatusUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The status change is not an allowed transition */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_finding_owner_api_v1_findings__finding_id__owner_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingOwnerUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_finding_note_api_v1_findings__finding_id__notes_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingNoteCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingEventResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_finding_events_api_v1_findings__finding_id__events_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingEventListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_ai_status_api_v1_findings_ai_analysis_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AIStatusResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    get_ai_analysis_api_v1_findings__finding_id__ai_analysis_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AIAnalysisResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found, or never analysed */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    request_ai_analysis_api_v1_findings__finding_id__ai_analysis_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AIAnalysisResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Finding not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description AI analysis is turned off */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Daily limit reached, or the AI provider is rate limiting */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The model declined or answered badly */
            502: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The AI provider is unreachable or rejected the key */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    get_report_api_v1_governance_report_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GovernanceReport"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    list_policies_api_v1_governance_policies_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PolicyListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    create_policy_api_v1_governance_policies_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PolicyCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PolicyResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Name taken, or too many policies */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_recommended_policies_api_v1_governance_policies_recommended_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PolicyListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    delete_policy_api_v1_governance_policies__policy_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                policy_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Policy not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_policy_api_v1_governance_policies__policy_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                policy_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PolicyUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PolicyResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Policy not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    receive_event_api_v1_integrations__platform__events_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                platform: components["schemas"]["Platform"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlatformEventResponse"];
                };
            };
            /** @description The payload is not a valid event */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing or wrong signature */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description This integration is not configured */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The event is too large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_invites_api_v1_invites_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InviteListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    create_invite_api_v1_invites_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InviteCreatedResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The email has an account, or too many open invitations */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_invite_api_v1_invites__invite_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invite_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Invitation not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    look_up_invite_api_v1_auth_invites_lookup_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteTokenRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InviteDetailsResponse"];
                };
            };
            /** @description The invitation does not exist, was used or has expired */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    accept_invite_api_v1_auth_invites_accept_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteAcceptRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
            /** @description The invitation does not exist, was used or has expired */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The email already has an account */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_contexts_api_v1_kubernetes_contexts_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContextListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    check_connection_api_v1_kubernetes_targets__target_id__check_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                target_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionCheckResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not a Kubernetes target */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Off */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_profiles_api_v1_aws_profiles_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AwsProfilesResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    check_aws_connection_api_v1_aws_targets__target_id__check_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                target_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AwsCheckResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not an AWS target */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Off */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_plugins_api_v1_plugins_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PluginListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    list_rules_api_v1_rules_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    create_rule_api_v1_rules_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RuleCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DetectionRule"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A rule with this id exists */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_rule_api_v1_rules__rule_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rule_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DetectionRule"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_rule_api_v1_rules__rule_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rule_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Rule not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_rule_api_v1_rules__rule_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rule_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RuleUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DetectionRule"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Rule not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_scans_api_v1_scans_get: {
        parameters: {
            query?: {
                target_id?: string | null;
                status?: components["schemas"]["ScanExecutionStatus"] | null;
                limit?: number;
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_scan_api_v1_scans_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScanCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Your earlier scans have not finished yet */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    get_scan_status_api_v1_scans__scan_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scan_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanStatusResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_platform_check_api_v1_scans__scan_id__platform_check_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scan_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlatformCheckResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Scan not found, or not started by a Git platform */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_scan_api_v1_scans__scan_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scan_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScanStatusResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Scan not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Scan has already finished */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_server_settings_api_v1_settings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServerSettingsResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    list_targets_api_v1_targets_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TargetListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    register_target_api_v1_targets_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepositoryTarget"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryTarget"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_target_api_v1_targets__target_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                target_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryTarget"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_target_api_v1_targets__target_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                target_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Target not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description A scan of the target is pending or running */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_target_api_v1_targets__target_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                target_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TargetUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryTarget"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Target not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_users_api_v1_users_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    update_user_role_api_v1_users__user_id__role_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoleUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description User not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The owner cannot change their own role */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_user_api_v1_users__user_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description User not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The owner cannot remove themselves */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_webhooks_api_v1_webhooks_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookListResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    create_webhook_api_v1_webhooks_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookCreatedResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description There are already 20 webhooks */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_webhook_api_v1_webhooks__webhook_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                webhook_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Webhook not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_webhook_api_v1_webhooks__webhook_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                webhook_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Webhook not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    test_webhook_api_v1_webhooks__webhook_id__test_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                webhook_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookResponse"];
                };
            };
            /** @description Missing, invalid or expired authentication token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The user may not do this */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Webhook not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    health_check_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
}
