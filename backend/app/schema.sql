-- The whole database. Run on every startup; IF NOT EXISTS makes it safe to re-run.
-- Column types DATE and DATETIME matter: database.py converts them to Python date / datetime when read.
-- Money is stored as integer cents to avoid float rounding.

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY,
    email           VARCHAR(255) NOT NULL,
    full_name       VARCHAR(255) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    created_at      DATETIME NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email);

-- A hospital (client account). Claims reference it by account_id.
CREATE TABLE IF NOT EXISTS accounts (
    account_id    VARCHAR(32) PRIMARY KEY,
    hospital_name VARCHAR(255) NOT NULL,
    city          VARCHAR(128),
    state         VARCHAR(32)
);

-- A denied claim, identified by (account_id, claim_number).
-- created_at comes from the hospital's file; updated_at is set by this app.
CREATE TABLE IF NOT EXISTS claims (
    id                    INTEGER PRIMARY KEY,
    account_id            VARCHAR(32) NOT NULL,
    claim_number          VARCHAR(64) NOT NULL,
    patient_ref           VARCHAR(64) NOT NULL,
    payer_name            VARCHAR(255),
    date_of_service       DATE NOT NULL,
    billed_amount_cents   INTEGER NOT NULL,
    expected_amount_cents INTEGER NOT NULL,
    denial_date           DATE,
    denial_received_date  DATE,
    denial_reason         VARCHAR(255),
    status                VARCHAR(32) NOT NULL,
    next_follow_up        DATE,
    created_at            DATETIME NOT NULL,
    updated_at            DATETIME NOT NULL,
    reopen_reason         TEXT,  -- why an analyst moved the claim from Denied - Final back to New
    CONSTRAINT uq_claim_account_number UNIQUE (account_id, claim_number)
);
CREATE INDEX IF NOT EXISTS ix_claims_account_id ON claims (account_id);
CREATE INDEX IF NOT EXISTS ix_claims_claim_number ON claims (claim_number);
CREATE INDEX IF NOT EXISTS ix_claims_status ON claims (status);

-- Money received from a payer. reference is the payer's unique payment id.
CREATE TABLE IF NOT EXISTS payments (
    id           INTEGER PRIMARY KEY,
    claim_id     INTEGER NOT NULL REFERENCES claims (id) ON DELETE CASCADE,
    payment_date DATE NOT NULL,
    amount_cents INTEGER NOT NULL,
    reference    VARCHAR(64) NOT NULL UNIQUE,
    created_at   DATETIME NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_payments_claim_id ON payments (claim_id);

-- Work logged on a claim: a call, email, chat or note.
-- Entries logged in the app have user_id (the analyst who wrote it); imported entries have none and are
-- read-only. import_key is a hash of an imported row's content so re-importing a file adds nothing new.
CREATE TABLE IF NOT EXISTS activities (
    id            INTEGER PRIMARY KEY,
    claim_id      INTEGER NOT NULL REFERENCES claims (id) ON DELETE CASCADE,
    activity_date DATE NOT NULL,
    type          VARCHAR(16) NOT NULL,
    author        VARCHAR(255) NOT NULL,
    user_id       INTEGER REFERENCES users (id) ON DELETE SET NULL,
    note          TEXT NOT NULL,
    import_key    VARCHAR(64) UNIQUE,
    created_at    DATETIME NOT NULL,
    edited_at     DATETIME
);
CREATE INDEX IF NOT EXISTS ix_activities_claim_id ON activities (claim_id);
CREATE INDEX IF NOT EXISTS ix_activities_user_id ON activities (user_id);

-- Cached AI summary of a claim, regenerated when what the model would be sent changes.
CREATE TABLE IF NOT EXISTS claim_summaries (
    claim_id     INTEGER PRIMARY KEY REFERENCES claims (id) ON DELETE CASCADE,
    input_hash   VARCHAR(64) NOT NULL,
    model        VARCHAR(255) NOT NULL,
    summary      TEXT NOT NULL,
    generated_at DATETIME NOT NULL
);

-- Cached AI narrative of the payments dashboard, keyed by a hash of exactly what the model was given.
CREATE TABLE IF NOT EXISTS payments_narratives (
    input_hash   VARCHAR(64) PRIMARY KEY,
    model        VARCHAR(255) NOT NULL,
    narrative    TEXT NOT NULL,
    generated_at DATETIME NOT NULL
);
