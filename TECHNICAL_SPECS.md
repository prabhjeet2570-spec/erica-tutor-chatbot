# AI Course Tutor (Erica) - Technical Specifications

## 1. Database Schema (PostgreSQL)

### 1.1 Raw Content Storage

```sql
-- Store all scraped content
CREATE TABLE raw_content (
    id SERIAL PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    content_type VARCHAR(50) NOT NULL, -- 'web', 'video', 'pdf', 'slide'
    title TEXT,
    raw_content TEXT,
    metadata JSONB,
    content_hash VARCHAR(64) NOT NULL, -- MD5 hash for deduplication
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_raw_content_type ON raw_content(content_type);
CREATE INDEX idx_raw_content_hash ON raw_content(content_hash);
CREATE INDEX idx_raw_content_url ON raw_content(url);
```

### 1.2 Knowledge Graph - Nodes

```sql
-- Enable pgvector extension for vector operations
CREATE EXTENSION IF NOT EXISTS vector;

-- Concept nodes
CREATE TABLE concepts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL UNIQUE,
    difficulty INTEGER CHECK (difficulty BETWEEN 1 AND 5),
    aliases JSONB DEFAULT '[]'::jsonb, -- Array of alternative names
    definitions JSONB DEFAULT '[]'::jsonb, -- Array of definition strings
    embedding vector(384), -- sentence-transformers dimension
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Resource nodes
CREATE TABLE resources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    type VARCHAR(20) NOT NULL CHECK (type IN ('pdf', 'slide', 'video', 'web')),
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    span JSONB, -- {"start": 10, "end": 15} for page ranges
    timecodes JSONB, -- [{"start": "2:30", "end": "5:45", "topic": "..."}]
    embedding vector(1536),
    raw_content_id INTEGER REFERENCES raw_content(id),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Example nodes (worked examples, code snippets)
CREATE TABLE examples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    worked_solution TEXT,
    code_snippet TEXT,
    programming_language VARCHAR(50),
    embedding vector(1536),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create vector similarity indexes (using IVFFlat algorithm)
CREATE INDEX idx_concepts_embedding ON concepts 
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE INDEX idx_resources_embedding ON resources 
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE INDEX idx_examples_embedding ON examples 
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- Regular indexes for common queries
CREATE INDEX idx_concepts_title ON concepts(title);
CREATE INDEX idx_concepts_difficulty ON concepts(difficulty);
CREATE INDEX idx_resources_type ON resources(type);
CREATE INDEX idx_resources_url ON resources(url);
```

### 1.3 Knowledge Graph - Edges

```sql
-- Prerequisite relationships (forms DAG)
CREATE TABLE prereq_relationships (
    id SERIAL PRIMARY KEY,
    source_concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    target_concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    weight FLOAT DEFAULT 1.0, -- Strength of prerequisite relationship
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_concept_id, target_concept_id)
);

-- Explains relationships (resource → concept)
CREATE TABLE explains_relationships (
    id SERIAL PRIMARY KEY,
    resource_id UUID REFERENCES resources(id) ON DELETE CASCADE,
    concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    relevance_score FLOAT DEFAULT 1.0,
    span_reference TEXT, -- Specific page/time reference
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(resource_id, concept_id)
);

-- Exemplifies relationships (example → concept)
CREATE TABLE exemplifies_relationships (
    id SERIAL PRIMARY KEY,
    example_id UUID REFERENCES examples(id) ON DELETE CASCADE,
    concept_id UUID REFERENCES concepts(id) ON DELETE CASCADE,
    difficulty_level INTEGER CHECK (difficulty_level BETWEEN 1 AND 5),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(example_id, concept_id)
);

-- Near-transfer relationships (concept ↔ concept)
CREATE TABLE near_transfer_relationships (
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
    CHECK (concept_a_id < concept_b_id) -- Prevent duplicate bidirectional edges
);

-- Indexes for relationship queries
CREATE INDEX idx_prereq_source ON prereq_relationships(source_concept_id);
CREATE INDEX idx_prereq_target ON prereq_relationships(target_concept_id);
CREATE INDEX idx_explains_resource ON explains_relationships(resource_id);
CREATE INDEX idx_explains_concept ON explains_relationships(concept_id);
CREATE INDEX idx_exemplifies_example ON exemplifies_relationships(example_id);
CREATE INDEX idx_exemplifies_concept ON exemplifies_relationships(concept_id);
CREATE INDEX idx_near_transfer_concept_a ON near_transfer_relationships(concept_a_id);
CREATE INDEX idx_near_transfer_concept_b ON near_transfer_relationships(concept_b_id);
CREATE INDEX idx_near_transfer_type ON near_transfer_relationships(relationship_type);
```

