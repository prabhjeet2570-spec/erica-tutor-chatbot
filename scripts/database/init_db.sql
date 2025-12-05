-- ============================================================================
-- EXTENSIONS
-- ============================================================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================================================
-- RAW CONTENT STORAGE
-- ============================================================================
CREATE TABLE IF NOT EXISTS raw_content (
    id SERIAL PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    content_type VARCHAR(50) NOT NULL, -- 'web', 'video', 'pdf', 'slide'
    title TEXT,
    raw_content TEXT,
    metadata JSONB,
    content_hash VARCHAR(64) NOT NULL, 
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_raw_content_type ON raw_content(content_type);
CREATE INDEX IF NOT EXISTS idx_raw_content_hash ON raw_content(content_hash);
CREATE INDEX IF NOT EXISTS idx_raw_content_url ON raw_content(url);

-- ============================================================================
-- TRIGGERS FOR UPDATED_AT TIMESTAMPS
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_raw_content_updated_at 
BEFORE UPDATE ON raw_content
FOR EACH ROW 
EXECUTE FUNCTION update_updated_at_column();
