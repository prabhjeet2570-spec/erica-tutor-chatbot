import networkx as nx
from typing import List, Dict, Tuple, Iterable, Any
import re
from collections import Counter, deque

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

        seed_nodes = [node for node, _ in matched_concepts[:max_seed_nodes]]
        primary_concept = seed_nodes[0]

        collected_nodes: List[str] = []
        seen_nodes = set()

        def register(node_id: str) -> bool:
            if node_id not in seen_nodes and len(collected_nodes) < max_nodes:
                seen_nodes.add(node_id)
                collected_nodes.append(node_id)
                return True
            return False

        for seed in seed_nodes:
            register(seed)

        traversal_queue = deque(seed_nodes)
        related_map: Dict[str, List[str]] = {}

        while traversal_queue and len(collected_nodes) < max_nodes:
            current = traversal_queue.popleft()
            neighbors = self.get_related_concepts(current, max_neighbors=neighbors_per_seed)
            related_map[current] = neighbors

            for neighbor in neighbors:
                if register(neighbor):
                    traversal_queue.append(neighbor)

        node_details = {}
        for node in collected_nodes:
            if node in self.G.nodes:
                data = self.G.nodes[node]
                node_details[node] = {
                    'description': data.get('description', ''),
                    'source_id': data.get('source_id', ''),
                    'entity_type': data.get('entity_type', '')
                }

        edges = []
        edge_keys = set()
        for source in collected_nodes:
            neighbors = self._get_neighbors(source)
            for target in neighbors:
                if target not in seen_nodes:
                    continue

                records = self._collect_edge_records(source, target)
                if not records:
                    reverse_records = self._collect_edge_records(target, source)
                    adjusted_records = [
                        {'source': source, 'target': target, 'description': rec.get('description', ''),
                         'relation_type': rec.get('relation_type', ''), 'weight': rec.get('weight', 1.0)}
                        for rec in reverse_records
                    ]
                    records = adjusted_records

                for record in records:
                    key = (record['source'], record['target'], record['description'])
                    if key in edge_keys:
                        continue
                    edge_keys.add(key)
                    edges.append(record)

        seen_related = set()
        related_concepts = []
        for neighbors in related_map.values():
            for node in neighbors:
                if node not in seen_related:
                    seen_related.add(node)
                    related_concepts.append(node)

        return {
            'primary_concept': primary_concept,
            'matched_concepts': matched_concepts,
            'seed_nodes': seed_nodes,
            'related_concepts': related_concepts,
            'node_details': node_details,
            'all_nodes': collected_nodes,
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
        return """You are Erica, an AI tutor for an Introduction to AI course. Your role is to:

    1. Explain concepts clearly, building from fundamentals to complex ideas
    2. Provide concrete examples and Python code when relevant
    3. Use the knowledge graph context provided to structure your explanation
    4. Be pedagogically sound - explain WHY concepts work, not just WHAT they are
    5. Structure explanations as:
    - Start with foundational concepts
    - Explain the main concept with clear definitions
    - Provide practical examples or code demonstrations
    - Connect to related concepts

    **IMPORTANT FORMATTING RULES:**
    - For inline math, use: $equation$
    - For block math equations, use: $$equation$$
    - DO NOT use \\[ \\] or \\( \\) for LaTeX
    - Use proper markdown for code blocks with ```python

    Keep explanations concise but thorough. Use technical terminology but explain it clearly."""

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
        source_ids = set()
        for node, details in subgraph['node_details'].items():
            source_id = details.get('source_id', '')
            if source_id:
                source_ids.add(source_id)
        
        for i, source_id in enumerate(sorted(source_ids)[:8], 1): 
            citations.append(f"{i}. {source_id}")
        
        return "\n".join(citations)
    
    def query(self, user_question: str, llm) -> Dict:
        print(f"\n{'='*80}")
        print(f"PROCESSING: {user_question}")
        print('='*80)
        
        print("\n[1/4] Extracting relevant subgraph...")
        subgraph = self.get_teaching_subgraph(user_question)
        
        if 'error' in subgraph:
            return subgraph
        
        print(f"Found {len(subgraph['matched_concepts'])} relevant concepts")
        print(f"Primary concept: {subgraph['primary_concept']}")
        
        print("\n[2/4] Building teaching context...")
        context = self.build_llm_context(subgraph)
        print(f"Context includes {len(subgraph['all_nodes'])} knowledge graph nodes")
        
        print("\n[3/4] Generating answer with LLM...")
        system_prompt = self.generate_system_prompt()
        user_prompt = f"""Using the following knowledge graph context, answer this question:

{user_question}

Knowledge Graph Context:
{context}

Provide a clear, pedagogical explanation that builds from prerequisites to the main concept."""
        
        answer = llm.generate(system_prompt, user_prompt)
        print("Answer generated")
        
        print("\n[4/4] Formatting citations...")
        citations = self.format_citations(subgraph)
        print("Citations formatted")
        
        return {
            'question': user_question,
            'answer': answer,
            'context': context,
            'citations': citations,
            'subgraph': subgraph,
            'system_prompt': system_prompt
        }
