# AI Course Tutor (Erica) - System Design Document

## Executive Summary

Erica is an AI-powered course tutor for the "Introduction to Artificial Intelligence" course. The system combines web scraping, knowledge graph construction using GraphRAG, and natural language generation to provide intelligent, context-aware responses to student questions with proper citations.

---

## 1. System Overview

### 1.1 Project Goals
- Answer questions about AI course material intelligently
- Provide structured explanations following pedagogical principles
- Support learning through prerequisite chains and near-transfer testing
- Cite specific resources (videos with timecodes, slides with page numbers, web pages)

### 1.2 Key Features
- **Knowledge Graph-based RAG**: Uses GraphRAG for semantic understanding
- **Multi-modal Content**: Processes web pages, videos, PDFs, and code examples
- **Pedagogical Structure**: Organizes concepts by prerequisites and difficulty
- **Precise Citations**: Returns exact references (timecodes, page numbers)
- **Interactive Chat**: Gradio-based conversational interface

---

## 2. Architecture

### 2.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   User Interface Layer                       │
│                     (Gradio Chat)                            │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                Application Logic Layer                       │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐  │
│  │    Query     │  │   Subgraph   │  │   Response      │  │
│  │  Processor   │→ │   Selector   │→ │   Generator     │  │
│  └──────────────┘  └──────────────┘  └─────────────────┘  │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                  GraphRAG Knowledge Layer                    │
│  ┌────────────────────────────────────────────────────┐    │
│  │              Knowledge Graph                       │    │
│  │  Nodes: Concepts, Resources, Examples              │    │
│  │  Edges: prereq_of, explains, exemplifies,          │    │
│  │         near_transfer                              │    │
│  └────────────────────────────────────────────────────┘    │
│  ┌────────────────────────────────────────────────────┐    │
│  │         nano-graphrag (Entity Extraction,          │    │
│  │      Relationship Extraction, Community Reports)   │    │
│  └────────────────────────────────────────────────────┘    │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   Storage Layer                              │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐  │
│  │  PostgreSQL  │  │   pgvector   │  │   File System   │  │
│  │  (Graph +    │  │  (Embeddings)│  │   (Raw Data)    │  │
│  │   Metadata)  │  │              │  │                 │  │
│  └──────────────┘  └──────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   LLM Layer (Hot-Swappable)                  │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐  │
│  │    Ollama    │  │  OpenRouter  │  │
│  │   (Local)    │  │   (Remote)   │  │
│  └──────────────┘  └──────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 Data Flow

```
Course Website
    ↓
[Web Scraper]
    ↓
Raw Content (PostgreSQL)
    ↓
[Content Processor]
    ↓
Chunked Text
    ↓
[nano-graphrag: Entity & Relationship Extraction]
    ↓
Knowledge Graph (PostgreSQL + pgvector)
    ↓
[Query Processing Pipeline]
    ↓
Subgraph Selection
    ↓
[LLM Generation]
    ↓
Response with Citations
    ↓
User Interface
```

---

## 3. Component Design

### 3.1 Web Scraping Module

**Responsibility**: Extract all content from the course website

**Components**:
- `WebScraper`: Recursive crawler for course pages
- `VideoExtractor`: YouTube metadata and transcript extraction
- `PDFProcessor`: PDF download and text extraction
- `ContentDeduplicator`: Hash-based deduplication

**Output**: Raw content stored in PostgreSQL

### 3.2 GraphRAG System

**Responsibility**: Build and maintain knowledge graph

**Knowledge Graph Schema**:

**Nodes**:
1. **Concept**: AI concepts (e.g., "Reinforcement Learning", "Markov Decision Process")
   - Properties: title, difficulty (1-5), aliases, definitions, embedding

2. **Resource**: Learning materials
   - Properties: type (pdf/slide/video/web), url, title, span, timecodes, embedding

3. **Example**: Worked examples and code snippets
   - Properties: title, content, worked_solution, embedding

**Edges**:
1. **prereq_of**: Prerequisite relationships (forms DAG)
   - Direction: simpler → more complex
   - Properties: weight (strength of relationship)

2. **explains**: Resource explains concept
   - Properties: relevance_score, span_reference (page numbers, timecodes)

3. **exemplifies**: Example demonstrates concept
   - Properties: difficulty_level

4. **near_transfer**: Concept similarity for learning transfer
   - Types: sibling, contrasts_with, is_a, part_of
   - Properties: relationship_type, similarity_score

**Integration with nano-graphrag**:
- Uses nano-graphrag for entity/relationship extraction
- Custom PostgreSQL storage backend
- Extends default schema with domain-specific nodes/edges

### 3.3 Query Processing Pipeline

**Responsibility**: Convert user queries to responses with citations

**Steps**:

1. **Query Understanding**
   - Extract key concepts from user question
   - Map to knowledge graph nodes

2. **Subgraph Selection**
   - Retrieve prerequisite chain (pedagogical scaffolding)
   - Get sibling concepts (near-transfer opportunities)
   - Fetch associated resources and examples
   - Build context from subgraph

3. **Context Assembly**
   - Order concepts by prerequisite structure (simple → complex)
   - Include relevant resources with exact references
   - Add worked examples

4. **LLM Generation**
   - Use assembled context as system prompt
   - Generate comprehensive answer
   - Include citations in response

5. **Response Formatting**
   - Format citations with links
   - Add timecodes for videos
   - Add page numbers for PDFs

### 3.4 Storage Components

#### PostgreSQL Database
- **Graph structure**: Nodes and edges
- **Metadata**: Content metadata, timestamps
- **Raw content**: Original scraped text
- **Vector storage**: pgvector extension for embeddings

