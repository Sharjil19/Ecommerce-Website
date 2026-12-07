ALTER TABLE product_image_cleanup_jobs
    ADD COLUMN IF NOT EXISTS manual_requeue_count INTEGER NOT NULL DEFAULT 0;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'ck_product_image_cleanup_manual_requeues'
          AND conrelid = 'product_image_cleanup_jobs'::regclass
    ) THEN
        ALTER TABLE product_image_cleanup_jobs
            ADD CONSTRAINT ck_product_image_cleanup_manual_requeues
            CHECK (manual_requeue_count >= 0);
    END IF;
END;
$$;

CREATE TABLE IF NOT EXISTS product_image_cleanup_requeue_audits (
    id SERIAL PRIMARY KEY,
    cleanup_job_id INTEGER NOT NULL
        REFERENCES product_image_cleanup_jobs(id) ON DELETE CASCADE,
    admin_user_id INTEGER NULL
        REFERENCES users(id) ON DELETE SET NULL,
    previous_attempt_count INTEGER NOT NULL,
    previous_error_code VARCHAR(64) NULL,
    requeued_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_product_image_cleanup_requeue_previous_attempts
        CHECK (previous_attempt_count >= 0)
);

CREATE INDEX IF NOT EXISTS ix_product_image_cleanup_requeue_job_time
    ON product_image_cleanup_requeue_audits (cleanup_job_id, requeued_at);
