import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from nano_graphrag import GraphRAG, QueryParam

from src.storage.database import Database, RawContentStorage
from src.graphrag.prompts import prompt  # Import custom prompts

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

load_dotenv()

class GraphBuilder:
    def __init__(
        self,
        config_path: str = "config.yaml",
        working_dir: Optional[str] = None
    ):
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
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        db_password = os.getenv('DB_PASSWORD', '')
        if '${DB_PASSWORD}' in str(config['database']['password']):
            config['database']['password'] = db_password
        
        openrouter_key = os.getenv('OPENROUTER_API_KEY', '')
        if '${OPENROUTER_API_KEY}' in str(config['llm']['openrouter']['api_key']):
            config['llm']['openrouter']['api_key'] = openrouter_key
        
        if '${OPENROUTER_API_KEY}' in str(config['embedding']['api_key']):
            config['embedding']['api_key'] = openrouter_key
        
        return config
    
    async def initialize(self):
        if self._initialized:
            logger.info("Graph Builder already initialized")
            return
        
        await self.db.connect()
        logger.info("Database connected")
        
        # Initialize nano-graphrag with custom prompts
        # The custom prompts from prompts.py are already loaded via the import
        self.rag = GraphRAG(
            working_dir=self.working_dir,
            
            # Enable naive RAG for simpler queries
            enable_naive_rag=self.config['graphrag'].get('enable_naive_rag', True),
            
            # Chunking configuration - OPTIMIZED
            chunk_token_size=self.config['graphrag'].get('chunk_size', 2400),
            chunk_overlap_token_size=self.config['graphrag'].get('chunk_overlap', 200),
            
            # LLM configuration - OPTIMIZED for better concurrency
            best_model_func=self._get_llm_func(),
            best_model_max_token_size=self.config['graphrag'].get('best_model_max_token_size', 8192),
            best_model_max_async=self.config['graphrag'].get('best_model_max_async', 4),
            
            cheap_model_func=self._get_llm_func(),
            cheap_model_max_token_size=self.config['graphrag'].get('cheap_model_max_token_size', 4096),
            cheap_model_max_async=self.config['graphrag'].get('cheap_model_max_async', 4),
            
            # Embedding configuration
            embedding_func=self._get_embedding_func(),
            embedding_batch_num=self.config['embedding'].get('batch_size', 32),
            
            # Entity extraction configuration - CRITICAL OPTIMIZATION
            entity_extract_max_gleaning=self.config['graphrag'].get('entity_extraction_max_gleaning', 0),
            
            # Community detection configuration - PREVENTS COMMUNITY EXPLOSION
            graph_cluster_algorithm=self.config['graphrag'].get('graph_cluster_algorithm', 'leiden'),
            max_graph_cluster_size=self.config['graphrag'].get('max_graph_cluster_size', 20),
            graph_cluster_seed=self.config['graphrag'].get('graph_cluster_seed', 0xDEADBEEF),
        )
        
        self._initialized = True
        logger.info("GraphRAG initialized with custom pedagogical prompts")
    
    def _get_llm_func(self):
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
        from nano_graphrag._llm import wrap_embedding_func_with_attrs
        from openai import AsyncOpenAI
        
        api_key = self.config['embedding']['api_key']
        base_url = self.config['embedding']['base_url']
        model = self.config['embedding']['model']
        embedding_dim = self.config['embedding']['dimension']
        
        # Create OpenAI client configured for OpenRouter
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url
        )
        
        async def embedding_func(texts: List[str]) -> List[List[float]]:
            response = await client.embeddings.create(
                model=model,
                input=texts
            )
            return [item.embedding for item in response.data]
        
        return wrap_embedding_func_with_attrs(
            embedding_dim=embedding_dim,
            max_token_size=8192
        )(embedding_func)
    
    def _get_progress_file_path(self) -> Path:
        """Get the path to the progress tracking file"""
        return Path(self.working_dir) / "build_progress.json"
    
    def _save_progress(self, progress_data: Dict[str, Any]) -> None:
        """Save progress to JSON file"""
        progress_file = self._get_progress_file_path()
        with open(progress_file, 'w') as f:
            json.dump(progress_data, f, indent=2)
        logger.debug(f"Progress saved to {progress_file}")
    
    def _load_progress(self) -> Optional[Dict[str, Any]]:
        """Load progress from JSON file if it exists"""
        progress_file = self._get_progress_file_path()
        if progress_file.exists():
            with open(progress_file, 'r') as f:
                return json.load(f)
        return None
    
    def _initialize_progress(self, all_content: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Initialize progress tracking with all documents"""
        progress = {
            'total_docs': len(all_content),
            'pending': [
                {
                    'id': content.get('id'),
                    'title': content.get('title', 'Unknown'),
                    'url': content.get('url', ''),
                    'content_type': content.get('content_type', 'unknown')
                }
                for content in all_content
            ],
            'processed': [],
            'failed': [],
            'skipped': [],
            'created_at': datetime.now().isoformat(),
            'last_updated': datetime.now().isoformat()
        }
        self._save_progress(progress)
        logger.info(f"Initialized progress file with {len(all_content)} documents")
        return progress
    
    def _mark_document_processed(self, progress: Dict[str, Any], doc_info: Dict[str, Any]) -> None:
        """Mark a document as processed and remove from pending"""
        progress['pending'] = [d for d in progress['pending'] if d['id'] != doc_info['id']]
        progress['processed'].append(doc_info)
        progress['last_updated'] = datetime.now().isoformat()
        self._save_progress(progress)
    
    def _mark_document_failed(self, progress: Dict[str, Any], doc_info: Dict[str, Any], error: str) -> None:
        """Mark a document as failed and remove from pending"""
        progress['pending'] = [d for d in progress['pending'] if d['id'] != doc_info['id']]
        doc_info['error'] = error
        progress['failed'].append(doc_info)
        progress['last_updated'] = datetime.now().isoformat()
        self._save_progress(progress)
    
    def _mark_document_skipped(self, progress: Dict[str, Any], doc_info: Dict[str, Any], reason: str) -> None:
        """Mark a document as skipped and remove from pending"""
        progress['pending'] = [d for d in progress['pending'] if d['id'] != doc_info['id']]
        doc_info['reason'] = reason
        progress['skipped'].append(doc_info)
        progress['last_updated'] = datetime.now().isoformat()
        self._save_progress(progress)
    
    async def build_graph_from_database(
        self,
        content_types: Optional[List[str]] = None,
        limit: Optional[int] = None,
        batch_size: int = 10,
        skip_url_patterns: Optional[List[str]] = None,
        resume: bool = False,
        fresh_start: bool = False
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
                resume: If True, resume from existing progress file
                fresh_start: If True, ignore existing progress and start fresh
        """
   
        if not self._initialized:
            await self.initialize()
        
        logger.info("=" * 80)
        logger.info("Starting GraphRAG build from PostgreSQL raw_content...")
        logger.info("=" * 80)
        
        # Handle progress tracking
        progress_file = self._get_progress_file_path()
        existing_progress = self._load_progress()
        
        if fresh_start and existing_progress:
            logger.info("Fresh start requested - removing existing progress file")
            progress_file.unlink()
            existing_progress = None
        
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
        
        # Initialize or load progress
        if resume and existing_progress:
            logger.info(f"Resuming from previous progress:")
            logger.info(f"  Already processed: {len(existing_progress['processed'])}")
            logger.info(f"  Already failed: {len(existing_progress['failed'])}")
            logger.info(f"  Already skipped: {len(existing_progress['skipped'])}")
            logger.info(f"  Remaining: {len(existing_progress['pending'])}")
            progress = existing_progress
            
            # Filter all_content to only include pending documents
            pending_ids = {doc['id'] for doc in progress['pending']}
            all_content = [doc for doc in all_content if doc.get('id') in pending_ids]
        else:
            progress = self._initialize_progress(all_content)
        
        # Initialize statistics
        stats = {
            'total_docs': progress['total_docs'],
            'processed': len(progress['processed']),
            'failed': len(progress['failed']),
            'skipped': len(progress['skipped']),
            'start_time': datetime.now()
        }
        
        # Process documents in batches
        for idx, content_doc in enumerate(all_content, 1):
            doc_info = {
                'id': content_doc.get('id'),
                'title': content_doc.get('title', 'Unknown'),
                'url': content_doc.get('url', ''),
                'content_type': content_doc.get('content_type', 'unknown')
            }
            
            try:
                # Extract text content
                text = content_doc.get('raw_content', '')
                title = doc_info['title']
                url = doc_info['url']
                
                # Skip .ipynb files
                if url.endswith('.ipynb'):
                    logger.info(f"[{idx}/{len(all_content)}] Skipping .ipynb file: {url}")
                    self._mark_document_skipped(progress, doc_info, "Jupyter notebook file")
                    stats['skipped'] += 1
                    continue
                
                content_type = doc_info['content_type']
                
                # Skip empty documents
                if not text or not text.strip():
                    logger.warning(f"[{idx}/{len(all_content)}] Skipping empty document: {title}")
                    self._mark_document_skipped(progress, doc_info, "Empty content")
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
                try:
                    await self.rag.ainsert(text_with_metadata)
                    self._mark_document_processed(progress, doc_info)
                    stats['processed'] += 1
                    logger.info(f"  ✓ Successfully processed: {title}")
                except Exception as insert_error:
                    # Handle EmptyNetworkError and other insertion errors
                    error_name = type(insert_error).__name__
                    if 'EmptyNetworkError' in error_name or 'empty' in str(insert_error).lower():
                        logger.warning(f"  ⚠ No entities extracted from: {title} (content too sparse or no valid concepts)")
                        self._mark_document_skipped(progress, doc_info, "No entities extracted")
                        stats['skipped'] += 1
                    else:
                        # Re-raise other errors to be caught by outer handler
                        raise
                
                # Small delay to avoid overwhelming the LLM API
                if idx % batch_size == 0:
                    logger.info(f"Completed batch. Progress: {stats['processed']}/{progress['total_docs']}")
                    await asyncio.sleep(1)
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"[{idx}/{len(all_content)}] ✗ Error processing {title}: {error_msg}")
                self._mark_document_failed(progress, doc_info, error_msg)
                stats['failed'] += 1
        
        stats['end_time'] = datetime.now()
        stats['duration'] = (stats['end_time'] - stats['start_time']).total_seconds()
        
        logger.info("=" * 80)
        logger.info("GraphRAG Build Complete!")
        logger.info(f"  Total documents: {stats['total_docs']}")
        logger.info(f"  Successfully processed: {stats['processed']}")
        logger.info(f"  Failed: {stats['failed']}")
        logger.info(f"  Skipped: {stats['skipped']}")
        logger.info(f"  Remaining: {len(progress['pending'])}")
        logger.info(f"  Duration: {stats['duration']:.2f} seconds")
        logger.info(f"  Progress file: {self._get_progress_file_path()}")
        logger.info("=" * 80)
        
        return stats
    
    async def query(
        self,
        query: str,
        mode: str = "local",
        max_tokens: int = 2000,
        top_k: int = 5
    ) -> str:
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
