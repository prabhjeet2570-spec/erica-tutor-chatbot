# Erica - AI Course Tutor 🎓

An intelligent AI-powered tutor for the "Introduction to Artificial Intelligence" course using GraphRAG technology. Erica can answer questions, provide explanations with proper citations (including timecodes for videos and page numbers for PDFs), and guide students through learning with pedagogically-structured responses.

## 🌟 Features

- **Knowledge Graph-based RAG**: Leverages GraphRAG for deep semantic understanding
- **Multi-modal Content**: Processes web pages, videos, PDFs, and slides
- **Pedagogical Responses**: Organizes answers by prerequisite concepts (simple → complex)
- **Precise Citations**: Returns exact references with timecodes and page numbers
- **Hot-swappable LLMs**: Switch between local (Ollama) and remote (OpenRouter) providers
- **Interactive Chat UI**: Built with Gradio for easy interaction

## 🚀 Quick Start

### Prerequisites

- Python 3.9 or higher
- Docker and Docker Compose
- (Optional) NVIDIA GPU with 8GB+ VRAM for local LLM

### 1. Clone and Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/ai-course-tutor.git
cd ai-course-tutor

# Copy environment template
cp .env.example .env

# Edit .env and add your API keys (if using remote LLM)
nano .env
```

### 2. Start Services

```bash
# Start PostgreSQL and Ollama
docker-compose up -d

# Wait for services to be ready
docker-compose ps
```

### 3. Install Python Dependencies

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Setup Ollama (for local LLM)

```bash
# Pull the Qwen model
docker exec -it erica_ollama ollama pull qwen2.5:7b

# Verify
docker exec -it erica_ollama ollama list
```

### 5. Initialize Database

```bash
# Run database initialization
python scripts/init_database.py
```

## 📖 Documentation

Comprehensive documentation is available in the following files:

- **[DESIGN.md](DESIGN.md)** - System architecture and design decisions
- **[TECHNICAL_SPECS.md](TECHNICAL_SPECS.md)** - Database schemas, APIs, and specifications
- **[LLM_CONFIGURATION.md](LLM_CONFIGURATION.md)** - Hot-swappable LLM setup guide
- **[PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md)** - Directory layout and file organization

## 🔧 Configuration

Edit `config.yaml` to configure the system:

```yaml
llm:
  provider: "ollama"  # Switch to "openrouter" for remote LLM

database:
  host: "localhost"
  database: "erica_db"
  
scraper:
  base_url: "https://pantelis.github.io/courses/ai/"
```

### Switching LLM Providers

**Local (Ollama) - Free, Private**
```yaml
llm:
  provider: "ollama"
```

**Remote (OpenRouter) - Fast, Affordable**
```yaml
llm:
  provider: "openrouter"
```

Set your API key in `.env`:
```bash
OPENROUTER_API_KEY=your_key_here
```

## 📊 Project Milestones

### M1: Environment Setup ✅
- Docker Compose configuration
- PostgreSQL with pgvector
- Ollama setup
- Project structure

### M2: Ingestion Pipeline (In Progress)
- Web scraper implementation
- Content extraction
- Raw data storage

### M3: GraphRAG Construction (Planned)
- Custom PostgreSQL storage
- Entity and relationship extraction
- Knowledge graph building

### M4: Query & Generation (Planned)
- Query processing pipeline
- Subgraph selection
- Response generation
- Gradio UI

## 🎯 Usage Examples

### Scraping Course Content

```python
from src.scraper import CourseContentScraper

scraper = CourseContentScraper()
await scraper.scrape_course_site()
```

### Building Knowledge Graph

```python
from nano_graphrag import GraphRAG
from src.llm.llm_factory import LLMFactory

# Load configuration
config = LLMFactory.load_config("config.yaml")
llm_func = LLMFactory.create_llm_func(config)

# Initialize GraphRAG
graph_rag = GraphRAG(
    working_dir="./erica_graph",
    best_model_func=llm_func,
    cheap_model_func=llm_func,
)

# Insert content
with open("course_content.txt") as f:
    await graph_rag.ainsert(f.read())
```

### Querying the System

```python
# Query the knowledge graph
query = "What is reinforcement learning?"
result = await graph_rag.aquery(query)
print(result)
```

### Running the Chat Interface

```bash
python src/ui/gradio_app.py
```

Then open http://localhost:7860 in your browser.

## 🏗️ Project Structure

```
ai-course-tutor/
├── config.yaml                 # Main configuration file
├── docker-compose.yml          # Docker services
├── requirements.txt            # Python dependencies
├── .env.example               # Environment variables template
│
├── docs/                      # Documentation
│   ├── DESIGN.md
│   ├── TECHNICAL_SPECS.md
│   └── LLM_CONFIGURATION.md
│
├── src/                       # Source code
│   ├── scraper/              # Web scraping
│   ├── graphrag/             # GraphRAG implementation
│   ├── query/                # Query processing
│   ├── llm/                  # LLM factory
│   └── ui/                   # Gradio interface
│
├── scripts/                   # Utility scripts
│   ├── init_database.py      # Database initialization
│   └── scrape_course.py      # Course scraping
│
├── data/                      # Data storage
│   ├── raw/                  # Raw scraped content
│   └── processed/            # Processed data
│
└── notebooks/                 # Jupyter notebooks
    ├── m2_ingestion.ipynb
    ├── m3_visualization.ipynb
    └── m4_evaluation.ipynb
```

## 📝 Development

### Code Style

This project uses:
- **Black** for code formatting
- **isort** for import sorting
- **flake8** for linting
- **mypy** for type checking

```bash
# Format code
black src/

# Sort imports
isort src/

# Run linter
flake8 src/

# Type check
mypy src/
```

### Git Workflow

1. Create a feature branch: `git checkout -b feature/your-feature`
2. Make changes and commit: `git commit -am "Add feature"`
3. Push to branch: `git push origin feature/your-feature`
4. Create Pull Request

## 🐛 Troubleshooting

### Ollama Issues

**Problem**: Model not found
```bash
docker exec -it erica_ollama ollama pull qwen2.5:7b
```

**Problem**: Out of memory
- Use smaller model: `qwen2.5:3b`
- Reduce context window in config

### Database Issues

**Problem**: Connection refused
```bash
# Check if PostgreSQL is running
docker-compose ps

# View logs
docker-compose logs postgres
```

**Problem**: pgvector extension missing
```bash
# Connect to database
docker exec -it erica_postgres psql -U erica -d erica_db

# Enable extension
CREATE EXTENSION IF NOT EXISTS vector;
```

### Performance Issues

**Problem**: Slow LLM inference
- Switch to OpenRouter in `config.yaml`
- Reduce `max_async` in configuration
- Use smaller model

## 💰 Cost Estimation

### Using Local Ollama
- **Cost**: Free
- **Time**: 2-4 hours for full ingestion (with decent GPU)

### Using OpenRouter (Qwen2.5-7B)
- **Cost**: $0.50-2.00 for full course ingestion
- **Time**: 15-30 minutes

## 🤝 Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- [nano-graphrag](https://github.com/gusye1234/nano-graphrag) - GraphRAG implementation
- [Ollama](https://ollama.com/) - Local LLM inference
- [Gradio](https://gradio.app/) - UI framework
- Course materials from [pantelis.github.io](https://pantelis.github.io/courses/ai/)

## 📞 Contact

For questions or issues, please:
- Open an issue on GitHub
- Email: your.email@example.com
- Discord: [Join our community](https://discord.gg/your-invite)

## ⭐ Star History

If you find this project helpful, please consider giving it a star!

---

**Built with ❤️ for AI education**
