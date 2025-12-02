CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================================================
-- 1. RAW CONTENT STORAGE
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

CREATE INDEX IF NOT EXISTS idx_raw_content_type ON raw_content(content_type);
CREATE INDEX IF NOT EXISTS idx_raw_content_hash ON raw_content(content_hash);
CREATE INDEX IF NOT EXISTS idx_raw_content_url ON raw_content(url);

-- ============================================================================
-- 2. KNOWLEDGE GRAPH - NODES
-- ============================================================================

CREATE TABLE IF NOT EXISTS concepts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL UNIQUE,
    difficulty INTEGER CHECK (difficulty BETWEEN 1 AND 5),
    aliases JSONB DEFAULT '[]'::jsonb,
    definitions JSONB DEFAULT '[]'::jsonb, 
    embedding vector(384), -- sentence-transformers dimension
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Resource nodes
CREATE TABLE IF NOT EXISTS resources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    type VARCHAR(20) NOT NULL CHECK (type IN ('pdf', 'slide', 'video', 'web')),
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    span JSONB, -- {"start": 10, "end": 15} for page ranges
    timecodes JSONB, -- [{"start": "2:30", "end": "5:45", "topic": "..."}]
    embedding vector(384),
    raw_content_id INTEGER REFERENCES raw_content(id),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS examples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    worked_solution TEXT,
    code_snippet TEXT,
    programming_language VARCHAR(50),
    embedding vector(384),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_concepts_title ON concepts(title);
CREATE INDEX IF NOT EXISTS idx_concepts_difficulty ON concepts(difficulty);
CREATE INDEX IF NOT EXISTS idx_resources_type ON resources(type);
CREATE INDEX IF NOT EXISTS idx_resources_url ON resources(url);

-- ============================================================================
-- 3. KNOWLEDGE GRAPH - EDGES
-- ============================================================================

CREATE TABLE IF NOT EXISTS prereq_relationships (
    id SERIAL PRIMARY KEY,
    source_concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    target_concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    weight FLOAT DEFAULT 1.0, -- Strength of prerequisite relationship
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_concept_id, target_concept_id)
);

CREATE TABLE IF NOT EXISTS explains_relationships (
    id SERIAL PRIMARY KEY,
    resource_id UUID REFERENCES resources(id) ON DELETE CASCADE,
    concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    relevance_score FLOAT DEFAULT 1.0,
    span_reference TEXT, -- Specific page/time reference
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(resource_id, concept_id)
);

CREATE TABLE IF NOT EXISTS exemplifies_relationships (
    id SERIAL PRIMARY KEY,
    example_id UUID REFERENCES examples(id) ON DELETE CASCADE,
    concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    difficulty_level INTEGER CHECK (difficulty_level BETWEEN 1 AND 5),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(example_id, concept_id)
);

CREATE TABLE IF NOT EXISTS near_transfer_relationships (
    id SERIAL PRIMARY KEY,
    concept_a_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    concept_b_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    relationship_type VARCHAR(50) CHECK (
        relationship_type IN ('sibling', 'contrasts_with', 'is_a', 'part_of')
    ),
    similarity_score FLOAT DEFAULT 1.0,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(concept_a_id, concept_b_id, relationship_type),
    CHECK (concept_a_id < concept_b_id) 
);

CREATE INDEX IF NOT EXISTS idx_prereq_source ON prereq_relationships(source_concept_id);
CREATE INDEX IF NOT EXISTS idx_prereq_target ON prereq_relationships(target_concept_id);
CREATE INDEX IF NOT EXISTS idx_explains_resource ON explains_relationships(resource_id);
CREATE INDEX IF NOT EXISTS idx_explains_concept ON explains_relationships(concept_id);
CREATE INDEX IF NOT EXISTS idx_exemplifies_example ON exemplifies_relationships(example_id);
CREATE INDEX IF NOT EXISTS idx_exemplifies_concept ON exemplifies_relationships(concept_id);
CREATE INDEX IF NOT EXISTS idx_near_transfer_concept_a ON near_transfer_relationships(concept_a_id);
CREATE INDEX IF NOT EXISTS idx_near_transfer_concept_b ON near_transfer_relationships(concept_b_id);
CREATE INDEX IF NOT EXISTS idx_near_transfer_type ON near_transfer_relationships(relationship_type);

-- ============================================================================
-- 4. NANO-GRAPHRAG STORAGE TABLES
-- ============================================================================
CREATE TABLE IF NOT EXISTS nanographrag_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    content TEXT NOT NULL,
    chunk_order INTEGER NOT NULL,
    source_id INTEGER REFERENCES raw_content(id),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS nanographrag_entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_name TEXT NOT NULL,
    entity_type VARCHAR(100),
    description TEXT,
    source_chunks JSONB, -- Array of chunk IDs
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS nanographrag_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_entity_id UUID REFERENCES nanographrag_entities(id) ON DELETE CASCADE,
    target_entity_id UUID REFERENCES nanographrag_entities(id) ON DELETE CASCADE,
    relationship_type VARCHAR(100),
    description TEXT,
    weight FLOAT DEFAULT 1.0,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS nanographrag_communities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    level INTEGER NOT NULL, 
    title TEXT,
    summary TEXT,
    entities JSONB, 
    report TEXT,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_nanographrag_chunks_source ON nanographrag_chunks(source_id);
CREATE INDEX IF NOT EXISTS idx_nanographrag_entities_name ON nanographrag_entities(entity_name);
CREATE INDEX IF NOT EXISTS idx_nanographrag_relationships_source ON nanographrag_relationships(source_entity_id);
CREATE INDEX IF NOT EXISTS idx_nanographrag_relationships_target ON nanographrag_relationships(target_entity_id);
CREATE INDEX IF NOT EXISTS idx_nanographrag_communities_level ON nanographrag_communities(level);

-- ============================================================================
-- 5. TRIGGERS FOR UPDATED_AT TIMESTAMPS
-- ============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_raw_content_updated_at BEFORE UPDATE ON raw_content
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_concepts_updated_at BEFORE UPDATE ON concepts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