### 1.4 nano-graphrag Storage Tables

```sql
-- Store nano-graphrag chunks
CREATE TABLE nanographrag_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    content TEXT NOT NULL,
    chunk_order INTEGER NOT NULL,
    source_id INTEGER REFERENCES raw_content(id),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Store nano-graphrag entities (extracted by LLM)
CREATE TABLE nanographrag_entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_name TEXT NOT NULL,
    entity_type VARCHAR(100),
    description TEXT,
    source_chunks JSONB, -- Array of chunk IDs
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Store nano-graphrag relationships (extracted by LLM)
CREATE TABLE nanographrag_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_entity_id UUID REFERENCES nanographrag_entities(id) ON DELETE CASCADE,
    target_entity_id UUID REFERENCES nanographrag_entities(id) ON DELETE CASCADE,
    relationship_type VARCHAR(100),
    description TEXT,
    weight FLOAT DEFAULT 1.0,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Store nano-graphrag communities (graph clustering results)
CREATE TABLE nanographrag_communities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    level INTEGER NOT NULL, -- Hierarchical level
    title TEXT,
    summary TEXT,
    entities JSONB, -- Array of entity IDs
    report TEXT, -- Community report generated by LLM
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_nanographrag_chunks_source ON nanographrag_chunks(source_id);
CREATE INDEX idx_nanographrag_entities_name ON nanographrag_entities(entity_name);
CREATE INDEX idx_nanographrag_relationships_source ON nanographrag_relationships(source_entity_id);
CREATE INDEX idx_nanographrag_relationships_target ON nanographrag_relationships(target_entity_id);
CREATE INDEX idx_nanographrag_communities_level ON nanographrag_communities(level);
```

### 1.5 Query Performance Tables

```sql
-- Cache for frequently accessed subgraphs
CREATE TABLE subgraph_cache (
    id SERIAL PRIMARY KEY,
    query_hash VARCHAR(64) UNIQUE NOT NULL,
    subgraph_data JSONB NOT NULL,
    access_count INTEGER DEFAULT 1,
    last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_subgraph_cache_hash ON subgraph_cache(query_hash);
CREATE INDEX idx_subgraph_cache_access ON subgraph_cache(access_count DESC);

-- Query analytics
CREATE TABLE query_logs (
    id SERIAL PRIMARY KEY,
    query_text TEXT NOT NULL,
    query_hash VARCHAR(64),
    response_time_ms INTEGER,
    concepts_retrieved JSONB,
    resources_cited INTEGER,
    success BOOLEAN DEFAULT TRUE,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_query_logs_created ON query_logs(created_at DESC);
CREATE INDEX idx_query_logs_hash ON query_logs(query_hash);
```

---

## 2. API Interfaces

### 2.1 Storage Interface (Abstract Base Classes)

```python
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import numpy as np

class BaseKVStorage(ABC):
    """Key-Value storage interface"""
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Dict[str, Any]]:
        """Get value by key"""
        pass
    
    @abstractmethod
    async def set(self, key: str, value: Dict[str, Any]) -> None:
        """Set key-value pair"""
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete key-value pair"""
        pass

class BaseVectorStorage(ABC):
    """Vector storage interface for embeddings"""
    
    @abstractmethod
    async def upsert(self, vectors: np.ndarray, ids: List[str], metadata: List[Dict]) -> None:
        """Insert or update vectors"""
        pass
    
    @abstractmethod
    async def query(self, query_vector: np.ndarray, top_k: int = 10) -> List[Dict[str, Any]]:
        """Query similar vectors"""
        pass
    
    @abstractmethod
    async def delete(self, ids: List[str]) -> None:
        """Delete vectors by IDs"""
        pass

class BaseGraphStorage(ABC):
    """Graph storage interface"""
    
    @abstractmethod
    async def upsert_node(self, node_id: str, node_data: Dict[str, Any]) -> None:
        """Insert or update a node"""
        pass
    
    @abstractmethod
    async def upsert_edge(
        self, 
        source_id: str, 
        target_id: str, 
        edge_data: Dict[str, Any]
    ) -> None:
        """Insert or update an edge"""
        pass
    
    @abstractmethod
    async def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Get node data"""
        pass
    
    @abstractmethod
    async def get_neighbors(
        self, 
        node_id: str, 
        direction: str = "outgoing"
    ) -> List[Dict[str, Any]]:
        """Get neighboring nodes"""
        pass
    
    @abstractmethod
    async def query_subgraph(
        self, 
        node_ids: List[str], 
        max_depth: int = 2
    ) -> Dict[str, Any]:
        """Extract subgraph around given nodes"""
        pass
```

