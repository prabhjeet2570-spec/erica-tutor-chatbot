# Project Structure - AI Course Tutor (Erica)

## Directory Layout

```
ai_project/
│
├── DESIGN.md                      # System architecture and design
├── TECHNICAL_SPECS.md            # Database schemas, APIs, specifications
├── LLM_CONFIGURATION.md          # Hot-swappable LLM setup guide
├── PROJECT_STRUCTURE.md          # This file
├── README.md                     # Project overview and quick start
│
├── config.yaml                   # Main configuration file
├── docker-compose.yml            # Docker services configuration
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variables template
├── .gitignore                    # Git ignore rules
│
├── src/                          # Source code
│   ├── __init__.py
│   │
│   ├── scraper/                  # Web scraping module (M2)
│   │   ├── __init__.py
│   │   ├── web_scraper.py       # HTML page scraper
│   │   ├── video_extractor.py   # YouTube video metadata
│   │   ├── pdf_processor.py     # PDF download and processing
│   │   └── content_store.py     # Raw content storage
│   │
│   ├── graphrag/                 # GraphRAG implementation (M3)
│   │   ├── __init__.py
│   │   ├── custom_storage.py    # PostgreSQL storage backend
│   │   ├── entity_extractor.py  # Entity extraction
│   │   ├── relationship_builder.py  # Relationship extraction
│   │   ├── graph_builder.py     # Knowledge graph construction
│   │   └── community_reports.py # Community report generation
│   │
│   ├── query/                    # Query processing (M4)
│   │   ├── __init__.py
│   │   ├── query_processor.py   # Main query pipeline
│   │   ├── concept_mapper.py    # Map queries to concepts
│   │   ├── subgraph_selector.py # Subgraph selection logic
│   │   └── response_formatter.py # Format responses with citations
│   │
│   ├── llm/                      # LLM integration
│   │   ├── __init__.py
│   │   ├── llm_factory.py       # Factory for LLM providers
│   │   ├── ollama_client.py     # Ollama integration
│   │   ├── openrouter_client.py # OpenRouter integration
│   │   └── embedding_factory.py # Embedding provider factory
│   │
│   ├── storage/                  # Storage implementations
│   │   ├── __init__.py
│   │   ├── postgres_storage.py  # PostgreSQL storage
│   │   ├── vector_storage.py    # Vector storage (pgvector)
│   │   └── cache_storage.py     # Caching layer
│   │
│   ├── ui/                       # User interface (M4)
│   │   ├── __init__.py
│   │   ├── gradio_app.py        # Gradio chat interface
│   │   └── components.py        # UI components
│   │
│   ├── models/                   # Data models
│   │   ├── __init__.py
│   │   ├── concept.py           # Concept node model
│   │   ├── resource.py          # Resource node model
│   │   ├── example.py           # Example node model
│   │   └── relationships.py     # Edge models
│   │
│   └── utils/                    # Utility functions
│       ├── __init__.py
│       ├── config_loader.py     # Configuration loading
│       ├── logger.py            # Logging utilities
│       ├── validators.py        # Data validation
│       └── helpers.py           # Helper functions
│
├── scripts/                      # Utility scripts
│   ├── init_database.py         # Initialize database schema
│   ├── scrape_course.py         # Run course scraping
│   ├── build_graph.py           # Build knowledge graph
│   ├── query_graph.py           # Query the graph
│   └── backup_data.py           # Backup database
│
├── notebooks/                    # Jupyter notebooks
│   ├── m2_ingestion.ipynb       # Milestone 2: Ingestion pipeline
│   ├── m3_graph_visualization.ipynb  # Milestone 3: Graph visualization
│   ├── m4_evaluation.ipynb      # Milestone 4: System evaluation
│   └── outputs/                 # Notebook outputs
│       └── .gitkeep
│
├── data/                         # Data storage
│   ├── raw/                     # Raw scraped content
│   │   └── .gitkeep
│   ├── processed/               # Processed data
│   │   └── .gitkeep
│   └── cache/                   # Cached data
│       └── .gitkeep
│
├── logs/                         # Log files
│   └── .gitkeep
│
├── erica_graph/                 # GraphRAG working directory (auto-generated)
│
└── docs/                         # Additional documentation
    ├── api/                     # API documentation
    ├── tutorials/               # Tutorials
    └── examples/                # Example scripts
```

---

## File Descriptions

### Root Level Configuration

#### DESIGN.md
System architecture document covering:
- High-level architecture
- Component design
- Data flow
- Pedagogical design principles
- Technology stack

#### TECHNICAL_SPECS.md
Technical specifications including:
- Database schemas (PostgreSQL + pgvector)
- API interfaces
- Data models
- Performance specifications
- Error handling

#### LLM_CONFIGURATION.md
Guide for hot-swappable LLM setup:
- Configuration file structure
- Factory pattern implementation
- Provider switching methods
- Performance comparisons
- Cost estimations

#### config.yaml
Main configuration file controlling:
- LLM provider selection
- Database settings
- Scraping behavior
- GraphRAG parameters
- UI configuration

#### docker-compose.yml
Docker services:
- PostgreSQL with pgvector
- Ollama for local LLM
- Optional: pgAdmin, Redis

#### requirements.txt
Python dependencies:
- Core: nano-graphrag, networkx
- LLM: ollama
- Database: psycopg2, pgvector
- Scraping: requests, beautifulsoup4
- UI: gradio

---

## Module Descriptions

### src/scraper/ (Milestone 2)

