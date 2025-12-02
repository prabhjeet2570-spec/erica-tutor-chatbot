# AI Course Tutor (Erica) - Project Context Document

**Version**: 1.0  
**Date**: December 1, 2025  
**Status**: Documentation Complete - Ready for Implementation

---

## Quick Reference

This document provides a comprehensive context for the AI Course Tutor project. Use it to:
- Resume work after breaks
- Onboard new team members
- Paste into AI assistant conversations for context
- Reference key design decisions

---

## Project Overview

### What is Erica?

Erica is an AI-powered tutor for the "Introduction to Artificial Intelligence" course that uses GraphRAG (Graph Retrieval-Augmented Generation) to provide intelligent, pedagogically-structured answers with precise citations.

### Key Features

1. **Knowledge Graph-based RAG**: Uses nano-graphrag to build a knowledge graph of course concepts
2. **Multi-modal Content**: Processes web pages, videos (with timecodes), PDFs (with page numbers), and slides
3. **Pedagogical Responses**: Answers follow prerequisite chains (simple → complex)
4. **Hot-swappable LLMs**: Switch between Ollama (local) or OpenRouter with config change
5. **Interactive Chat**: Gradio-based conversational interface

### Target Course

**URL**: https://pantelis.github.io/courses/ai/  
**Topics**: Foundations, 2D Perception, LLMs, Logical Reasoning, Task Planning, MDPs, Reinforcement Learning

---

## Architecture at a Glance

```
User Query → Query Processor → Subgraph Selection → LLM Generation → Formatted Response
                ↓                       ↓                    ↓
          Concept Mapping      Prerequisite Chain    Citations (timecodes, pages)
                                Related Concepts
                                Resources & Examples
                                        ↓
                            Knowledge Graph (PostgreSQL + pgvector)
                                        ↓
                            Raw Content (scraped from course site)
```

### Core Components

1. **Web Scraper**: Extracts content from course website
2. **GraphRAG System**: Builds knowledge graph using nano-graphrag + custom storage
3. **PostgreSQL Database**: Stores graph, metadata, and vectors (pgvector)
4. **Query Processor**: Converts queries to pedagogical responses
5. **Gradio UI**: Interactive chat interface

---

## Knowledge Graph Schema

### Nodes

1. **Concept**: `{title, difficulty (1-5), aliases, definitions, embedding}`
2. **Resource**: `{type (pdf/slide/video/web), url, title, span, timecodes, embedding}`
3. **Example**: `{title, content, worked_solution, code_snippet, embedding}`

### Edges

1. **prereq_of** (Concept → Concept): Forms prerequisite DAG
2. **explains** (Resource → Concept): Resource explains concept
3. **exemplifies** (Example → Concept): Example demonstrates concept
4. **near_transfer** (Concept ↔ Concept): Related concepts (sibling, contrasts, is_a, part_of)

---

## Technology Stack

### Core
- **Python 3.9+**
- **nano-graphrag**: GraphRAG implementation
- **PostgreSQL 16** + **pgvector**: Database and vector search
- **Docker**: Containerization

### LLM Options (Hot-Swappable)
- **Ollama** (local): Qwen2.5:7b - Free, private, slower
- **OpenRouter** (remote): Qwen2.5-7b - $0.50-2/M tokens, fast

### Other
- **Gradio**: UI framework
- **sentence-transformers**: Local embeddings
- **BeautifulSoup4**: Web scraping
- **yt-dlp**: YouTube metadata

---

## Project Milestones

### M0: Documentation ✅ (COMPLETE)
- System design document
- Technical specifications
- LLM configuration guide
- Project structure
- Configuration templates

### M1: Environment Setup (Next)
- Docker Compose services
- PostgreSQL database initialization
- Directory structure creation
- Ollama model download

### M2: Ingestion Pipeline
- Web scraper implementation
- YouTube video extractor
- PDF processor
- Raw content storage
- Deduplication logic

### M3: GraphRAG Construction
- Custom PostgreSQL storage for nano-graphrag
- Entity extraction (concepts, resources, examples)
- Relationship extraction (all edge types)
- Knowledge graph building
- Community reports generation

### M4: Query & Generation
- Query processing pipeline
- Concept mapping
- Subgraph selection (pedagogical ordering)
- Response generation with citations
- Gradio UI implementation

---

## Configuration Files

### config.yaml
Main configuration controlling:
- LLM provider (ollama/openrouter)
- Database connection
- Scraping behavior
- GraphRAG parameters
- UI settings

**To switch LLM**: Change `llm.provider` field, restart application

### .env
Environment variables:
- API keys (OPENROUTER_API_KEY)
- Database password
- Debug flags

### docker-compose.yml
Services:
- PostgreSQL with pgvector (port 5432)
- Ollama (port 11434)
- Optional: pgAdmin (port 5050), Redis

---

## Directory Structure Summary

```
ai_project/
├── DESIGN.md, TECHNICAL_SPECS.md, LLM_CONFIGURATION.md, PROJECT_STRUCTURE.md
├── config.yaml, docker-compose.yml, requirements.txt, .env.example
├── src/
│   ├── scraper/     # Web scraping (M2)
│   ├── graphrag/    # Graph building (M3)
│   ├── query/       # Query processing (M4)
│   ├── llm/         # LLM factory
│   ├── storage/     # PostgreSQL operations
│   ├── ui/          # Gradio interface
│   ├── models/      # Data models
│   └── utils/       # Utilities
├── scripts/         # Utility scripts
├── tests/          # Unit tests
├── notebooks/      # Jupyter notebooks
└── data/           # Raw, processed, cache
```

---

## Key Design Decisions

### 1. Why PostgreSQL + pgvector?
- ACID properties for knowledge graph
- Efficient vector similarity search
- Single database for graph + vectors
- Mature, well-supported

