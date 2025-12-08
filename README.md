# ERICA Tutor Chatbot
Theodossis Manavazian - tm3098@nyu.edu | Prabhjeet Singh - ps5390@nyu.edu


### An AI-powered tutoring chatbot using GraphRAG for intelligent question answering. See Findings and Methodology section for information on our process and how Erica works. 


**disclaimer: we leveraged the use of LLM's in order to guide us and help with implementation**
## Quickstart

### 1. Set up Python environment

Create and activate a virtual environment:

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Then edit `.env` and add your OpenRouter API key:

```
OPENROUTER_API_KEY=your_api_key_here
```

### 4. Start the Docker container

```bash
docker-compose up -d
```

### 5. Run the chatbot

```bash
python run_chatbot.py
```

The chatbot interface will be available in your browser at http://localhost:8000

# Findings and Methodology

## Data Collection Pipeline

We used Python to scrape our course site as defined in our `config.yaml`:

```yaml
scraper: 
  base_url: "https://pantelis.github.io/courses/ai/in-person.html"
  max_concurrent_requests: 5
  request_timeout: 30
  retry_attempts: 3
  rate_limit_delay: 1.0
  user_agent: "EricaBot/1.0 (AI Course Tutor)"
```

### How It Works

The scraper starts at the base URL and extracts the raw HTML content. From there, it identifies all links on the page and filters for those with the same base domain (`pantelis.github.io`). These matching links are then recursively scraped, continuing this process until all pages related to the AI course site have been discovered

All scraped content is stored in a PostgreSQL database table called `raw_content`, which is used for the graph building process

### Running the Ingestion Pipeline

The data ingestion pipeline is located at `scripts/run_ingestion.py`. To scrape the site yourself, run:

```bash
python3 scripts/run_ingestion.py --full-scrape
```

**Note:** Running the scraper is unnecessary for most use cases because the processed GraphRAG data is already included in the repository.

[URLs Scraped](SCRAPED_URLS.MD)


## GraphRAG Building