**Purpose**: Extract content from course website

**Key Files**:
- `web_scraper.py`: Recursive crawler for course pages
- `video_extractor.py`: Extract YouTube metadata and transcripts
- `pdf_processor.py`: Download and parse PDF files
- `content_store.py`: Store raw content in PostgreSQL

**Responsibilities**:
- Respect robots.txt
- Rate limiting
- Content deduplication (MD5 hashing)
- Error handling and retry logic

### src/graphrag/ (Milestone 3)

**Purpose**: Build and maintain knowledge graph

**Key Files**:
- `custom_storage.py`: PostgreSQL storage backend for nano-graphrag
- `entity_extractor.py`: Extract concepts, resources, examples
- `relationship_builder.py`: Build prerequisite, explains, exemplifies edges
- `graph_builder.py`: Orchestrate graph construction
- `community_reports.py`: Generate graph cluster summaries

**Responsibilities**:
- Entity and relationship extraction via LLM
- Graph storage in PostgreSQL
- Community detection and reporting
- Vector embedding generation

### src/query/ (Milestone 4)

**Purpose**: Process queries and generate responses

**Key Files**:
- `query_processor.py`: Main query pipeline
- `concept_mapper.py`: Map user query to concept nodes
- `subgraph_selector.py`: Select pedagogically-ordered subgraph
- `response_formatter.py`: Format response with citations

**Responsibilities**:
- Query understanding
- Subgraph selection (prerequisites, related concepts)
- Context assembly
- Response generation with LLM
- Citation formatting (timecodes, page numbers)

### src/llm/

**Purpose**: LLM provider abstraction

**Key Files**:
- `llm_factory.py`: Factory pattern for LLM creation
- `ollama_client.py`: Ollama-specific implementation
- `openrouter_client.py`: OpenRouter-specific implementation
- `embedding_factory.py`: Embedding provider factory

**Responsibilities**:
- Hot-swappable LLM providers
- Retry logic and error handling
- Token counting and rate limiting
- Environment variable management

### src/storage/

**Purpose**: Data persistence layer

**Key Files**:
- `postgres_storage.py`: PostgreSQL operations
- `vector_storage.py`: Vector similarity search
- `cache_storage.py`: Query result caching

**Responsibilities**:
- Database connection management
- CRUD operations
- Vector similarity search
- Connection pooling

### src/ui/

**Purpose**: User interface

**Key Files**:
- `gradio_app.py`: Main Gradio application
- `components.py`: Reusable UI components

**Responsibilities**:
- Chat interface
- Message history
- Citation display
- Streaming responses (if supported)

### src/models/

**Purpose**: Data models

**Key Files**:
- `concept.py`: Concept node data model
- `resource.py`: Resource node data model
- `example.py`: Example node data model
- `relationships.py`: Edge data models

**Responsibilities**:
- Data validation
- Type hints
- Serialization/deserialization

---

## Scripts

### scripts/init_database.py
Initialize PostgreSQL database:
- Create tables
- Enable pgvector extension
- Create indexes
- Insert seed data (optional)

### scripts/scrape_course.py
Run course content scraping:
- Scrape all pages from course domain
- Extract video metadata
- Download PDFs
- Store in database

### scripts/build_graph.py
Build knowledge graph:
- Process raw content
- Extract entities and relationships
- Build graph structure
- Generate community reports

### scripts/query_graph.py
Query the knowledge graph:
- Interactive query interface
- Test query processing
- Evaluate responses

---

## Data Directories

### data/raw/
Raw scraped content:
- HTML files
- Video metadata JSON
- PDF files
- Original unprocessed content

### data/processed/
Processed data:
- Extracted text
- Chunked content
- Intermediate processing results

### data/cache/
Cached data:
- Query results
- Frequently accessed subgraphs
- Temporary files

---

## Notebooks

### m2_ingestion.ipynb
Milestone 2 exploration:
- Test scraping functions
- Visualize scraped content
- Data quality checks
- Print all ingested URLs

### m3_graph_visualization.ipynb
Milestone 3 exploration:
- Visualize knowledge graph
- Explore concept relationships
- Community detection results
- Graph statistics

### m4_evaluation.ipynb
Milestone 4 exploration:
- Test query processing
- Evaluate response quality
- Citation accuracy analysis
- Performance metrics

---

## Development Workflow

### 1. Initial Setup
```bash
# Clone repository
git clone <repo-url>
cd ai-course-tutor

# Setup environment
cp .env.example .env
docker-compose up -d
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Milestone 2: Ingestion
```bash
# Run scraper
python scripts/scrape_course.py

# Verify in notebook
jupyter notebook notebooks/m2_ingestion.ipynb
```

### 3. Milestone 3: Graph Building
```bash
# Build knowledge graph
python scripts/build_graph.py

# Visualize
jupyter notebook notebooks/m3_graph_visualization.ipynb
```

### 4. Milestone 4: Querying
```bash
# Start UI
python src/ui/gradio_app.py

# Or test in script
python scripts/query_graph.py
```

---

## Best Practices

### Code Organization
- One class per file (with exceptions for small utility classes)
- Descriptive file names matching class names
- Keep modules focused and cohesive

### Documentation
- Docstrings for all public functions
- Type hints throughout
- Update docs with code changes

### Version Control
- Commit frequently
- Write descriptive commit messages
- Use feature branches

---

## Document Version
- **Version**: 1.0
- **Date**: December 1, 2025
- **Status**: Initial Release