### 2. Why nano-graphrag?
- Lightweight (~1100 lines)
- Easy to hack and customize
- Good performance
- Active development

### 3. Why Hot-Swappable LLMs?
- Development: Use free local Ollama
- Production: Switch to fast OpenRouter for bulk ingestion
- Flexibility: No vendor lock-in
- Cost control: Choose based on budget

### 4. Pedagogical Design
- Prerequisite DAG ensures proper learning order
- Near-transfer edges test concept mastery
- Multi-modal resources serve different learning styles
- Precise citations (timecodes, pages) enable verification

### 5. Storage Strategy
- Raw content: PostgreSQL (deduplication via MD5)
- Graph structure: PostgreSQL (custom nano-graphrag backend)
- Vectors: pgvector extension (IVFFlat index)
- Cache: Optional Redis or PostgreSQL

---

## Quick Start Commands

```bash
# 1. Setup
cp .env.example .env
docker-compose up -d
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 2. Initialize
python scripts/init_database.py
docker exec -it erica_ollama ollama pull qwen2.5:7b

# 3. Run (when implemented)
python scripts/scrape_course.py  # M2
python scripts/build_graph.py    # M3
python src/ui/gradio_app.py      # M4
```

---

## Performance Targets

| Metric | Target |
|--------|--------|
| Query Response Time | < 3s |
| Subgraph Retrieval | < 500ms |
| Vector Search | < 100ms |
| Page Scraping | 1 page/sec |
| Total Concepts | 500-2000 |
| Total Resources | 1000-5000 |

---

## Cost Estimates

### Full Course Ingestion (~500K-1M tokens)

| Provider | Cost | Time |
|----------|------|------|
| Ollama (Local) | $0 | 2-4 hours |
| OpenRouter (Qwen) | $0.50-2 | 15-30 min |

**Recommendation**: Start with Ollama, switch to OpenRouter for full ingestion if too slow

---

## Important Notes

### What Makes This Different?

1. **Pedagogical Focus**: Not just RAG, but pedagogically-structured responses
2. **Precise Citations**: Exact timecodes and page numbers
3. **Knowledge Graph**: Explicit concept relationships and prerequisites
4. **Multi-modal**: Web, video, PDF, slides
5. **Hot-swappable**: Easy LLM provider switching

### Current Limitations

1. No covariates feature from original GraphRAG
2. Different global search implementation (top-K communities only)
3. Course-specific (though adaptable to other courses)

### Future Enhancements

- Voice interface (speech-to-text, text-to-speech)
- Personalized learning paths
- Progress tracking and concept mastery
- Interactive knowledge graph visualization
- Multi-user support with profiles

---

## Reference Documents

1. **[DESIGN.md](DESIGN.md)**: Complete system architecture
2. **[TECHNICAL_SPECS.md](TECHNICAL_SPECS.md)**: Database schemas, APIs
3. **[LLM_CONFIGURATION.md](LLM_CONFIGURATION.md)**: Hot-swappable LLM guide
4. **[PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md)**: Directory layout
5. **[README.md](README.md)**: Quick start and overview

---

## Next Steps

### Immediate (M1: Environment Setup)
1. Create directory structure
2. Initialize PostgreSQL database
3. Set up environment variables
4. Pull Ollama model
5. Test connections

### Short-term (M2: Ingestion)
1. Implement web scraper
2. Add YouTube extractor
3. Create PDF processor
4. Store raw content
5. Create ingestion notebook

### Medium-term (M3: GraphRAG)
1. Custom PostgreSQL storage for nano-graphrag
2. Entity extraction implementation
3. Relationship building
4. Graph construction
5. Visualization notebook

### Long-term (M4: Query & Generation)
1. Query processing pipeline
2. Subgraph selection
3. Response generation
4. Gradio UI
5. Evaluation notebook

---

## Common Issues & Solutions

### Ollama
- **Model not found**: `docker exec -it erica_ollama ollama pull qwen2.5:7b`
- **Out of memory**: Use smaller model `qwen2.5:3b`
- **Slow inference**: Switch to OpenRouter in config.yaml

### Database
- **Connection refused**: Check `docker-compose ps`
- **pgvector missing**: Run `CREATE EXTENSION vector;`

### Performance
- **Slow LLM**: Switch provider in config.yaml
- **High costs**: Use Ollama for dev, OpenRouter for production

---

## Pasting This Into AI Conversations

When resuming work, paste this section:

```
I'm working on Erica, an AI Course Tutor using GraphRAG. Here's the context:

PROJECT: AI-powered tutor for "Introduction to AI" course
TECH: nano-graphrag, PostgreSQL+pgvector, Ollama/OpenRouter, Gradio
FEATURES: Knowledge graph RAG, pedagogical responses, precise citations

ARCHITECTURE:
- Web Scraper → Raw Content (PostgreSQL)
- nano-graphrag → Knowledge Graph (concepts, resources, examples)
- Query Processor → Pedagogical responses with citations
- Gradio UI for chat

MILESTONES:
✅ M0: Documentation complete
🔄 M1: Environment setup (next)
⏳ M2: Ingestion pipeline
⏳ M3: GraphRAG construction
⏳ M4: Query & generation

KNOWLEDGE GRAPH:
Nodes: Concepts, Resources (web/pdf/video), Examples
Edges: prereq_of, explains, exemplifies, near_transfer

Current task: [describe what you're working on]
```

---

## Document Metadata

- **Created**: December 1, 2025
- **Purpose**: Comprehensive project context for resuming work
- **Audience**: Developers, AI assistants, team members
- **Maintenance**: Update after major milestones

---

**Ready to build!** All documentation is complete. Next step: Toggle to implementation (M1: Environment Setup).