### 2.2 LLM Interface

```python
from typing import Callable, List, Dict, Any, Optional

# LLM completion function signature
LLMFunc = Callable[
    [str, Optional[str], List[Dict[str, str]], Any],  # (prompt, system_prompt, history, **kwargs)
    str  # Returns: response text
]

# Embedding function signature
EmbeddingFunc = Callable[
    [List[str]],  # List of texts
    np.ndarray  # Returns: embedding matrix (n_texts, embedding_dim)
]
```

### 2.3 Query Processing Interface

```python
from dataclasses import dataclass
from typing import List, Dict, Any

@dataclass
class QueryResult:
    """Query result structure"""
    answer: str
    concepts: List[Dict[str, Any]]
    resources: List[Dict[str, Any]]
    examples: List[Dict[str, Any]]
    prerequisite_chain: List[str]
    confidence_score: float
    response_time_ms: int

@dataclass
class Subgraph:
    """Subgraph structure for query processing"""
    core_concepts: List[Dict[str, Any]]
    prerequisites: List[Dict[str, Any]]
    related_concepts: List[Dict[str, Any]]
    resources: List[Dict[str, Any]]
    examples: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]

class QueryProcessor:
    """Interface for query processing"""
    
    async def process_query(self, query: str) -> QueryResult:
        """Main query processing pipeline"""
        pass
    
    async def extract_concepts(self, query: str) -> List[str]:
        """Extract key concepts from query"""
        pass
    
    async def build_subgraph(self, concept_ids: List[str]) -> Subgraph:
        """Build pedagogical subgraph"""
        pass
    
    async def generate_response(self, query: str, subgraph: Subgraph) -> str:
        """Generate LLM response"""
        pass
```

---

## 3. Configuration Specifications

### 3.1 System Configuration

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class DatabaseConfig:
    host: str = "localhost"
    port: int = 5432
    database: str = "erica_db"
    user: str = "erica"
    password: str = ""
    pool_size: int = 10
    max_overflow: int = 20

@dataclass
class LLMConfig:
    provider: str = "ollama"  # ollama, openrouter
    model: str = "qwen2.5:7b"
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7
    timeout: int = 60

@dataclass
class EmbeddingConfig:
    provider: str = "local"  # local only
    model: str = "sentence-transformers/all-MiniLM-L6-v2"
    dimension: int = 384
    batch_size: int = 32
    api_key: Optional[str] = None

@dataclass
class ScraperConfig:
    max_concurrent_requests: int = 5
    request_timeout: int = 30
    retry_attempts: int = 3
    respect_robots_txt: bool = True
    user_agent: str = "EricaBot/1.0"
    rate_limit_delay: float = 1.0  # seconds between requests

@dataclass
class GraphRAGConfig:
    working_dir: str = "./erica_graph"
    chunk_size: int = 1200
    chunk_overlap: int = 100
    max_async: int = 4
    enable_naive_rag: bool = True
    entity_extraction_max_gleaning: int = 1
    community_report_max_tokens: int = 2000

@dataclass
class UIConfig:
    title: str = "Erica - AI Course Tutor"
    theme: str = "soft"
    port: int = 7860
    share: bool = False
    enable_queue: bool = True
```

---

## 4. Data Models

### 4.1 Core Data Models

```python
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid

@dataclass
class Concept:
    """Concept node in knowledge graph"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    difficulty: int = 3  # 1-5 scale
    aliases: List[str] = field(default_factory=list)
    definitions: List[str] = field(default_factory=list)
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class Resource:
    """Resource node in knowledge graph"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "web"  # pdf, slide, video, web
    url: str = ""
    title: str = ""
    span: Optional[Dict[str, int]] = None  # {"start": 10, "end": 15}
    timecodes: List[Dict[str, str]] = field(default_factory=list)
    embedding: Optional[List[float]] = None
    raw_content_id: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class Example:
    """Example node in knowledge graph"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    content: str = ""
    worked_solution: Optional[str] = None
    code_snippet: Optional[str] = None
    programming_language: Optional[str] = None
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class PrereqRelationship:
    """Prerequisite relationship edge"""
    source_concept_id: str
    target_concept_id: str
    weight: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ExplainsRelationship:
    """Explains relationship edge"""
    resource_id: str
    concept_id: str
    relevance_score: float = 1.0
    span_reference: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ExemplifiesRelationship:
    """Exemplifies relationship edge"""
    example_id: str
    concept_id: str
    difficulty_level: int = 3
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class NearTransferRelationship:
    """Near-transfer relationship edge"""
    concept_a_id: str
    concept_b_id: str
    relationship_type: str = "sibling"  # sibling, contrasts_with, is_a, part_of
    similarity_score: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)
```

---

## 5. Performance Specifications

### 5.1 Target Performance Metrics

| Operation | Target | Notes |
|-----------|--------|-------|
| Query Response Time | < 3s | Including LLM generation |
| Subgraph Retrieval | < 500ms | From PostgreSQL |
| Vector Similarity Search | < 100ms | Top-10 results |
| Page Scraping | 1 page/sec | With rate limiting |
| Chunk Processing | 10 chunks/sec | Local LLM |
| Chunk Processing | 50 chunks/sec | Remote LLM |
| Database Connections | 10-20 | Connection pool |

### 5.2 Scalability Targets

| Metric | Minimum | Target | Maximum |
|--------|---------|--------|---------|
| Concepts | 100 | 500 | 2,000 |
| Resources | 200 | 1,000 | 5,000 |
| Examples | 50 | 200 | 1,000 |
| Relationships | 500 | 2,000 | 10,000 |
| Concurrent Users | 1 | 10 | 50 |
| Query Cache Hit Rate | - | 30% | 60% |

---

## 6. Error Handling Specifications

### 6.1 Error Codes

```python
class ErrorCode:
    # Database errors (1xxx)
    DB_CONNECTION_ERROR = 1001
    DB_QUERY_ERROR = 1002
    DB_CONSTRAINT_VIOLATION = 1003
    
    # LLM errors (2xxx)
    LLM_API_ERROR = 2001
    LLM_TIMEOUT = 2002
    LLM_RATE_LIMIT = 2003
    LLM_INVALID_RESPONSE = 2004
    
    # Scraping errors (3xxx)
    SCRAPE_NETWORK_ERROR = 3001
    SCRAPE_PARSE_ERROR = 3002
    SCRAPE_RATE_LIMIT = 3003
    
    # Graph errors (4xxx)
    GRAPH_NODE_NOT_FOUND = 4001
    GRAPH_INVALID_EDGE = 4002
    GRAPH_CYCLE_DETECTED = 4003
    
    # Query errors (5xxx)
    QUERY_NO_RESULTS = 5001
    QUERY_INVALID_INPUT = 5002
    QUERY_PROCESSING_ERROR = 5003

@dataclass
class ErrorResponse:
    code: int
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = field(default_factory=datetime.now)
```

---

## 7. Testing Specifications

### 7.1 Unit Test Coverage Targets

- Database operations: 90%
- Storage implementations: 85%
- Query processing: 80%
- Scraping functions: 75%
- Overall: 80%

### 7.2 Test Data

```python
# Sample test data for development
TEST_CONCEPTS = [
    "Reinforcement Learning",
    "Markov Decision Process",
    "Q-Learning",
    "Policy Gradient",
    "Value Function"
]

TEST_QUERIES = [
    "What is reinforcement learning?",
    "Explain the relationship between MDPs and RL",
    "How does Q-learning work?",
    "What are the prerequisites for understanding policy gradients?"
]
```

---

## Document Version
- **Version**: 1.0
- **Date**: December 1, 2025
- **Status**: Initial Release
