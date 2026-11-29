CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. Untouched Raw Evidence Plane (Memory Tax compliance: zero lossy writer ceiling)
CREATE TABLE IF NOT EXISTS raw_evidence_archive (
    evidence_id UUID PRIMARY KEY,
    platform VARCHAR(32) NOT NULL,
    source_type VARCHAR(32) NOT NULL, -- 'dm', 'comment', 'email', 'transcript', 'analytics'
    external_id VARCHAR(256) NOT NULL,
    author_handle VARCHAR(256),
    raw_text TEXT NOT NULL,
    raw_payload JSONB NOT NULL,
    integrity_label VARCHAR(16) NOT NULL CHECK (integrity_label IN ('Trusted', 'Untrusted')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', raw_text)) STORED,
    UNIQUE(platform, source_type, external_id)
);

CREATE INDEX IF NOT EXISTS idx_raw_evidence_tsv ON raw_evidence_archive USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_raw_evidence_platform ON raw_evidence_archive (platform, source_type, created_at DESC);

-- 2. MEMGUARD Type-Isolated Story Bank & Procedural Rules (Trusted writers only)
CREATE TABLE IF NOT EXISTS memguard_story_bank (
    receipt_id VARCHAR(64) PRIMARY KEY,
    claim_category VARCHAR(64) NOT NULL,
    verified_metric_text TEXT NOT NULL,
    proof_url TEXT NOT NULL,
    source_trust VARCHAR(16) NOT NULL CHECK (source_trust = 'Trusted'),
    content_sha256 CHAR(64) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Bi-Temporal Relationship Graph (Sponsors, Buyers, Opt-Outs)
CREATE TABLE IF NOT EXISTS bitemporal_entity_state (
    state_id UUID PRIMARY KEY,
    entity_key VARCHAR(256) NOT NULL, -- e.g., 'sponsor:acme.com', 'buyer:lead_123'
    entity_type VARCHAR(32) NOT NULL, -- 'sponsor_deal', 'buyer_stage', 'opt_out'
    stage VARCHAR(64) NOT NULL,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    opted_out BOOLEAN NOT NULL DEFAULT FALSE,
    valid_from TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_to TIMESTAMPTZ, -- NULL means currently active state
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_bitemporal_active ON bitemporal_entity_state (entity_key) WHERE valid_to IS NULL;

-- 4. Hash-Pinned MCP Tool Manifests (ETUDE arXiv:2611.01976 defense)
CREATE TABLE IF NOT EXISTS pinned_mcp_manifests (
    server_name VARCHAR(128) PRIMARY KEY,
    binary_sha256 CHAR(64) NOT NULL,
    manifest_sha256 CHAR(64) NOT NULL,
    approved_by VARCHAR(128) NOT NULL,
    pinned_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
