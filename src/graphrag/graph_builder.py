"""
Graph Builder for Erica - AI Course Tutor
Uses nano-graphrag with custom prompts to build knowledge graph from PostgreSQL raw content
"""

import asyncio
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from nano_graphrag import GraphRAG, QueryParam
from sentence_transformers import SentenceTransformer

from src.storage.database import Database, RawContentStorage
from src.graphrag.prompts import prompt  # Import custom prompts

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

load_dotenv()

class GraphBuilder:
    """
    Main Graph Builder class that orchestrates knowledge graph construction
    using nano-graphrag with custom pedagogical prompts and PostgreSQL raw content
    """
    
    def __init__(
        self,
        config_path: str = "config.yaml",
        working_dir: Optional[str] = None
    ):
        """
        Initialize Graph Builder
        
        Args:
            config_path: Path to configuration file
            working_dir: Working directory for GraphRAG storage (overrides config)
        """
        self.config = self._load_config(config_path)
        self.working_dir = working_dir or self.config['graphrag']['working_dir']
        Path(self.working_dir).mkdir(parents=True, exist_ok=True)
        
        # Initialize database connection for reading raw content
        self.db = Database(self.config['database'])
        self.raw_storage = RawContentStorage(self.db)
        
        # GraphRAG instance (will be initialized in async init)
        self.rag: Optional[GraphRAG] = None
        self._initialized = False
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from YAML file and expand environment variables"""
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        db_password = os.getenv('DB_PASSWORD', '')
        # Expand environment variables
        print("DB_PASSOWRD", db_password)
        if '${DB_PASSWORD}' in str(config['database']['password']):
            config['database']['password'] = db_password
        
        openrouter_key = os.getenv('OPENROUTER_API_KEY', '')
        if '${OPENROUTER_API_KEY}' in str(config['llm']['openrouter']['api_key']):
            config['llm']['openrouter']['api_key'] = openrouter_key
        
        # Also expand OPENROUTER_API_KEY for embedding config
        if '${OPENROUTER_API_KEY}' in str(config['embedding']['openrouter']['api_key']):
            config['embedding']['openrouter']['api_key'] = openrouter_key
        
        # Expand OPENAI_API_KEY for embedding config
        openai_key = os.getenv('OPENAI_API_KEY', '')
        if '${OPENAI_API_KEY}' in str(config['embedding']['openai']['api_key']):
            config['embedding']['openai']['api_key'] = openai_key
        
        return config
    
    async def initialize(self):
        """Initialize async components including database and GraphRAG"""
        if self._initialized:
            logger.info("Graph Builder already initialized")
            return
        
        # Connect to database
        await self.db.connect()
        logger.info("Database connected")
        
        # Initialize nano-graphrag with custom prompts
        # The custom prompts from prompts.py are already loaded via the import
        self.rag = GraphRAG(
            working_dir=self.working_dir,
            
            # Enable naive RAG for simpler queries
            enable_naive_rag=self.config['graphrag'].get('enable_naive_rag', True),
            
            # Chunking configuration
            chunk_token_size=self.config['graphrag'].get('chunk_size', 1200),
            chunk_overlap_token_size=self.config['graphrag'].get('chunk_overlap', 100),
            
            # LLM configuration
            best_model_func=self._get_llm_func(),
            best_model_max_token_size=self.config['graphrag'].get('best_model_max_token_size', 8192),
            best_model_max_async=self.config['graphrag'].get('best_model_max_async', 2),
            
            cheap_model_func=self._get_llm_func(),
            cheap_model_max_token_size=self.config['graphrag'].get('cheap_model_max_token_size', 4096),
            cheap_model_max_async=self.config['graphrag'].get('cheap_model_max_async', 2),
            
            # Embedding configuration
            embedding_func=self._get_embedding_func(),
            embedding_batch_num=self.config['embedding']['local'].get('batch_size', 32),
            
            # Entity extraction configuration
            entity_extract_max_gleaning=self.config['graphrag'].get('entity_extraction_max_gleaning', 1),
            
            # Community report configuration
            # Uses the concept_cluster_report prompt for generating summaries
        )
        
        self._initialized = True
        logger.info("GraphRAG initialized with custom pedagogical prompts")
    
    def _get_llm_func(self):
        """
        Get LLM function for OpenRouter
        """
        from openai import AsyncOpenAI
        
        # Create OpenAI client configured for OpenRouter with proper headers
        client = AsyncOpenAI(
            api_key=self.config['llm']['openrouter']['api_key'],
            base_url=self.config['llm']['openrouter']['base_url'],
            default_headers={
                "HTTP-Referer": "https://github.com/erica-ai-tutor",  # Optional but recommended
                "X-Title": "Erica AI Tutor"  # Optional but recommended
            }
        )
        
        async def llm_func(
            prompt,
            system_prompt=None,
            history_messages=[],
            **kwargs
        ) -> str:
            """OpenRouter LLM completion function"""
            # Build messages list
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            
            # Add history messages
            messages.extend(history_messages)
            
            # Add current prompt
            messages.append({"role": "user", "content": prompt})
            
            # Filter out nano-graphrag internal parameters that shouldn't be passed to OpenAI
            openai_kwargs = {k: v for k, v in kwargs.items() 
                           if k not in ['hashing_kv', 'mode', 'keyword_extraction']}
            
            # Call OpenAI API through OpenRouter
            response = await client.chat.completions.create(
                model=self.config['llm']['openrouter']['model'],
                messages=messages,
                **openai_kwargs
            )
            
            return response.choices[0].message.content
        
        return llm_func
    
    def _get_embedding_func(self):
        """
        Get embedding function based on configuration
        Supports OpenRouter (nomic-embed) and local sentence-transformers
        """
        from nano_graphrag._llm import wrap_embedding_func_with_attrs
        
        provider = self.config['embedding']['provider']
        
        if provider == "openai":
            # Use OpenAI for embeddings (RECOMMENDED)
            from openai import AsyncOpenAI
            
            api_key = self.config['embedding']['openai']['api_key']
            base_url = self.config['embedding']['openai']['base_url']
            model = self.config['embedding']['openai']['model']
            embedding_dim = self.config['embedding']['openai']['dimension']
            
            # Create OpenAI client
            client = AsyncOpenAI(
                api_key=api_key,
                base_url=base_url
            )
            
            async def embedding_func(texts: List[str]) -> List[List[float]]:
                """Generate embeddings using OpenAI API"""
                response = await client.embeddings.create(
                    model=model,
                    input=texts
                )
                return [item.embedding for item in response.data]
            
            return wrap_embedding_func_with_attrs(
                embedding_dim=embedding_dim,
                max_token_size=8192
            )(embedding_func)
        
        elif provider == "openrouter":
            # Use OpenRouter for embeddings with OpenAI-compatible API
            from nano_graphrag._llm import wrap_embedding_func_with_attrs
            from openai import AsyncOpenAI
            
            api_key = self.config['embedding']['openrouter']['api_key']
            base_url = self.config['embedding']['openrouter']['base_url']
            model = self.config['embedding']['openrouter']['model']
            embedding_dim = self.config['embedding']['openrouter']['dimension']
            
            # Create OpenAI client configured for OpenRouter
            client = AsyncOpenAI(
                api_key=api_key,
                base_url=base_url
            )
            
            async def embedding_func(texts: List[str]) -> List[List[float]]:
                """Generate embeddings using OpenRouter OpenAI-compatible API"""
                response = await client.embeddings.create(
                    model=model,
                    input=texts
                )
                return [item.embedding for item in response.data]
            
            return wrap_embedding_func_with_attrs(
                embedding_dim=embedding_dim,
                max_token_size=8192
            )(embedding_func)
        
        elif provider == "ollama":
            # Use Ollama for embeddings (nomic-embed-text)
            import ollama
            
            model = self.config['embedding']['ollama']['model']
            embedding_dim = self.config['embedding']['ollama']['dimension']
            
            async def embedding_func(texts: List[str]) -> List[List[float]]:
                """Generate embeddings using Ollama"""
                embeddings = []
                for text in texts:
                    response = ollama.embeddings(model=model, prompt=text)
                    embeddings.append(response['embedding'])
                return embeddings
            
            return wrap_embedding_func_with_attrs(
                embedding_dim=embedding_dim,
                max_token_size=8192
            )(embedding_func)
        
        elif provider == "local":
            # Use local sentence-transformers
            model_name = self.config['embedding']['local']['model']
            device = self.config['embedding']['local'].get('device', 'cpu')
            embedding_dim = self.config['embedding']['local']['dimension']
            
            # Initialize sentence transformer model
            model = SentenceTransformer(model_name, device=device)
            
            async def embedding_func(texts: List[str]) -> List[List[float]]:
                """Generate embeddings using local sentence-transformers"""
                # sentence-transformers encode is synchronous, but we wrap it for async context
                embeddings = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
                return embeddings.tolist()
            
            return wrap_embedding_func_with_attrs(
                embedding_dim=embedding_dim,
                max_token_size=8192
            )(embedding_func)
        
        else:
            raise ValueError(f"Unknown embedding provider: {provider}")
    
    async def build_graph_from_database(
        self,
        content_types: Optional[List[str]] = None,
        limit: Optional[int] = None,
        batch_size: int = 10
    ) -> Dict[str, Any]:
        """
        Build knowledge graph from raw content stored in PostgreSQL
        
        The custom prompts (concept_extraction, relationship_extraction, etc.)
        defined in prompts.py will be used by nano-graphrag to extract:
        - Concepts with difficulty levels, aliases, and definitions
        - Resources (PDFs, videos, web pages, slides)
        - Examples (worked examples, code snippets)
        - Relationships (prereq_of, explains, exemplifies, near_transfer)
        
        Args:
            content_types: List of content types to process (e.g., ['web', 'pdf'])
                         If None, processes all types
            limit: Maximum number of documents to process
            batch_size: Number of documents to process in each batch
        
        Returns:
            Dictionary with build statistics
        """
        if not self._initialized:
            await self.initialize()
        
        logger.info("=" * 80)
        logger.info("Starting GraphRAG build from PostgreSQL raw_content...")
        logger.info("=" * 80)
        
        # Fetch raw content from database
        if content_types:
            all_content = []
            for content_type in content_types:
                content = await self.raw_storage.get_by_type(content_type, limit=limit)
                all_content.extend(content)
        else:
            all_content = await self.raw_storage.get_all(limit=limit)
        
        logger.info(f"Retrieved {len(all_content)} documents from database")
        
        if not all_content:
            logger.warning("No content found in database!")
            return {
                'total_docs': 0,
                'processed': 0,
                'failed': 0,
                'skipped': 0
            }
        
        # Initialize statistics
        stats = {
            'total_docs': len(all_content),
            'processed': 0,
            'failed': 0,
            'skipped': 0,
            'start_time': datetime.now()
        }
        
        # Process documents in batches
        for idx, content_doc in enumerate(all_content, 1):
            try:
                # Extract text content
                text = content_doc.get('raw_content', '')
                title = content_doc.get('title', 'Unknown')
                url = content_doc.get('url', '')
                content_type = content_doc.get('content_type', 'unknown')
                
                if not text or not text.strip():
                    logger.warning(f"[{idx}/{len(all_content)}] Skipping empty document: {title}")
                    stats['skipped'] += 1
                    continue
                
                logger.info(f"[{idx}/{len(all_content)}] Processing: {title}")
                logger.info(f"  Type: {content_type} | URL: {url}")
                logger.info(f"  Content length: {len(text)} chars")
                
                # Add metadata to help with context
                text_with_metadata = f"""