We used [nano-graphrag](https://github.com/gusye1234/nano-graphrag) to handle much of the heavy lifting, but we had to modify it to fit our specific use case. Out of the box, nano-graphrag doesn't generate the specific relationships we needed, such as "prerequisite", "explains", etc. 

### Custom Prompts for Relationship Extraction

We discovered that nano-graphrag uses a `PROMPTS` dictionary to build the graph. By altering some of these prompts (see `src/graphrag/prompts.py`), we were able to guide the graph building process to extract and create these custom relationships.

### LLM and Embedding Configuration

We used OpenRouter to handle the LLM infrastructure, which made it easy to integrate powerful models:

```yaml
llm:
  openrouter:
    api_key: "${OPENROUTER_API_KEY}"
    base_url: "https://openrouter.ai/api/v1"
    model: "qwen/qwen-2.5-7b-instruct"
    timeout: 120
    max_retries: 5

embedding:
  model: "qwen/qwen3-embedding-8b"
  api_key: "${OPENROUTER_API_KEY}"
  base_url: "https://openrouter.ai/api/v1"
  dimension: 4096
  batch_size: 32
```

- **Generation Model**: Qwen2.5 7B Instruct for entity and relationship extraction
- **Embeddings**: Qwen3 Embedding 8B (4096 dimensions)

### Chunking Strategy and Optimizations

We used a **1200 token chunk size** with a **100 token overlap** to maintain context between chunks while keeping processing manageable.

### Running the Graph Builder

To build the graph yourself (requires content in the `raw_content` database table) run the following commands. Once the first finishes we need to run the visualization script which powers the visualize.html file so we can actually view the graph.

```bash
python3 scripts/build_graph.py
python3 scripts/visualize_graph.py
```

**Important:** The graph building pipeline appends data to any existing graph in `/erica_graph`. If you want to start fresh, use the reset script to back up and clear the current graph:

```bash
bash scripts/reset_graph.sh
```

This will create a backup of the current graph before clearing the directory.


### Build Statistics

The complete graph generation took approximately **17.5 hours** to process **229 pages** of course content. We excluded certain files from the final graph, primarily Jupyter notebook (`.ipynb`) files, as their raw content was extremely large and contained a lot of noisy data that would have added minimal value. Some file's just plain failed to build as they had some parsing problems. we stored a list of these files in `/erica_graph/build_progress.json` the full graph and its dependancies are stored in the /erica_graph directory. by default the nanograph uses networkx.

![graph generation completed](images/Screenshot%202025-12-07%20113743.png)

all in all we managed to generate **3058 nodes** and **1869 edges**.

![full graph visualization](images/Screenshot%202025-12-07%20154610.png)
![example community 3](images/Screenshot%202025-12-07%20154813.png)
![example community 1](images/Screenshot%202025-12-07%20154648.png)
![example community 2](images/Screenshot%202025-12-07%20154710.png)
![token usage](images/Screenshot%202025-12-07%20181906.png)
In all the graph generation took around **67.7M tokens** which totalled to around **$4.80 worth** of api credits through OpenRouter. If you ask me, that's a small price to pay for such a computationally expensive process.

## Chat Interface and Query Pipeline

We used [Chainlit](https://github.com/Chainlit/chainlit), a Python chatbot framework that handles much of the UI heavy lifting for us

### Query Pipeline Architecture

When a user asks a question, the system follows a 5-step pipeline (implemented in `src/query/erica_query_engine.py`):

#### 1. **Extract Relevant Subgraph**
The query engine tokenizes the user's question and scores all nodes in the knowledge graph based on:
- **Direct token matches**: Exact matches in node names, titles, and aliases (highest priority)
- **Relationship matches**: Matches found in edge descriptions and connected nodes
- **Entity type priority**: Prioritizes CONCEPT, MODEL, and ALGORITHM nodes over generic DOCUMENT nodes

The top matching nodes become "seed nodes," and their immediate neighbors are included to provide context. This creates a focused subgraph of 15-20 nodes most relevant to the question.

#### 2. **Build Teaching Context**
From the subgraph, the system constructs a structured context that includes:
- Primary concept with description
- Additional seed concepts
- Related concepts with their relationships
- Edge descriptions showing how concepts connect (e.g., "prerequisite", "explains", "implements")

#### 3. **Generate Answer with LLM**
The context and question are sent to an LLM. We use a smaller, more efficient model for generation:

```yaml
llm-erica:
  openrouter:
    api_key: "${OPENROUTER_API_KEY}"
    base_url: "https://openrouter.ai/api/v1"
    model: "meta-llama/llama-3.2-1b-instruct"
    timeout: 120
    max_retries: 5
```

**Why Llama 3.2 1B?** We deliberately chose a smaller model because we constrain it to ONLY use the provided context. This prevents hallucinations and ensures all answers are grounded in the course material. The model acts as a "context-to-explanation" transformer rather than a knowledge source.

#### System Prompt (Context-Only Constraint)

The system prompt explicitly forbids the model from using its training data:

```
You are Erica, an AI tutor for an Introduction to AI course. 

    **CRITICAL RULE: You MUST ONLY use information from the Knowledge Graph Context provided in the user message. DO NOT add information from your training data or general knowledge. If the context doesn't contain enough information to fully answer the question, say so explicitly.**

    Your role is to:

    1. Explain concepts clearly using ONLY the provided context, building from fundamentals to complex ideas
    2. Provide concrete examples and Python code ONLY if they are present in the context
    3. Use the knowledge graph context provided to structure your explanation
    4. Be pedagogically sound - explain WHY concepts work, not just WHAT they are
    5. If the context lacks information to answer a question fully, acknowledge this limitation
    6. Structure explanations as:
       - Start with foundational concepts from the context
       - Explain the main concept with clear definitions from the context
       - Provide practical examples or code demonstrations if present in the context
       - Connect to related concepts that are in the context

    **CRITICAL LATEX FORMATTING RULES - FOLLOW EXACTLY:**
    
    FOR INLINE MATH (single variables, short expressions):
    - Use single dollar signs: $x_k$ or $f(x)$ 
    - Example: "The variable $x_k$ represents the state."
    
    FOR SINGLE-LINE DISPLAY EQUATIONS:
    - Use double dollar signs: $$f(x) = ax^2 + bx + c$$
    - Example: $$E = mc^2$$
    
    FOR MULTI-LINE ALIGNED EQUATIONS (MOST IMPORTANT):
    - You MUST wrap multi-line equations with \\begin{aligned} and \\end{aligned}
    - Use double backslash \\\\ for line breaks
    - Use & for alignment
    - Format EXACTLY like this:
      $$
      \\begin{aligned}
      x_{k+1} &= F(x_k) + G(x_k)u_k \\\\
      y_k &= H(x_k) + v_k
      \\end{aligned}
      $$
    
    **WHAT TO NEVER DO:**
    - ❌ NEVER use \\[ \\] or \\( \\) - these break rendering
    - ❌ NEVER use \\begin{equation} or \\begin{align} - use \\begin{aligned} instead
    - ❌ NEVER omit \\begin{aligned} for multi-line equations with & or \\\\
    - ❌ NEVER use single backslash \\ for line breaks - always use \\\\
    
    **CODE FORMATTING:**
    - Use proper markdown for code blocks with ```python

    Keep explanations concise but thorough. Use technical terminology but explain it clearly. Remember: ONLY use the provided context.
```

This ensures factual accuracy and prevents the model from "making things up." The prompt also includes detailed LaTeX formatting rules for mathematical equations and instructions for pedagogical explanations.

#### User Prompt Template

```
Using the following knowledge graph context, answer this question:

{user_question}

Knowledge Graph Context:
{context}

Provide a clear, pedagogical explanation that builds from prerequisites 
to the main concept.
```

#### 4. **Format Citations**
The system tracks which knowledge graph nodes were used and resolves their source chunks back to the original course pages, providing:
- List of knowledge graph nodes used
- Source document titles and URLs
- Links to visualize the subgraph

#### 5. **Save Subgraph Visualization**
The queried subgraph is automatically saved to `public/subgraph_data.json`, which can be visualized in the browser to see exactly which nodes and relationships were used to answer the question.

### Running the Chat Interface

Start the chatbot with:

```bash
python run_chatbot.py
```

The interface will be available at http://localhost:8000

## Example query flow 1
![chatbot](images/query1/Screenshot%202025-12-07%20182519.png)
![example question pic 1](images/query1/Screenshot%202025-12-07%20165223.png)
![example question pic 2](images/query1/Screenshot%202025-12-07%20165230.png)
![example question pic 3](images/query1/Screenshot%202025-12-07%20170911.png)

## Subgraph that was used as context to answer the question.
![SubGraph](images/query1/Screenshot%202025-12-07%20170924.png)

## Example query flow 2
![example question pic 1](images/query2/pic1.png)
![example question pic 2](images/query2/pic2.png)
![example question pic 3](images/query2/pic3.png)
![example question pic 4](images/query2/pic4.png)
![example question pic 5](images/query2/pic5.png)
![example question pic 6](images/query2/pic6.png)
![example question pic 7](images/query2/pic7.png)
![example question pic 8](images/query2/pic8.png)

## Subgraph that was used as context to answer the question.
![SubGraph](images/query2/pic9.png)

## Example query flow 3
![example question pic 1](images/query3/pic1.png)
![example question pic 2](images/query3/pic2.png)
![example question pic 3](images/query3/pic3.png)
![example question pic 4](images/query3/pic4.png)
![example question pic 5](images/query3/pic5.png)
![example question pic 6](images/query3/pic6.png)

## Subgraph that was used as context to answer the question.
![SubGraph](images/query3/pic7.png)