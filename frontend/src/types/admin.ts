export type CleanupJobStatus =
  | "pending"
  | "processing"
  | "completed"
  | "failed";

export interface CleanupRequeueAuditResponse {
  admin_user_id: number | null;
  previous_attempt_count: number;
  previous_error_code: string | null;
  requeued_at: string;
}

export interface CleanupJobResponse {
  id: number;
  public_id: string;
  status: CleanupJobStatus;
  attempt_count: number;
  manual_requeue_count: number;
  last_error_code: string | null;
  next_attempt_at: string;
  lease_expires_at: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  requeue_history: CleanupRequeueAuditResponse[];
}