Document Title: {title}
Source URL: {url}
Content Type: {content_type}

{text}
"""
                
                # Insert into GraphRAG - this will:
                # 1. Chunk the text
                # 2. Extract concepts, resources, examples using concept_extraction prompt
                # 3. Extract relationships using relationship_extraction prompt
                # 4. Build entity graph
                # 5. Create community summaries using concept_cluster_report prompt
                await self.rag.ainsert(text_with_metadata)
                
                stats['processed'] += 1
                logger.info(f"  ✓ Successfully processed: {title}")
                
                # Small delay to avoid overwhelming the LLM API
                if idx % batch_size == 0:
                    logger.info(f"Completed batch. Progress: {stats['processed']}/{len(all_content)}")
                    await asyncio.sleep(1)
                
            except Exception as e:
                logger.error(f"[{idx}/{len(all_content)}] ✗ Error processing {content_doc.get('title', 'Unknown')}: {e}")
                stats['failed'] += 1
        
        stats['end_time'] = datetime.now()
        stats['duration'] = (stats['end_time'] - stats['start_time']).total_seconds()
        
        logger.info("=" * 80)
        logger.info("GraphRAG Build Complete!")
        logger.info(f"  Total documents: {stats['total_docs']}")
        logger.info(f"  Successfully processed: {stats['processed']}")
        logger.info(f"  Failed: {stats['failed']}")
        logger.info(f"  Skipped: {stats['skipped']}")
        logger.info(f"  Duration: {stats['duration']:.2f} seconds")
        logger.info("=" * 80)
        
        return stats
    
    async def query(
        self,
        query: str,
        mode: str = "local",
        max_tokens: int = 2000,
        top_k: int = 5
    ) -> str:
        """
        Query the knowledge graph
        
        Args:
            query: User query about course content
            mode: Query mode - 'local', 'global', or 'naive'
                - 'local': Focus on specific entities and their immediate relationships
                - 'global': Use community summaries for broader understanding
                - 'naive': Simple vector similarity search
            max_tokens: Maximum tokens in response
            top_k: Number of top results to consider
        
        Returns:
            Response string answering the query
        """
        if not self._initialized:
            await self.initialize()
        
        logger.info(f"Querying GraphRAG: '{query}' (mode={mode})")
        
        param = QueryParam(
            mode=mode,
            only_need_context=False,
            top_k=top_k,
            max_token_for_text_unit=max_tokens,
            max_token_for_global_context=max_tokens,
            max_token_for_local_context=max_tokens
        )
        
        response = await self.rag.aquery(query, param=param)
        
        logger.info(f"Query completed. Response length: {len(response)} chars")
        
        return response
    
    async def get_graph_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about the constructed knowledge graph
        
        Returns:
            Dictionary with graph statistics
        """
        if not self._initialized:
            await self.initialize()
        
        try:
            # Access nano-graphrag's internal storage to get statistics
            # The graph data is stored in the working_dir
            working_path = Path(self.working_dir)
            
            stats = {
                'working_dir': self.working_dir,
                'storage_exists': working_path.exists(),
            }
            
            # Check for various storage files
            storage_files = [
                'text_chunks.json',
                'entities.json', 
                'relationships.json',
                'communities.json',
                'graph_chunk_entity_relation.graphml'
            ]
            
            for file in storage_files:
                file_path = working_path / file
                stats[file] = {
                    'exists': file_path.exists(),
                    'size_kb': file_path.stat().st_size / 1024 if file_path.exists() else 0
                }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting graph statistics: {e}")
            return {'error': str(e)}
    
    async def export_graph(self, output_format: str = "graphml") -> str:
        """
        Export the knowledge graph to a file
        
        Args:
            output_format: Format to export ('graphml', 'json', 'cypher')
        
        Returns:
            Path to the exported file
        """
        if not self._initialized:
            await self.initialize()
        
        # Nano-graphrag stores the graph in working_dir
        # The graph is already in GraphML format at:
        # {working_dir}/graph_chunk_entity_relation.graphml
        
        working_path = Path(self.working_dir)
        graphml_path = working_path / "graph_chunk_entity_relation.graphml"
        
        if not graphml_path.exists():
            raise FileNotFoundError(
                f"GraphML file not found at {graphml_path}. "
                "Make sure you've built the graph first using build_graph_from_database()."
            )
        
        logger.info(f"Graph is available at: {graphml_path}")
        
        if output_format == "graphml":
            return str(graphml_path)
        
        # For other formats, we could add conversion logic here
        # For now, just return the GraphML path
        logger.warning(f"Format '{output_format}' not yet supported, returning GraphML path")
        return str(graphml_path)
    
    async def cleanup(self):
        """Clean up resources and close connections"""
        if self.db and self.db.pool:
            await self.db.disconnect()
            logger.info("Database connection closed")
        
        self._initialized = False
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.cleanup()


