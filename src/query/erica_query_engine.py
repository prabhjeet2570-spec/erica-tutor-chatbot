import networkx as nx
from typing import List, Dict, Tuple, Iterable, Any
import re
import json
from pathlib import Path
from collections import Counter, deque
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.latex_validator import validate_and_fix_latex

LOW_SIGNAL_TOKENS = {
    'ai', 'ml', 'model', 'models', 'agent', 'agents', 'engineering', 'course',
    'introduction', 'intro', 'learning', 'learn', 'understanding', 'foundation',
    'foundations', 'notes', 'lecture', 'lectures', 'assignment', 'project', 'overview',
    'concept', 'concepts', 'topic', 'topics', 'example', 'examples', 'document',
    'documents', 'guide', 'guides', 'tutorial', 'tutorials', 'exercise', 'exercises'
}

class EricaQueryEngine:
    
    def __init__(self, graphml_path: str):
        self.G = nx.read_graphml(graphml_path)
        print(f"Loaded graph: {self.G.number_of_nodes()} nodes, {self.G.number_of_edges()} edges")
        
        # Load chunk metadata for citations
        self.chunk_metadata = self._load_chunk_metadata(graphml_path)
        print(f"Loaded metadata for {len(self.chunk_metadata)} chunks")
        
    def _load_chunk_metadata(self, graphml_path: str) -> Dict[str, Dict[str, str]]:
        """Load and parse chunk metadata from kv_store files"""
        working_dir = Path(graphml_path).parent
        chunks_file = working_dir / "kv_store_text_chunks.json"
        full_docs_file = working_dir / "kv_store_full_docs.json"
        
        if not chunks_file.exists():
            print(f"Warning: Chunk metadata file not found at {chunks_file}")
            return {}
        
        try:
            # Load chunks data
            with open(chunks_file, 'r') as f:
                chunks_data = json.load(f)
            
            # Load full documents data for metadata lookup
            doc_metadata_cache = {}
            if full_docs_file.exists():
                with open(full_docs_file, 'r') as f:
                    full_docs = json.load(f)
                
                # Parse metadata from each full document
                for doc_id, doc_info in full_docs.items():
                    content = doc_info.get('content', '')
                    
                    # Extract title using regex
                    title_match = re.search(r'Document Title:\s*(.+?)(?:\n|Source URL:)', content)
                    title = title_match.group(1).strip() if title_match else "Unknown Document"
                    
                    # Extract URL using regex
                    url_match = re.search(r'Source URL:\s*(.+?)(?:\n|Content Type:)', content)
                    url = url_match.group(1).strip() if url_match else ""
                    
                    # Extract content type
                    type_match = re.search(r'Content Type:\s*(.+?)(?:\n|$)', content)
                    content_type = type_match.group(1).strip() if type_match else "unknown"
                    
                    doc_metadata_cache[doc_id] = {
                        'title': title,
                        'url': url,
                        'content_type': content_type
                    }
            
            # Map chunk IDs to metadata using full_doc_id
            metadata = {}
            for chunk_id, chunk_info in chunks_data.items():
                full_doc_id = chunk_info.get('full_doc_id', '')
                
                if full_doc_id and full_doc_id in doc_metadata_cache:
                    # Use cached metadata from full document
                    metadata[chunk_id] = {
                        **doc_metadata_cache[full_doc_id],
                        'full_doc_id': full_doc_id
                    }
                else:
                    # Fallback: try to parse from chunk content
                    content = chunk_info.get('content', '')
                    title_match = re.search(r'Document Title:\s*(.+?)(?:\n|Source URL:)', content)
                    title = title_match.group(1).strip() if title_match else "Unknown Document"
                    
                    url_match = re.search(r'Source URL:\s*(.+?)(?:\n|Content Type:)', content)
                    url = url_match.group(1).strip() if url_match else ""
                    
                    type_match = re.search(r'Content Type:\s*(.+?)(?:\n|$)', content)
                    content_type = type_match.group(1).strip() if type_match else "unknown"
                    
                    metadata[chunk_id] = {
                        'title': title,
                        'url': url,
                        'content_type': content_type,
                        'full_doc_id': full_doc_id
                    }
            
            return metadata
            
        except Exception as e:
            print(f"Error loading chunk metadata: {e}")
            return {}
    
    def _tokenize(self, text: str) -> List[str]:
        if not text:
            return []
        return re.findall(r'\w+', text.lower())

    def _get_neighbors(self, node_id: str) -> List[str]:
        neighbors = set()
        if self.G.is_directed():
            neighbors.update(self.G.successors(node_id))
            neighbors.update(self.G.predecessors(node_id))
        else:
            neighbors.update(self.G.neighbors(node_id))
        neighbors.discard(node_id)
        return list(neighbors)

    def _collect_edge_records(self, source: str, target: str) -> List[Dict[str, Any]]:
        edge_data = self.G.get_edge_data(source, target, default={})
        records: List[Dict[str, Any]] = []

        if not edge_data:
            return records

        def build_record(attrs: Dict[str, Any]) -> Dict[str, Any]:
            return {
                'source': source,
                'target': target,
                'description': attrs.get('description', ''),
                'relation_type': attrs.get('relation_type', attrs.get('type', '')),
                'weight': attrs.get('weight', 1.0)
            }

        if any(key in edge_data for key in ('description', 'relation_type', 'type')):
            records.append(build_record(edge_data))
        else:
            for attrs in edge_data.values():
                if isinstance(attrs, dict):
                    records.append(build_record(attrs))

        return records

    def _extract_edge_descriptions(self, source: str, target: str) -> Iterable[str]:
        records = self._collect_edge_records(source, target)
        if records:
            return [record.get('description', '') for record in records if record.get('description')]

        reverse_records = self._collect_edge_records(target, source)
        return [record.get('description', '') for record in reverse_records if record.get('description')]

    def _normalize_aliases(self, aliases: Any) -> str:
        if not aliases:
            return ""
        if isinstance(aliases, str):
            return aliases
        if isinstance(aliases, list):
            return " ".join(aliases)
        return str(aliases)

    def _score_text(self, token_freq: Counter, text: str, weight: float) -> float:
        if not text:
            return 0.0
        text_lower = text.lower()
        score = 0.0
        for token, freq in token_freq.items():
            if len(token) <= 2:
                continue
            count = text_lower.count(token)
            if count:
                score += count * freq * weight
        return score

    def _filter_tokens(self, tokens: List[str]) -> List[str]:
        filtered = [tok for tok in tokens if len(tok) > 2 and tok not in LOW_SIGNAL_TOKENS]
        if filtered:
            return filtered
        return [tok for tok in tokens if len(tok) > 2]

    def find_relevant_concepts(self, query: str, top_k: int = 10) -> List[Tuple[str, float]]:
        query_tokens = self._tokenize(query.lower())
        if not query_tokens:
            return []

        filtered_tokens = self._filter_tokens(query_tokens)
        if not filtered_tokens:
            return []

        token_freq = Counter(filtered_tokens)
        node_scores: Dict[str, float] = {}
        direct_hits: Dict[str, int] = {}
        relation_hits: Dict[str, int] = {}
        token_set = set(token_freq.keys())

        for node_id, data in self.G.nodes(data=True):
            title = data.get('title', node_id)
            aliases = self._normalize_aliases(data.get('aliases', ''))

            node_id_lower = node_id.lower()
            title_lower = title.lower()
            alias_lower = aliases.lower()

            score = 0.0
            score += self._score_text(token_freq, node_id_lower, 5.0)
            score += self._score_text(token_freq, title_lower, 7.0)
            score += self._score_text(token_freq, alias_lower, 4.0)

            node_terms = set(self._tokenize(node_id))
            node_terms.update(self._tokenize(title))
            node_terms.update(self._tokenize(aliases))
            direct_matches = node_terms & token_set
            if direct_matches:
                score += len(direct_matches) * 50.0
                direct_hits[node_id] = direct_hits.get(node_id, 0) + len(direct_matches)

            if score > 0:
                node_scores[node_id] = node_scores.get(node_id, 0.0) + score

        processed_pairs = set()
        for node_id in self.G.nodes:
            neighbors = self._get_neighbors(node_id)
            for neighbor in neighbors:
                if neighbor not in self.G.nodes:
                    continue
                pair_key = tuple(sorted((node_id, neighbor)))
                if pair_key in processed_pairs:
                    continue
                processed_pairs.add(pair_key)

                edge_records = self._collect_edge_records(node_id, neighbor)
                if not edge_records:
                    continue

                neighbor_data = self.G.nodes[neighbor]
                relation_header = f"{node_id} {neighbor} {neighbor_data.get('title', neighbor)}"
                neighbor_terms = set(self._tokenize(neighbor))
                neighbor_terms.update(self._tokenize(neighbor_data.get('title', neighbor)))
                neighbor_terms.update(self._tokenize(self._normalize_aliases(neighbor_data.get('aliases', ''))))

                for record in edge_records:
                    relation_text = " ".join(
                        [
                            relation_header,
                            record.get('relation_type', ''),
                            record.get('description', '')
                        ]
                    )
                    relation_score = self._score_text(token_freq, relation_text, 6.0)
                    relation_terms = set(self._tokenize(relation_text))
                    direct_relation_hits = relation_terms & token_set
                    if direct_relation_hits:
                        hit_count = len(direct_relation_hits)
                        relation_score += hit_count * 10.0
                        relation_hits[node_id] = relation_hits.get(node_id, 0) + hit_count
                        relation_hits[neighbor] = relation_hits.get(neighbor, 0) + hit_count
                    neighbor_match_count = len(neighbor_terms & token_set)
                    if neighbor_match_count:
                        relation_score += neighbor_match_count * 20.0
                        relation_hits[node_id] = relation_hits.get(node_id, 0) + neighbor_match_count
                        relation_hits[neighbor] = relation_hits.get(neighbor, 0) + neighbor_match_count

                    if relation_score > 0:
                        node_scores[node_id] = node_scores.get(node_id, 0.0) + relation_score
                        node_scores[neighbor] = node_scores.get(neighbor, 0.0) + relation_score

        priority_map = {
            "CONCEPT": 4,
            "MODEL": 4,
            "ALGORITHM": 4,
            "TECHNOLOGY": 3,
            "METHOD": 3,
            "EVENT": 2,
            "DOCUMENT": 1
        }

        candidates = []
        for node_id, score in node_scores.items():
            data = self.G.nodes.get(node_id, {})
            entity_type = (data.get('entity_type', '') or '').strip('"').upper()
            candidates.append(
                (
                    node_id,
                    score,
                    direct_hits.get(node_id, 0),
                    relation_hits.get(node_id, 0),
                    priority_map.get(entity_type, 0)
                )
            )

        def sort_key(item):
            node, score, direct_hit, rel_hit, entity_priority = item
            return (
                direct_hit > 0,
                rel_hit > 0,
                entity_priority,
                score
            )

        candidates.sort(key=sort_key, reverse=True)
        direct_candidates = [c for c in candidates if c[2] > 0]
        relation_candidates = [c for c in candidates if c[2] == 0 and c[3] > 0]
        fallback_candidates = [c for c in candidates if c[2] == 0 and c[3] == 0]

        ordered = (direct_candidates + relation_candidates + fallback_candidates)[:top_k]
        return [(node, score) for node, score, *_ in ordered]
    
    def get_related_concepts(self, concept_node: str, max_neighbors: int = 15) -> List[str]:
        if concept_node not in self.G:
            return []

        neighbors = self._get_neighbors(concept_node)
        return neighbors[:max_neighbors]
    
    def get_teaching_subgraph(
        self,
        query: str,
        max_seed_nodes: int = 4,
        neighbors_per_seed: int = 8,
        max_nodes: int = 20
    ) -> Dict:
        matched_concepts = self.find_relevant_concepts(query, top_k=max_seed_nodes * 5)

        if not matched_concepts:
            return {'error': 'No matching concepts found'}
        
        # Get seed nodes - top matching concepts
        seed_nodes = [concept for concept, score in matched_concepts[:max_seed_nodes]]
        primary_concept = seed_nodes[0]
        
        # Collect all nodes: seed nodes + their neighbors
        all_nodes = list(seed_nodes)
        for seed in seed_nodes[:max_seed_nodes]:
            related_concepts = self.get_related_concepts(seed, max_neighbors=neighbors_per_seed)
            all_nodes.extend(related_concepts)
        
        # Remove duplicates while preserving order
        all_nodes = list(dict.fromkeys(all_nodes))
        
        # Limit to max_nodes
        all_nodes = all_nodes[:max_nodes]
        
        # Get related concepts for primary (for context building)
        related_concepts = self.get_related_concepts(primary_concept, max_neighbors=15)
        
        # Extract node details
        node_details = {}
        for node in all_nodes:
            if node in self.G.nodes:
                data = self.G.nodes[node]
                node_details[node] = {
                    'description': data.get('description', ''),
                    'source_id': data.get('source_id', ''),
                    'entity_type': data.get('entity_type', '')
                }
        
        # Extract edges between nodes in the subgraph
        edges = []
        processed_pairs = set()
        for node1 in all_nodes:
            if node1 in self.G:
                for node2 in all_nodes:
                    if node1 != node2 and node2 in self.G:
                        pair_key = tuple(sorted((node1, node2)))
                        if pair_key in processed_pairs:
                            continue
                        
                        if self.G.has_edge(node1, node2):
                            processed_pairs.add(pair_key)
                            edge_records = self._collect_edge_records(node1, node2)
                            for record in edge_records:
                                edges.append({
                                    'from': record['source'],
                                    'to': record['target'],
                                    'label': record.get('relation_type', 'relates_to'),
                                    'description': record.get('description', ''),
                                    'weight': record.get('weight', 1.0)
                                })
                        elif self.G.has_edge(node2, node1):
                            processed_pairs.add(pair_key)
                            edge_records = self._collect_edge_records(node2, node1)
                            for record in edge_records:
                                edges.append({
                                    'from': record['source'],
                                    'to': record['target'],
                                    'label': record.get('relation_type', 'relates_to'),
                                    'description': record.get('description', ''),
                                    'weight': record.get('weight', 1.0)
                                })
        
        return {
            'primary_concept': primary_concept,
            'matched_concepts': matched_concepts,
            'seed_nodes': seed_nodes,
            'related_concepts': related_concepts,
            'node_details': node_details,
            'all_nodes': all_nodes,
            'edges': edges
        }
    
    def build_llm_context(self, subgraph: Dict) -> str:
        context_parts = []

        context_parts.append(f"# Primary Concept: {subgraph['primary_concept']}")
        if subgraph['primary_concept'] in subgraph['node_details']:
            desc = subgraph['node_details'][subgraph['primary_concept']]['description']
            context_parts.append(f"Description: {desc}\n")

        if subgraph.get('seed_nodes'):
            context_parts.append("\n## Additional Seed Concepts:")
            for concept in subgraph['seed_nodes'][1:]:
                if concept in subgraph['node_details']:
                    desc = subgraph['node_details'][concept]['description']
                    context_parts.append(f"- {concept}: {desc}")

        if subgraph['related_concepts']:
            context_parts.append("\n## Related Concepts:")
            for concept in subgraph['related_concepts'][:15]:
                if concept in subgraph['node_details']:
                    desc = subgraph['node_details'][concept]['description']
                    context_parts.append(f"- {concept}: {desc}")

        return "\n".join(context_parts)
    
    def generate_system_prompt(self) -> str:
        return """You are Erica, an AI tutor for an Introduction to AI course. 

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

    Keep explanations concise but thorough. Use technical terminology but explain it clearly. Remember: ONLY use the provided context."""

    def format_citations(self, subgraph: Dict) -> str:
        citations = []
        
        citations.append("\n\n" + "="*80)
        citations.append("KNOWLEDGE GRAPH NODES USED:")
        citations.append("="*80)
        for i, node in enumerate(subgraph['all_nodes'][:15], 1):
            citations.append(f"{i}. {node}")
        
        citations.append("\n" + "="*80)
        citations.append("SOURCE REFERENCES:")
        citations.append("="*80)
        
        # Collect source IDs (chunk IDs)
        source_ids = set()
        for node, details in subgraph['node_details'].items():
            source_id = details.get('source_id', '')
            if source_id:
                source_ids.add(source_id)
        
        # Resolve chunk IDs to human-readable citations
        doc_citations = {}  # Map doc_id to metadata to deduplicate by document
        for chunk_id in source_ids:
            if chunk_id in self.chunk_metadata:
                meta = self.chunk_metadata[chunk_id]
                doc_id = meta.get('full_doc_id', chunk_id)
                # Store the first occurrence of each document
                if doc_id not in doc_citations:
                    doc_citations[doc_id] = meta
        
        # Format and display citations
        if doc_citations:
            for i, (doc_id, meta) in enumerate(sorted(doc_citations.items())[:8], 1):
                title = meta['title']
                url = meta['url']
                if url:
                    citations.append(f"{i}. {title}")
                    citations.append(f"   {url}")
                else:
                    citations.append(f"{i}. {title}")
        else:
            # Fallback to chunk IDs if metadata not available
            for i, source_id in enumerate(sorted(source_ids)[:8], 1):
                citations.append(f"{i}. {source_id}")
        
        return "\n".join(citations)
    
    def save_subgraph_visualization(self, query: str, subgraph: Dict, output_path: str = "public/subgraph_data.json"):
        """
        Convert the subgraph data to the format expected by subgraph.html and save it.
        
        Args:
            query: The user's original query
            subgraph: The subgraph dictionary from get_teaching_subgraph()
            output_path: Path to save the JSON file
        """
        primary_concept = subgraph.get('primary_concept', '')
        
        # Convert nodes to visualization format
        nodes = []
        for node_id in subgraph.get('all_nodes', []):
            if node_id in subgraph.get('node_details', {}):
                details = subgraph['node_details'][node_id]
                nodes.append({
                    'id': node_id,
                    'label': node_id,
                    'type': details.get('entity_type', 'UNKNOWN'),
                    'description': details.get('description', ''),
                    'source_id': details.get('source_id', ''),
                    'is_primary': node_id == primary_concept
                })
        
        # Convert edges to visualization format
        edges = []
        for edge in subgraph.get('edges', []):
            edges.append({
                'from': edge.get('from', ''),
                'to': edge.get('to', ''),
                'label': edge.get('label', 'relates_to'),
                'description': edge.get('description', ''),
                'weight': edge.get('weight', 1.0)
            })
        
        # Create metadata
        metadata = {
            'total_nodes': len(nodes),
            'total_edges': len(edges),
            'matched_concepts': subgraph.get('matched_concepts', [])[:5]  # Top 5 matched concepts
        }
        
        # Assemble final structure
        visualization_data = {
            'query': query,
            'primary_concept': primary_concept,
            'nodes': nodes,
            'edges': edges,
            'metadata': metadata
        }
        
        # Ensure output directory exists
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Save to JSON
        with open(output_file, 'w') as f:
            json.dump(visualization_data, f, indent=2)
        
        print(f"Subgraph visualization data saved to {output_path}")
    
    def query(self, user_question: str, llm) -> Dict:
        print(f"\n{'='*80}")
        print(f"PROCESSING: {user_question}")
        print('='*80)
        
        print("\n[1/5] Extracting relevant subgraph...")
        subgraph = self.get_teaching_subgraph(user_question)
        
        if 'error' in subgraph:
            return subgraph
        
        print(f"Found {len(subgraph['matched_concepts'])} relevant concepts")
        print(f"Primary concept: {subgraph['primary_concept']}")
        
        print("\n[2/5] Building teaching context...")
        context = self.build_llm_context(subgraph)
        print(f"Context includes {len(subgraph['all_nodes'])} knowledge graph nodes")
        
        print("\n[3/5] Generating answer with LLM...")
        system_prompt = self.generate_system_prompt()
        user_prompt = f"""Using the following knowledge graph context, answer this question:

{user_question}

Knowledge Graph Context:
{context}

Provide a clear, pedagogical explanation that builds from prerequisites to the main concept."""
        
        raw_answer = llm.generate(system_prompt, user_prompt)
        
        # Validate and fix LaTeX formatting
        answer = validate_and_fix_latex(raw_answer, verbose=True)
        
        print("\n[4/5] Formatting citations...")
        citations = self.format_citations(subgraph)
        print("Citations formatted")
        
        print("\n[5/5] Saving subgraph visualization...")
        self.save_subgraph_visualization(user_question, subgraph)
        
        return {
            'question': user_question,
            'answer': answer,
            'context': context,
            'citations': citations,
            'subgraph': subgraph,
            'system_prompt': system_prompt
        }
