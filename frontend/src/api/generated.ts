// Generated from FastAPI OpenAPI via npm run api:generate.
export interface paths {
  "/api/v1/audit-logs": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Audit Trail */
    get: operations["audit_trail_api_v1_audit_logs_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Calls */
    get: operations["list_calls_api_v1_calls_get"];
    put?: never;
    /** Register */
    post: operations["register_api_v1_calls_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Call */
    get: operations["get_call_api_v1_calls__call_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/audio": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Audio
     * @description Use a bearer token or a valid same-origin recording session cookie.
     */
    get: operations["audio_api_v1_calls__call_id__audio_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/audio/session": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Mint Media Session */
    post: operations["mint_media_session_api_v1_calls__call_id__audio_session_post"];
    /** Revoke Media Session */
    delete: operations["revoke_media_session_api_v1_calls__call_id__audio_session_delete"];
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/complaints": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Call Complaints */
    get: operations["call_complaints_api_v1_calls__call_id__complaints_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/predictions": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Call Predictions */
    get: operations["call_predictions_api_v1_calls__call_id__predictions_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/processing-status": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Processing Status */
    get: operations["processing_status_api_v1_calls__call_id__processing_status_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/reprocess": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Reprocess */
    post: operations["reprocess_api_v1_calls__call_id__reprocess_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/transcripts": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Transcripts View */
    get: operations["transcripts_view_api_v1_calls__call_id__transcripts_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/{call_id}/transcripts/segments": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Page Transcript Segments */
    get: operations["page_transcript_segments_api_v1_calls__call_id__transcripts_segments_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/registration-status": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Registration Status */
    get: operations["registration_status_api_v1_calls_registration_status_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/calls/registration-status/abandon": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Abandon Registration */
    post: operations["abandon_registration_api_v1_calls_registration_status_abandon_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/complaints": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Complaints */
    get: operations["list_complaints_api_v1_complaints_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/complaints/{complaint_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Complaint */
    get: operations["get_complaint_api_v1_complaints__complaint_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/complaints/{complaint_id}/evidence": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Evidence */
    get: operations["get_evidence_api_v1_complaints__complaint_id__evidence_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/complaints/{complaint_id}/predictions": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Predictions */
    get: operations["get_predictions_api_v1_complaints__complaint_id__predictions_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/complaints/{complaint_id}/revisions": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Complaint Revisions View */
    get: operations["complaint_revisions_view_api_v1_complaints__complaint_id__revisions_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/complaints/{complaint_id}/revisions/page": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Page Complaint Revisions */
    get: operations["page_complaint_revisions_api_v1_complaints__complaint_id__revisions_page_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/customers": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Customers */
    get: operations["list_customers_api_v1_customers_get"];
    put?: never;
    /** Create Customer */
    post: operations["create_customer_api_v1_customers_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/customers/{customer_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Customer */
    get: operations["get_customer_api_v1_customers__customer_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    /** Change Customer */
    patch: operations["change_customer_api_v1_customers__customer_id__patch"];
    trace?: never;
  };
  "/api/v1/dashboard": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Dashboard */
    get: operations["dashboard_api_v1_dashboard_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/departments": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Departments */
    get: operations["list_departments_api_v1_departments_get"];
    put?: never;
    /** Create Department */
    post: operations["create_department_api_v1_departments_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/departments/{department_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Department */
    get: operations["get_department_api_v1_departments__department_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    /** Change Department */
    patch: operations["change_department_api_v1_departments__department_id__patch"];
    trace?: never;
  };
  "/api/v1/jobs": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Jobs */
    get: operations["list_jobs_api_v1_jobs_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/jobs/{job_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Job */
    get: operations["get_job_api_v1_jobs__job_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/jobs/{job_id}/cancel": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Cancel */
    post: operations["cancel_api_v1_jobs__job_id__cancel_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/jobs/{job_id}/retry": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Retry */
    post: operations["retry_api_v1_jobs__job_id__retry_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/jobs/{job_id}/stages": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Stages */
    get: operations["get_stages_api_v1_jobs__job_id__stages_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Reviews */
    get: operations["list_reviews_api_v1_reviews_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Review */
    get: operations["get_review_api_v1_reviews__review_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/approve": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Approve */
    post: operations["approve_api_v1_reviews__review_id__approve_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/assign": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Assign Reviewer */
    post: operations["assign_reviewer_api_v1_reviews__review_id__assign_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/correct": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Correct */
    post: operations["correct_api_v1_reviews__review_id__correct_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/eligible-issues": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Page Review Issues */
    get: operations["page_review_issues_api_v1_reviews__review_id__eligible_issues_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/eligible-reviewers": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Eligible Reviewers */
    get: operations["list_eligible_reviewers_api_v1_reviews__review_id__eligible_reviewers_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/history": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Page Review History */
    get: operations["page_review_history_api_v1_reviews__review_id__history_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/receipt": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Review Receipt */
    get: operations["review_receipt_api_v1_reviews__review_id__receipt_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/reject": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Reject */
    post: operations["reject_api_v1_reviews__review_id__reject_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/reviews/{review_id}/workspace": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Review Workspace */
    get: operations["review_workspace_api_v1_reviews__review_id__workspace_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/routing-policies": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Policies */
    get: operations["list_policies_api_v1_routing_policies_get"];
    put?: never;
    /** Create Policy */
    post: operations["create_policy_api_v1_routing_policies_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/routing-policies/{policy_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Policy */
    get: operations["get_policy_api_v1_routing_policies__policy_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/routing-policies/{policy_id}/activate": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Activate Policy */
    post: operations["activate_policy_api_v1_routing_policies__policy_id__activate_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Tickets */
    get: operations["list_tickets_api_v1_tickets_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Ticket */
    get: operations["get_ticket_api_v1_tickets__ticket_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    /** Edit Ticket */
    patch: operations["edit_ticket_api_v1_tickets__ticket_id__patch"];
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}/assign": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Assign Ticket */
    post: operations["assign_ticket_api_v1_tickets__ticket_id__assign_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}/complaints": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Page Ticket Complaints */
    get: operations["page_ticket_complaints_api_v1_tickets__ticket_id__complaints_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}/eligible-assignees": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Ticket Assignees */
    get: operations["ticket_assignees_api_v1_tickets__ticket_id__eligible_assignees_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}/history": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Ticket History */
    get: operations["get_ticket_history_api_v1_tickets__ticket_id__history_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}/history/page": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Page Ticket History */
    get: operations["page_ticket_history_api_v1_tickets__ticket_id__history_page_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}/transition": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Transition Ticket */
    post: operations["transition_ticket_api_v1_tickets__ticket_id__transition_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/tickets/{ticket_id}/workspace": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Ticket Workspace */
    get: operations["ticket_workspace_api_v1_tickets__ticket_id__workspace_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/users": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** List Users */
    get: operations["list_users_api_v1_users_get"];
    put?: never;
    /** Enroll User */
    post: operations["enroll_user_api_v1_users_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/users/{user_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get User */
    get: operations["get_user_api_v1_users__user_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    /** Change User */
    patch: operations["change_user_api_v1_users__user_id__patch"];
    trace?: never;
  };
  "/api/v1/users/me": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Me */
    get: operations["me_api_v1_users_me_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/health/live": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Live */
    get: operations["live_health_live_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/health/ready": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Ready */
    get: operations["ready_health_ready_get"];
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
    /** AlignmentView */
    AlignmentView: {
      /**
       * Extraction Id
       * Format: uuid
       */
      extraction_id: string;
      /** Primary */
      primary: string | null;
      /** Reason */
      reason: string | null;
      runtime?: components["schemas"]["RuntimeInfo"] | null;
      /** Score */
      score: number | null;
      /** Scores */
      scores?: [string, number][];
      /**
       * Source
       * @enum {string}
       */
      source: "fixture" | "rerun" | "reused" | "unavailable";
      /** Supporting */
      supporting: string[];
      /** Valid Evidence */
      valid_evidence: boolean;
    };
    /** ArtifactInfo */
    ArtifactInfo: {
      /**
       * Artifact Id
       * Format: uuid
       */
      artifact_id: string;
      /** Contract Version */
      contract_version: string;
      /** Execution Ms */
      execution_ms?: number | null;
      /** Model */
      model?: string | null;
      /** Model Revision */
      model_revision?: string | null;
      /** Model Version */
      model_version?: string | null;
      runtime?: components["schemas"]["RuntimeInfo"] | null;
      /** Synthetic */
      synthetic: boolean;
    };
    /** AssigneeChoice */
    AssigneeChoice: {
      /** Display Name */
      display_name: string | null;
      /**
       * Id
       * Format: uuid
       */
      id: string;
    };
    /** Assignment */
    Assignment: {
      /** Assignee Id */
      assignee_id: string | null;
      /** Expected Version */
      expected_version: number;
      /** Reason */
      reason: string;
    };
    /** AssignmentView */
    AssignmentView: {
      /** Active */
      active: boolean;
      /** Code */
      code: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Name */
      name: string;
      /**
       * Role
       * @enum {string}
       */
      role: "PRIMARY" | "SUPPORTING";
    };
    /** AuditEvent */
    AuditEvent: {
      /** Action */
      action: string;
      /** Actor Id */
      actor_id: string | null;
      /** Correlation Id */
      correlation_id: string | null;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Resource Id */
      resource_id: string | null;
      /** Resource Type */
      resource_type: string;
    };
    /** Call */
    Call: {
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Customer Id */
      customer_id: string | null;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      latest_job?: components["schemas"]["JobBrief"] | null;
      /**
       * Recorded At
       * Format: date-time
       */
      recorded_at: string;
      /**
       * Registered At
       * Format: date-time
       */
      registered_at: string;
      /**
       * Source Id
       * Format: uuid
       */
      source_id: string;
    };
    /** CallSummaryView */
    CallSummaryView: {
      artifact: components["schemas"]["ArtifactInfo"];
      /** Highlights */
      highlights: string[];
      /** Prompt Version */
      prompt_version: string | null;
    };
    /** ChangeUser */
    ChangeUser: {
      /**
       * Active
       * @default true
       */
      active: boolean;
      /** Departments */
      departments?: string[];
      /** Display Name */
      display_name?: string | null;
      /** Expected Version */
      expected_version: number;
      /** Roles */
      roles: string[];
      /** Sources */
      sources?: string[];
    };
    /** ClassificationView */
    ClassificationView: {
      artifact: components["schemas"]["ArtifactInfo"];
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Kind */
      kind: string;
      /** Outcome */
      outcome: string;
      /** Primary */
      primary?: string | null;
      /** Requires Review */
      requires_review: boolean;
      /** Scores */
      scores: [string, number][];
    };
    /** Complaint */
    Complaint: {
      /** Approved */
      approved: boolean;
      /**
       * Call Id
       * Format: uuid
       */
      call_id: string;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /**
       * Extraction Id
       * Format: uuid
       */
      extraction_id: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Issue Id */
      issue_id: string | null;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /** Resolution */
      resolution: string;
      /** Summary */
      summary: string | null;
      /** Title */
      title: string;
      /**
       * Transcript Id
       * Format: uuid
       */
      transcript_id: string;
    };
    /** ComplaintReference */
    ComplaintReference: {
      /**
       * Id
       * Format: uuid
       */
      id: string;
    };
    /** Correction */
    Correction: {
      /**
       * Disposition
       * @default new
       * @enum {string}
       */
      disposition: "new" | "link" | "distinct" | "no_ticket";
      /** Evidence */
      evidence: components["schemas"]["Evidence"][];
      /** Expected Version */
      expected_version: number;
      /** Issue Id */
      issue_id?: string | null;
      /** Primary */
      primary?: string | null;
      /**
       * Priority
       * @default 2
       */
      priority: number;
      /** Reason */
      reason: string;
      /** Requested Action */
      requested_action?: string | null;
      /**
       * Resolved
       * @default false
       */
      resolved: boolean;
      /**
       * Supporting
       * @default []
       */
      supporting: string[];
      /** Title */
      title: string;
    };
    /** Counts */
    Counts: {
      /** Daily */
      daily: components["schemas"]["DailyCount"][];
      /** States */
      states: {
        [key: string]: number;
      };
      /** Total */
      total: number;
    };
    /** Customer */
    Customer: {
      /** Archived At */
      archived_at: string | null;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Display Name */
      display_name: string;
      /** External Id */
      external_id: string | null;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Metadata */
      metadata: {
        [key: string]: string;
      };
      /**
       * Source Id
       * Format: uuid
       */
      source_id: string;
      /**
       * Updated At
       * Format: date-time
       */
      updated_at: string;
      /** Version */
      version: number;
    };
    /** CustomerChange */
    CustomerChange: {
      /** Archived */
      archived?: boolean | null;
      /** Display Name */
      display_name?: string | null;
      /** Expected Version */
      expected_version: number;
      /** Metadata */
      metadata?: {
        [key: string]: string;
      } | null;
    };
    /** CustomerCreate */
    CustomerCreate: {
      /** Display Name */
      display_name: string;
      /** External Id */
      external_id?: string | null;
      /** Metadata */
      metadata?: {
        [key: string]: string;
      };
      /**
       * Source Id
       * Format: uuid
       * @default 7d295cdf-9df7-48ad-b032-827f503e7138
       */
      source_id: string;
    };
    /** DailyCount */
    DailyCount: {
      /** Count */
      count: number;
      /**
       * Day
       * Format: date
       */
      day: string;
    };
    /** Dashboard */
    Dashboard: {
      calls?: components["schemas"]["Counts"] | null;
      complaints?: components["schemas"]["Counts"] | null;
      /**
       * Date From
       * Format: date
       */
      date_from: string;
      /**
       * Date To
       * Format: date
       */
      date_to: string;
      /** My Tickets */
      my_tickets: number;
      reviews?: components["schemas"]["Counts"] | null;
      tickets: components["schemas"]["Counts"];
      /**
       * Timezone
       * @default Asia/Tehran
       */
      timezone: string;
      /** Unassigned Tickets */
      unassigned_tickets: number;
      /**
       * Window Before
       * Format: date-time
       */
      window_before: string;
      /**
       * Window From
       * Format: date-time
       */
      window_from: string;
      /** Workload */
      workload: components["schemas"]["Workload"][];
    };
    /** Department */
    Department: {
      /** Active */
      active: boolean;
      /** Code */
      code: string;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Description */
      description: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Name */
      name: string;
      /** Responsibilities */
      responsibilities: string;
      /** Routing Instructions */
      routing_instructions: string;
      /**
       * Updated At
       * Format: date-time
       */
      updated_at: string;
      /** Version */
      version: number;
    };
    /** DepartmentChange */
    DepartmentChange: {
      /** Active */
      active?: boolean | null;
      /** Description */
      description?: string | null;
      /** Expected Version */
      expected_version: number;
      /** Name */
      name?: string | null;
      /** Responsibilities */
      responsibilities?: string | null;
      /** Routing Instructions */
      routing_instructions?: string | null;
    };
    /** DepartmentChoice */
    DepartmentChoice: {
      /** Code */
      code: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Name */
      name: string;
    };
    /** DepartmentCreate */
    DepartmentCreate: {
      /**
       * Active
       * @default true
       */
      active: boolean;
      /** Code */
      code: string;
      /** Description */
      description: string;
      /** Name */
      name: string;
      /** Responsibilities */
      responsibilities: string;
      /** Routing Instructions */
      routing_instructions: string;
    };
    /** Disposition */
    Disposition: {
      /**
       * Disposition
       * @default new
       * @enum {string}
       */
      disposition: "new" | "link" | "distinct" | "no_ticket";
      /** Expected Version */
      expected_version: number;
      /** Issue Id */
      issue_id?: string | null;
      /** Reason */
      reason: string;
    };
    /** EnrollUser */
    EnrollUser: {
      /**
       * Access Token
       * Format: password
       */
      access_token: string;
      /**
       * Active
       * @default true
       */
      active: boolean;
      /** Departments */
      departments?: string[];
      /** Display Name */
      display_name?: string | null;
      /** Roles */
      roles: string[];
      /** Sources */
      sources?: string[];
    };
    /** ErrorBody */
    ErrorBody: {
      /** Code */
      code: string;
      /** Details */
      details: {
        [key: string]: unknown;
      };
      /** Message */
      message: string;
      /** Request Id */
      request_id: string;
    };
    /** ErrorResponse */
    ErrorResponse: {
      error: components["schemas"]["ErrorBody"];
    };
    /** Evidence */
    Evidence: {
      /** End */
      end: number;
      /**
       * Segment Id
       * Format: uuid
       */
      segment_id: string;
      /** Start */
      start: number;
    };
    /** Excerpt */
    Excerpt: {
      /** End Ms */
      end_ms: number;
      /** End Offset */
      end_offset: number | null;
      /**
       * Segment Id
       * Format: uuid
       */
      segment_id: string;
      /** Start Ms */
      start_ms: number;
      /** Start Offset */
      start_offset: number | null;
      /** Text */
      text: string;
    };
    /** HTTPValidationError */
    HTTPValidationError: {
      /** Detail */
      detail?: components["schemas"]["ValidationError"][];
    };
    /** IssueChoice */
    IssueChoice: {
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Number */
      number: number;
      /**
       * Ticket Id
       * Format: uuid
       */
      ticket_id: string;
    };
    /** Job */
    Job: {
      /**
       * Call Id
       * Format: uuid
       */
      call_id: string;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Error Code */
      error_code: string | null;
      /** Finished At */
      finished_at: string | null;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Run Number */
      run_number: number;
      /** Started At */
      started_at: string | null;
      /** State */
      state: string;
      /** Version */
      version: number;
    };
    /** JobBrief */
    JobBrief: {
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Run Number */
      run_number: number;
      /** State */
      state: string;
      /** Version */
      version: number;
    };
    /** JobCommand */
    JobCommand: {
      /** Expected Version */
      expected_version: number;
      /** Reason */
      reason: string;
    };
    /** LegacyTranscript */
    LegacyTranscript: {
      /**
       * Artifact Id
       * Format: uuid
       */
      artifact_id: string;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Duration Ms */
      duration_ms: number;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /** Language */
      language: string;
      /** Normalized Text */
      normalized_text: string;
      /** Original Text */
      original_text: string;
      /** Segments */
      segments: components["schemas"]["LegacyTranscriptSegment"][];
      /** Synthetic */
      synthetic: boolean;
    };
    /** LegacyTranscriptSegment */
    LegacyTranscriptSegment: {
      /** Confidence */
      confidence: number | null;
      /** End Ms */
      end_ms: number;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Ordinal */
      ordinal: number;
      /** Original Text */
      original_text: string;
      /** Speaker */
      speaker: string | null;
      /** Speaker Role */
      speaker_role: string | null;
      /** Start Ms */
      start_ms: number;
      /**
       * Transcript Id
       * Format: uuid
       */
      transcript_id: string;
    };
    /** MediaSession */
    MediaSession: {
      /** Expires In */
      expires_in: number;
    };
    /** Page[AuditEvent] */
    Page_AuditEvent_: {
      /** Items */
      items: components["schemas"]["AuditEvent"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Call] */
    Page_Call_: {
      /** Items */
      items: components["schemas"]["Call"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Complaint] */
    Page_Complaint_: {
      /** Items */
      items: components["schemas"]["Complaint"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[ComplaintReference] */
    Page_ComplaintReference_: {
      /** Items */
      items: components["schemas"]["ComplaintReference"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Customer] */
    Page_Customer_: {
      /** Items */
      items: components["schemas"]["Customer"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Department] */
    Page_Department_: {
      /** Items */
      items: components["schemas"]["Department"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[IssueChoice] */
    Page_IssueChoice_: {
      /** Items */
      items: components["schemas"]["IssueChoice"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Job] */
    Page_Job_: {
      /** Items */
      items: components["schemas"]["Job"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Policy] */
    Page_Policy_: {
      /** Items */
      items: components["schemas"]["Policy"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Review] */
    Page_Review_: {
      /** Items */
      items: components["schemas"]["Review"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[ReviewHistory] */
    Page_ReviewHistory_: {
      /** Items */
      items: components["schemas"]["ReviewHistory"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[RevisionView] */
    Page_RevisionView_: {
      /** Items */
      items: components["schemas"]["RevisionView"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[Ticket] */
    Page_Ticket_: {
      /** Items */
      items: components["schemas"]["Ticket"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Page[TicketHistoryItem] */
    Page_TicketHistoryItem_: {
      /** Items */
      items: components["schemas"]["TicketHistoryItem"][];
      /** Next Cursor */
      next_cursor: string | null;
    };
    /** Policy */
    Policy: {
      /** Active */
      active: boolean;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Revision */
      revision: number;
      /** Snapshot */
      snapshot: {
        [key: string]: unknown;
      };
    };
    /** PolicyCreate */
    PolicyCreate: {
      /** Department Codes */
      department_codes: string[];
      /** Name */
      name: string;
      /** Threshold */
      threshold: number;
    };
    /** ProposalView */
    ProposalView: {
      /** Primary */
      primary: string | null;
      /** Priority */
      priority: number;
      /** Requested Action */
      requested_action: string | null;
      /** Resolved */
      resolved: boolean;
      /** Score */
      score: number | null;
      /** Supporting */
      supporting: string[];
      /** Title */
      title: string;
    };
    /** Registration */
    Registration: {
      /**
       * Call Id
       * Format: uuid
       */
      call_id: string;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /**
       * Message
       * @default Recording accepted for asynchronous processing.
       */
      message: string;
      /**
       * Status
       * @default queued
       * @constant
       */
      status: "queued";
    };
    /** RegistrationAbandoned */
    RegistrationAbandoned: {
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      status: "abandoned";
    };
    /** RegistrationAccepted */
    RegistrationAccepted: {
      registration: components["schemas"]["Registration"];
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      status: "accepted";
    };
    /** RegistrationInProgress */
    RegistrationInProgress: {
      /** Retry After Seconds */
      retry_after_seconds: number;
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      status: "in_progress";
    };
    /** RegistrationRetryable */
    RegistrationRetryable: {
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      status: "retryable";
    };
    /** ReprocessResult */
    ReprocessResult: {
      /**
       * Call Id
       * Format: uuid
       */
      call_id: string;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /**
       * Parent Job Id
       * Format: uuid
       */
      parent_job_id: string;
      /**
       * Status
       * @default queued
       * @constant
       */
      status: "queued";
    };
    /** Review */
    Review: {
      /** Complaint Id */
      complaint_id: string | null;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /** Reason Code */
      reason_code: string;
      /** Reviewer Id */
      reviewer_id: string | null;
      /** State */
      state: string;
      /** Version */
      version: number;
    };
    /** ReviewerAssignment */
    ReviewerAssignment: {
      /** Expected Version */
      expected_version: number;
      /** Reason */
      reason: string;
      /** Reviewer Id */
      reviewer_id: string | null;
    };
    /** ReviewerChoice */
    ReviewerChoice: {
      /** Display Name */
      display_name: string | null;
      /**
       * Id
       * Format: uuid
       */
      id: string;
    };
    /** ReviewHistory */
    ReviewHistory: {
      /** Action */
      action: string;
      /**
       * Actor Id
       * Format: uuid
       */
      actor_id: string;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Reason */
      reason: string;
      /** Ticket Id */
      ticket_id: string | null;
    };
    /** ReviewReceipt */
    ReviewReceipt: {
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /**
       * State
       * @enum {string}
       */
      state: "APPROVED" | "CORRECTED" | "REJECTED";
      /** Version */
      version: number;
    };
    /** ReviewWorkspace */
    ReviewWorkspace: {
      /** Allowed Actions */
      allowed_actions: ("assign" | "approve" | "correct" | "reject")[];
      /** Call Id */
      call_id: string | null;
      /** Departments */
      departments: components["schemas"]["DepartmentChoice"][];
      /** Dispositions */
      dispositions: ("new" | "link" | "distinct" | "no_ticket")[];
      /** Evidence */
      evidence: components["schemas"]["Excerpt"][];
      /** History */
      history: components["schemas"]["ReviewHistory"][];
      /** Issues */
      issues: components["schemas"]["IssueChoice"][];
      proposal: components["schemas"]["ProposalView"] | null;
      review: components["schemas"]["Review"];
      /** Transcript Id */
      transcript_id: string | null;
    };
    /** RevisionView */
    RevisionView: {
      /** Actor Id */
      actor_id?: string | null;
      /** Approved */
      approved: boolean;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Evidence */
      evidence: components["schemas"]["Excerpt"][];
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Requested Action */
      requested_action: string | null;
      /** Resolution */
      resolution: string;
      /** Revision */
      revision: number;
      /** Summary */
      summary: string | null;
      /** Title */
      title: string;
      /**
       * Transcript Id
       * Format: uuid
       */
      transcript_id: string;
    };
    /** RunPredictions */
    RunPredictions: {
      /** Alignment */
      alignment?: components["schemas"]["AlignmentView"][];
      /** Alignment Id */
      alignment_id?: string | null;
      classification?: components["schemas"]["ClassificationView"] | null;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /**
       * Policy Id
       * Format: uuid
       */
      policy_id: string;
      /** Route Reason */
      route_reason?: string | null;
      summary?: components["schemas"]["CallSummaryView"] | null;
      /**
       * Summary Status
       * @default unavailable
       * @enum {string}
       */
      summary_status:
        | "pending"
        | "available"
        | "no_speech"
        | "withheld"
        | "failed"
        | "unavailable";
      /** Synthetic */
      synthetic: boolean;
      /** Transcript Id */
      transcript_id: string | null;
    };
    /** RuntimeInfo */
    RuntimeInfo: {
      /** Device */
      device?: string | null;
      /** Inference Seconds */
      inference_seconds?: number | null;
      /** Precision */
      precision?: string | null;
    };
    /** SelectedTranscript */
    SelectedTranscript: {
      artifact: components["schemas"]["ArtifactInfo"];
      /** Duration Ms */
      duration_ms: number;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /** Original Text */
      original_text: string;
      /** Segments */
      segments: components["schemas"]["TranscriptSegmentView"][];
      /** Synthetic */
      synthetic: boolean;
    };
    /** Stage */
    Stage: {
      /** Attempt Count */
      attempt_count: number;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Due At */
      due_at: string | null;
      /** Error Code */
      error_code: string | null;
      /** Generation */
      generation: number;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Name */
      name: string;
      /** Retry Epoch */
      retry_epoch: number;
      /** State */
      state: string;
    };
    /** Ticket */
    Ticket: {
      /** Assignee Id */
      assignee_id: string | null;
      /**
       * Call Id
       * Format: uuid
       */
      call_id: string;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /**
       * Issue Id
       * Format: uuid
       */
      issue_id: string;
      /** Number */
      number: number;
      /** Priority */
      priority: number;
      /** State */
      state: string;
      /**
       * Updated At
       * Format: date-time
       */
      updated_at: string;
      /** Version */
      version: number;
    };
    /** TicketHistoryItem */
    TicketHistoryItem: {
      /** Action */
      action: string;
      /** Actor Id */
      actor_id?: string | null;
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /** Details */
      details?: {
        [key: string]: unknown;
      } | null;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Previous State */
      previous_state: string | null;
      /** Reason */
      reason?: string | null;
      /** State */
      state: string;
    };
    /** TicketPatch */
    TicketPatch: {
      /** Expected Version */
      expected_version: number;
      /** Primary */
      primary?: string | null;
      /** Priority */
      priority?: number | null;
      /** Reason */
      reason: string;
      /** Supporting */
      supporting?: string[] | null;
    };
    /** TicketWorkspace */
    TicketWorkspace: {
      /** Allowed Transitions */
      allowed_transitions: (
        | "OPEN"
        | "ASSIGNED"
        | "IN_PROGRESS"
        | "WAITING_FOR_CUSTOMER"
        | "RESOLVED"
        | "CLOSED"
        | "REJECTED"
      )[];
      assignee: components["schemas"]["AssigneeChoice"] | null;
      /** Can Assign */
      can_assign: boolean;
      /** Can Edit */
      can_edit: boolean;
      /** Departments */
      departments: components["schemas"]["AssignmentView"][];
      /** Related Complaints */
      related_complaints: string[];
      ticket: components["schemas"]["Ticket"];
    };
    /** TranscriptHeader */
    TranscriptHeader: {
      artifact: components["schemas"]["ArtifactInfo"];
      /** Duration Ms */
      duration_ms: number;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /**
       * Job Id
       * Format: uuid
       */
      job_id: string;
      /** Synthetic */
      synthetic: boolean;
    };
    /** TranscriptPage */
    TranscriptPage: {
      /** Items */
      items: components["schemas"]["TranscriptSegmentView"][];
      /** Next Cursor */
      next_cursor: string | null;
      transcript: components["schemas"]["TranscriptHeader"] | null;
    };
    /** TranscriptSegmentView */
    TranscriptSegmentView: {
      /** End Ms */
      end_ms: number;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Ordinal */
      ordinal: number;
      /** Original Text */
      original_text: string;
      /** Start Ms */
      start_ms: number;
      /** Time Source */
      time_source?: ("whisper_timestamp" | "window_bound") | null;
    };
    /** Transition */
    Transition: {
      /** Expected Version */
      expected_version: number;
      /** Reason */
      reason: string;
      /**
       * State
       * @enum {string}
       */
      state:
        | "OPEN"
        | "ASSIGNED"
        | "IN_PROGRESS"
        | "WAITING_FOR_CUSTOMER"
        | "RESOLVED"
        | "CLOSED"
        | "REJECTED";
    };
    /** UserAccess */
    UserAccess: {
      /** Departments */
      departments: string[];
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Roles */
      roles: string[];
      /** Sources */
      sources: string[];
    };
    /** UserRecord */
    UserRecord: {
      /** Active */
      active: boolean;
      /** Departments */
      departments: string[];
      /** Display Name */
      display_name: string | null;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Issuer */
      issuer: string;
      /** Roles */
      roles: string[];
      /** Sources */
      sources: string[];
      /** Subject */
      subject: string;
      /** Version */
      version: number;
    };
    /** ValidationError */
    ValidationError: {
      /** Context */
      ctx?: Record<string, never>;
      /** Input */
      input?: unknown;
      /** Location */
      loc: (string | number)[];
      /** Message */
      msg: string;
      /** Error Type */
      type: string;
    };
    /** Versioned */
    Versioned: {
      /** Expected Version */
      expected_version: number;
      /** Reason */
      reason: string;
    };
    /** Workload */
    Workload: {
      /**
       * Department Id
       * Format: uuid
       */
      department_id: string;
      /** Name */
      name: string;
      /** Primary */
      primary: number;
      /** Supporting */
      supporting: number;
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
  audit_trail_api_v1_audit_logs_get: {
    parameters: {
      query?: {
        action?: string | null;
        cursor?: string | null;
        limit?: number;
        resource_id?: string | null;
        resource_type?: string | null;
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
          "application/json": components["schemas"]["Page_AuditEvent_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_calls_api_v1_calls_get: {
    parameters: {
      query?: {
        before?: string | null;
        call_id?: string | null;
        cursor?: string | null;
        customer_id?: string | null;
        department_id?: string | null;
        limit?: number;
        since?: string | null;
        sort?: ("oldest" | "newest") | null;
        source_id?: string | null;
        state?: string | null;
        until?: string | null;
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
          "application/json": components["schemas"]["Page_Call_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  register_api_v1_calls_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "multipart/form-data": {
          /** Format: binary */
          audio: string;
          /** Format: uuid */
          customer_id?: string;
          external_call_id?: string;
          /** Format: date-time */
          recorded_at: string;
          scenario?: string;
        };
      };
    };
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Registration"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          "Retry-After"?: string;
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request Entity Too Large */
      413: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Too Many Requests */
      429: {
        headers: {
          "Retry-After"?: string;
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Service Unavailable */
      503: {
        headers: {
          "Retry-After"?: string;
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_call_api_v1_calls__call_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        call_id: string;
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
          "application/json": components["schemas"]["Call"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  audio_api_v1_calls__call_id__audio_get: {
    parameters: {
      query?: {
        player?: string | null;
      };
      header?: {
        Range?: string;
      };
      path: {
        call_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Original recording */
      200: {
        headers: {
          "Accept-Ranges"?: "bytes";
          [name: string]: unknown;
        };
        content: {
          "audio/flac": string;
          "audio/mp4": string;
          "audio/mpeg": string;
          "audio/ogg": string;
          "audio/wav": string;
        };
      };
      /** @description Original recording byte range */
      206: {
        headers: {
          "Accept-Ranges"?: "bytes";
          /** @description HTTP byte range */
          "Content-Range"?: string;
          [name: string]: unknown;
        };
        content: {
          "audio/flac": string;
          "audio/mp4": string;
          "audio/mpeg": string;
          "audio/ogg": string;
          "audio/wav": string;
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Range unavailable */
      416: {
        headers: {
          /** @description HTTP byte range */
          "Content-Range"?: string;
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Service Unavailable */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  mint_media_session_api_v1_calls__call_id__audio_session_post: {
    parameters: {
      query?: {
        player?: string | null;
      };
      header?: never;
      path: {
        call_id: string;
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
          "application/json": components["schemas"]["MediaSession"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  revoke_media_session_api_v1_calls__call_id__audio_session_delete: {
    parameters: {
      query?: {
        player?: string | null;
      };
      header?: never;
      path: {
        call_id: string;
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
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  call_complaints_api_v1_calls__call_id__complaints_get: {
    parameters: {
      query?: {
        cursor?: string | null;
        job_id?: string | null;
        limit?: number;
      };
      header?: never;
      path: {
        call_id: string;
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
          "application/json": components["schemas"]["Page_Complaint_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  call_predictions_api_v1_calls__call_id__predictions_get: {
    parameters: {
      query: {
        job_id: string;
      };
      header?: never;
      path: {
        call_id: string;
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
          "application/json": components["schemas"]["RunPredictions"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  processing_status_api_v1_calls__call_id__processing_status_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        call_id: string;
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
          "application/json": {
            [key: string]: string;
          };
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  reprocess_api_v1_calls__call_id__reprocess_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        call_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["Versioned"];
      };
    };
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ReprocessResult"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Service Unavailable */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  transcripts_view_api_v1_calls__call_id__transcripts_get: {
    parameters: {
      query?: {
        job_id?: string | null;
      };
      header?: never;
      path: {
        call_id: string;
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
          "application/json":
            | components["schemas"]["SelectedTranscript"][]
            | components["schemas"]["LegacyTranscript"][];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  page_transcript_segments_api_v1_calls__call_id__transcripts_segments_get: {
    parameters: {
      query: {
        cursor?: string | null;
        job_id: string;
        limit?: number;
        start_segment_id?: string | null;
      };
      header?: never;
      path: {
        call_id: string;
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
          "application/json": components["schemas"]["TranscriptPage"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  registration_status_api_v1_calls_registration_status_get: {
    parameters: {
      query: {
        client_reference: string;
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
          "application/json":
            | components["schemas"]["RegistrationAccepted"]
            | components["schemas"]["RegistrationInProgress"]
            | components["schemas"]["RegistrationRetryable"]
            | components["schemas"]["RegistrationAbandoned"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  abandon_registration_api_v1_calls_registration_status_abandon_post: {
    parameters: {
      query: {
        client_reference: string;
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
          "application/json":
            | components["schemas"]["RegistrationAccepted"]
            | components["schemas"]["RegistrationInProgress"]
            | components["schemas"]["RegistrationAbandoned"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Too Many Requests */
      429: {
        headers: {
          "Retry-After"?: string;
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Service Unavailable */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_complaints_api_v1_complaints_get: {
    parameters: {
      query?: {
        call_id?: string | null;
        created_before?: string | null;
        created_since?: string | null;
        cursor?: string | null;
        department_id?: string | null;
        job_id?: string | null;
        latest_run?: boolean;
        limit?: number;
        resolution?: string | null;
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
          "application/json": components["schemas"]["Page_Complaint_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_complaint_api_v1_complaints__complaint_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        complaint_id: string;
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
          "application/json": components["schemas"]["Complaint"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_evidence_api_v1_complaints__complaint_id__evidence_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        complaint_id: string;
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
          "application/json": {
            [key: string]: unknown;
          }[];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_predictions_api_v1_complaints__complaint_id__predictions_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        complaint_id: string;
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
          "application/json": {
            [key: string]: unknown;
          }[];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  complaint_revisions_view_api_v1_complaints__complaint_id__revisions_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        complaint_id: string;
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
          "application/json": components["schemas"]["RevisionView"][];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  page_complaint_revisions_api_v1_complaints__complaint_id__revisions_page_get: {
    parameters: {
      query?: {
        cursor?: string | null;
        limit?: number;
        sort?: "oldest" | "newest";
      };
      header?: never;
      path: {
        complaint_id: string;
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
          "application/json": components["schemas"]["Page_RevisionView_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_customers_api_v1_customers_get: {
    parameters: {
      query?: {
        active?: boolean | null;
        cursor?: string | null;
        limit?: number;
        source_id?: string | null;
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
          "application/json": components["schemas"]["Page_Customer_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  create_customer_api_v1_customers_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["CustomerCreate"];
      };
    };
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Customer"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_customer_api_v1_customers__customer_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        customer_id: string;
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
          "application/json": components["schemas"]["Customer"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  change_customer_api_v1_customers__customer_id__patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        customer_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["CustomerChange"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Customer"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  dashboard_api_v1_dashboard_get: {
    parameters: {
      query?: {
        date_from?: string | null;
        date_to?: string | null;
        department_id?: string | null;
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
          "application/json": components["schemas"]["Dashboard"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_departments_api_v1_departments_get: {
    parameters: {
      query?: {
        active?: boolean | null;
        cursor?: string | null;
        limit?: number;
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
          "application/json": components["schemas"]["Page_Department_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  create_department_api_v1_departments_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["DepartmentCreate"];
      };
    };
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Department"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_department_api_v1_departments__department_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        department_id: string;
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
          "application/json": components["schemas"]["Department"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  change_department_api_v1_departments__department_id__patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        department_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["DepartmentChange"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Department"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_jobs_api_v1_jobs_get: {
    parameters: {
      query?: {
        call_id?: string | null;
        cursor?: string | null;
        limit?: number;
        state?: string | null;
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
          "application/json": components["schemas"]["Page_Job_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_job_api_v1_jobs__job_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        job_id: string;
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
          "application/json": components["schemas"]["Job"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  cancel_api_v1_jobs__job_id__cancel_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        job_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["JobCommand"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Job"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  retry_api_v1_jobs__job_id__retry_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        job_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["JobCommand"];
      };
    };
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Job"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Service Unavailable */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_stages_api_v1_jobs__job_id__stages_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        job_id: string;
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
          "application/json": components["schemas"]["Stage"][];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_reviews_api_v1_reviews_get: {
    parameters: {
      query?: {
        created_before?: string | null;
        created_since?: string | null;
        cursor?: string | null;
        department_id?: string | null;
        job_id?: string | null;
        limit?: number;
        reason_code?: string | null;
        state?: string | null;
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
          "application/json": components["schemas"]["Page_Review_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_review_api_v1_reviews__review_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        review_id: string;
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
          "application/json": {
            [key: string]: unknown;
          };
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  approve_api_v1_reviews__review_id__approve_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        review_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["Disposition"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Review"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  assign_reviewer_api_v1_reviews__review_id__assign_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        review_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["ReviewerAssignment"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Review"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  correct_api_v1_reviews__review_id__correct_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        review_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["Correction"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Review"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  page_review_issues_api_v1_reviews__review_id__eligible_issues_get: {
    parameters: {
      query?: {
        cursor?: string | null;
        limit?: number;
      };
      header?: never;
      path: {
        review_id: string;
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
          "application/json": components["schemas"]["Page_IssueChoice_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_eligible_reviewers_api_v1_reviews__review_id__eligible_reviewers_get: {
    parameters: {
      query?: {
        after?: string | null;
        limit?: number;
      };
      header?: never;
      path: {
        review_id: string;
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
          "application/json": components["schemas"]["ReviewerChoice"][];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  page_review_history_api_v1_reviews__review_id__history_get: {
    parameters: {
      query?: {
        cursor?: string | null;
        limit?: number;
      };
      header?: never;
      path: {
        review_id: string;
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
          "application/json": components["schemas"]["Page_ReviewHistory_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  review_receipt_api_v1_reviews__review_id__receipt_get: {
    parameters: {
      query: {
        action: "approve" | "correct" | "reject";
      };
      header: {
        "idempotency-key": string;
      };
      path: {
        review_id: string;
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
          "application/json": components["schemas"]["ReviewReceipt"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  reject_api_v1_reviews__review_id__reject_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        review_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["Versioned"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Review"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  review_workspace_api_v1_reviews__review_id__workspace_get: {
    parameters: {
      query?: {
        include_history?: boolean;
        include_issues?: boolean;
      };
      header?: never;
      path: {
        review_id: string;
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
          "application/json": components["schemas"]["ReviewWorkspace"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_policies_api_v1_routing_policies_get: {
    parameters: {
      query?: {
        cursor?: string | null;
        limit?: number;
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
          "application/json": components["schemas"]["Page_Policy_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  create_policy_api_v1_routing_policies_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["PolicyCreate"];
      };
    };
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Policy"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_policy_api_v1_routing_policies__policy_id__get: {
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
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Policy"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  activate_policy_api_v1_routing_policies__policy_id__activate_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        policy_id: string;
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
          "application/json": components["schemas"]["Policy"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_tickets_api_v1_tickets_get: {
    parameters: {
      query?: {
        assignment?: "all" | "mine" | "unassigned";
        call_id?: string | null;
        created_before?: string | null;
        created_since?: string | null;
        cursor?: string | null;
        department_id?: string | null;
        department_role?: "primary" | "supporting" | "any";
        issue_id?: string | null;
        limit?: number;
        number?: number | null;
        priority?: number | null;
        state?: string | null;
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
          "application/json": components["schemas"]["Page_Ticket_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_ticket_api_v1_tickets__ticket_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        ticket_id: string;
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
          "application/json": components["schemas"]["Ticket"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  edit_ticket_api_v1_tickets__ticket_id__patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        ticket_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["TicketPatch"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Ticket"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  assign_ticket_api_v1_tickets__ticket_id__assign_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        ticket_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["Assignment"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Ticket"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  page_ticket_complaints_api_v1_tickets__ticket_id__complaints_get: {
    parameters: {
      query?: {
        cursor?: string | null;
        limit?: number;
      };
      header?: never;
      path: {
        ticket_id: string;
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
          "application/json": components["schemas"]["Page_ComplaintReference_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  ticket_assignees_api_v1_tickets__ticket_id__eligible_assignees_get: {
    parameters: {
      query?: {
        after?: string | null;
        limit?: number;
      };
      header?: never;
      path: {
        ticket_id: string;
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
          "application/json": components["schemas"]["AssigneeChoice"][];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_ticket_history_api_v1_tickets__ticket_id__history_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        ticket_id: string;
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
          "application/json": {
            [key: string]: unknown;
          }[];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  page_ticket_history_api_v1_tickets__ticket_id__history_page_get: {
    parameters: {
      query?: {
        cursor?: string | null;
        limit?: number;
      };
      header?: never;
      path: {
        ticket_id: string;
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
          "application/json": components["schemas"]["Page_TicketHistoryItem_"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  transition_ticket_api_v1_tickets__ticket_id__transition_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path: {
        ticket_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["Transition"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["Ticket"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Conflict */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  ticket_workspace_api_v1_tickets__ticket_id__workspace_get: {
    parameters: {
      query?: {
        include_related_complaints?: boolean;
      };
      header?: never;
      path: {
        ticket_id: string;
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
          "application/json": components["schemas"]["TicketWorkspace"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Not Found */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  list_users_api_v1_users_get: {
    parameters: {
      query?: {
        after?: string | null;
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
          "application/json": components["schemas"]["UserRecord"][];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  enroll_user_api_v1_users_post: {
    parameters: {
      query?: never;
      header: {
        "idempotency-key": string;
      };
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["EnrollUser"];
      };
    };
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["UserRecord"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  get_user_api_v1_users__user_id__get: {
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
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["UserRecord"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  change_user_api_v1_users__user_id__patch: {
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
        "application/json": components["schemas"]["ChangeUser"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["UserRecord"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Request validation failed */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  me_api_v1_users_me_get: {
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
          "application/json": components["schemas"]["UserAccess"];
        };
      };
      /** @description Authentication required */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
      /** @description Access denied */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ErrorResponse"];
        };
      };
    };
  };
  live_health_live_get: {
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
  ready_health_ready_get: {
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