async def main():
    """
    Example usage of GraphBuilder
    """
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize builder
    builder = GraphBuilder()
    
    try:
        await builder.initialize()
        
        # Build graph from all content in database
        print("\n" + "=" * 80)
        print("BUILDING KNOWLEDGE GRAPH FROM DATABASE")
        print("=" * 80)
        
        stats = await builder.build_graph_from_database(
            # content_types=['web', 'pdf'],  # Optionally filter by type
            limit=None,  # Process all documents
            batch_size=10
        )
        
        print(f"\nBuild Statistics:")
        print(f"  Processed: {stats['processed']}/{stats['total_docs']}")
        print(f"  Duration: {stats['duration']:.2f} seconds")
        
        # Get graph statistics
        print("\n" + "=" * 80)
        print("GRAPH STATISTICS")
        print("=" * 80)
        
        graph_stats = await builder.get_graph_statistics()
        for key, value in graph_stats.items():
            print(f"  {key}: {value}")
        
        # Example query
        print("\n" + "=" * 80)
        print("EXAMPLE QUERY")
        print("=" * 80)
        
        query = "What are the key concepts in artificial intelligence?"
        print(f"\nQuery: {query}\n")
        
        response = await builder.query(query, mode="local")
        print(f"Response:\n{response}")
        
        # Export graph
        print("\n" + "=" * 80)
        print("EXPORTING GRAPH")
        print("=" * 80)
        
        graph_path = await builder.export_graph()
        print(f"\nGraph exported to: {graph_path}")
        
    finally:
        await builder.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