#### File System
- **Cache**: Intermediate processing results
- **Downloads**: PDFs, slides

### 3.5 LLM Integration (Hot-Swappable)

**Design**: Factory pattern for easy provider switching

**Supported Providers**:
1. **Ollama** (Local)
   - Pros: Free, private, no rate limits
   - Cons: Slower, requires GPU
   - Best for: Development, queries

2. **OpenRouter** (Remote)
   - Pros: Fast, multiple models, affordable
   - Cons: API costs, rate limits
   - Best for: Production ingestion

   - Cons: More expensive
   - Best for: Final deployment if budget allows

**Switching Mechanism**: Single configuration file change

### 3.6 User Interface

**Technology**: Gradio

**Features**:
- Chat interface
- Message history
- Citation display with clickable links
- Concept difficulty indicator
- Response streaming (if supported by LLM)

---

## 4. Pedagogical Design

### 4.1 Prerequisite-Based Learning

The system uses the prerequisite DAG to:
1. Always explain simpler concepts first
2. Build understanding incrementally
3. Avoid introducing advanced concepts without foundation

Example:
```
Query: "Explain Q-learning"
Prerequisite chain: MDP → Value Functions → Bellman Equation → Q-learning
Response structure: Explain each in order with increasing detail
```

### 4.2 Near-Transfer Testing

The system identifies related concepts for learning verification:
- **Siblings**: Alternative approaches to same problem
- **Contrasts**: Understanding through differences
- **is_a**: Categorization and abstraction
- **part_of**: Compositional understanding

### 4.3 Multi-Modal Learning

Different resource types serve different purposes:
- **Videos**: Intuitive explanations and visualizations
- **Slides**: Formal definitions and diagrams
- **Papers**: Rigorous mathematical treatment
- **Web pages**: Overview and context
- **Examples**: Practical application

---

## 5. Scalability Considerations

### 5.1 Performance Optimization
- Connection pooling for database
- Vector index optimization (IVFFlat for pgvector)
- Caching for frequently accessed subgraphs
- Async operations throughout

### 5.2 Cost Management
- Use local Ollama for development
- Switch to OpenRouter for bulk ingestion
- Implement token usage monitoring
- Set spending limits on API providers

### 5.3 Incremental Updates
- Support adding new content without full rebuild
- Hash-based deduplication prevents redundant processing
- Community reports regenerated only when needed

---

## 6. Technology Stack

### 6.1 Core Technologies
- **Python 3.9+**: Main language
- **nano-graphrag**: GraphRAG implementation
- **PostgreSQL 16**: Database with pgvector extension
- **Gradio 4.0+**: User interface
- **Docker**: Containerization

### 6.2 AI/ML Stack
- **LLM**: Qwen2.5 (via Ollama or OpenRouter)
- **Embeddings**: sentence-transformers (local)
- **Vector Search**: pgvector

### 6.3 Web Scraping
- **requests**: HTTP client
- **BeautifulSoup4**: HTML parsing
- **youtube-dl**: Video metadata
- **PyPDF2**: PDF processing

---

## 7. Security & Privacy

### 7.1 API Key Management
- Environment variables for sensitive data
- Never commit keys to version control
- Use `.env` files (gitignored)

### 7.2 Data Privacy
- Option for fully local deployment (Ollama + local embeddings)
- Course content is public, but user queries may be sensitive
- Consider data retention policies

### 7.3 Rate Limiting
- Implement exponential backoff for API calls
- Respect robots.txt for web scraping
- Monitor and limit concurrent requests

---

## 8. Testing Strategy

### 8.1 Unit Tests
- Scraper functionality
- Graph construction
- Query processing
- Storage operations

### 8.2 Integration Tests
- End-to-end query flow
- Multi-hop reasoning
- Citation accuracy

### 8.3 Evaluation Metrics
- **Answer Quality**: Relevance, completeness, accuracy
- **Citation Precision**: Correct resource references
- **Pedagogical Order**: Proper prerequisite sequencing
- **Response Time**: Query latency

---

## 9. Deployment Options

### 9.1 Local Development
```bash
docker-compose up
python src/main.py
```

### 9.2 Cloud Deployment
- **Database**: Managed PostgreSQL (AWS RDS, DigitalOcean, etc.)
- **Application**: Docker container on any cloud provider
- **LLM**: OpenRouter for production, Ollama for development

### 9.3 Fully Local (Privacy-Focused)
- Ollama for LLM
- sentence-transformers for embeddings
- Local PostgreSQL
- No external API calls

---

## 10. Future Enhancements

### 10.1 Potential Features
- Voice interface (speech-to-text, text-to-speech)
- Personalized learning paths
- Progress tracking and concept mastery
- Interactive visualizations of knowledge graph
- Multi-user support with individual learning profiles

### 10.2 Advanced GraphRAG Features
- Temporal knowledge (course version tracking)
- Uncertainty modeling (concept difficulty adaptation)
- Automated question generation
- Peer learning (student-generated content)

---

## 11. References

- [nano-graphrag](https://github.com/gusye1234/nano-graphrag): GraphRAG implementation
- [GraphRAG Paper](https://arxiv.org/pdf/2404.16130): Original Microsoft research
- [Course Website](https://pantelis.github.io/courses/ai/): Source material
- [Project Requirements](https://pantelis.github.io/aiml-common/projects/nlp/ai-tutor/): Assignment details

---

## Document Version
- **Version**: 1.0
- **Date**: December 1, 2025
- **Author**: Design Team
- **Status**: Initial Release
