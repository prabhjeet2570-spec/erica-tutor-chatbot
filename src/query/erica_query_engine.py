import networkx as nx
from typing import List, Dict, Tuple
import re

class EricaQueryEngine:
    
    def __init__(self, graphml_path: str):
        self.G = nx.read_graphml(graphml_path)
        print(f"Loaded graph: {self.G.number_of_nodes()} nodes, {self.G.number_of_edges()} edges")
        
    def find_relevant_concepts(self, query: str, top_k: int = 5) -> List[Tuple[str, float]]:
        query_lower = query.lower()
        query_tokens = set(re.findall(r'\w+', query_lower))

        # Filter out common stop words
        stop_words = {
            'what', 'is', 'are', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at',
            'to', 'for', 'of', 'with', 'from', 'by', 'about', 'as', 'into', 'through',
            'can', 'you', 'how', 'why', 'when', 'where', 'which', 'who', 'it', 'this',
            'that', 'these', 'those', 'i', 'me', 'my', 'we', 'us', 'our', 'they', 'them',
            'their', 'he', 'she', 'him', 'her', 'his', 'your', 'please', 'provide', 'give',
            'show', 'tell', 'explain', 'describe', 'do', 'does', 'did', 'be', 'been', 'being',
            'have', 'has', 'had', 'having', 'used', 'using', 'use', 'example', 'examples'
        }

        important_tokens = query_tokens - stop_words

        concept_scores = []

        for node_id, data in self.G.nodes(data=True):
            node_text = (node_id + " " + data.get('description', '')).lower()
            node_tokens = set(re.findall(r'\w+', node_text))

            # Score based on important tokens only
            important_overlap = len(important_tokens & node_tokens)

            # Big bonus for exact match in node_id (concept name)
            node_id_lower = node_id.lower()
            node_id_bonus = 0
            for token in important_tokens:
                if len(token) > 2 and token in node_id_lower:
                    node_id_bonus += 10  # Heavy weight for matches in concept name

            # Moderate bonus for important tokens in description
            desc_bonus = 0
            for token in important_tokens:
                if len(token) > 2 and token in data.get('description', '').lower():
                    desc_bonus += 2

            score = important_overlap + node_id_bonus + desc_bonus

            if score > 0:
                concept_scores.append((node_id, score, data.get('description', '')))

        concept_scores.sort(key=lambda x: x[1], reverse=True)
        return [(node, score) for node, score, _ in concept_scores[:top_k]]
    
    def get_related_concepts(self, concept_node: str, max_neighbors: int = 15) -> List[str]:
        if concept_node not in self.G:
            return []
        
        neighbors = list(self.G.neighbors(concept_node))
        
        return neighbors[:max_neighbors]
    
    def get_teaching_subgraph(self, query: str) -> Dict:
        matched_concepts = self.find_relevant_concepts(query, top_k=5)
        
        if not matched_concepts:
            return {'error': 'No matching concepts found'}
        
        primary_concept = matched_concepts[0][0]
        
        related_concepts = self.get_related_concepts(primary_concept, max_neighbors=15)
        
        all_nodes = [primary_concept] + related_concepts
        all_nodes = [primary_concept] + related_concepts
        all_nodes = list(dict.fromkeys(all_nodes))
        
        node_details = {}
        for node in all_nodes:
            if node in self.G.nodes:
                data = self.G.nodes[node]
                node_details[node] = {
                    'description': data.get('description', ''),
                    'source_id': data.get('source_id', ''),
                    'entity_type': data.get('entity_type', '')
                }

        # Extract edges between the nodes in the subgraph
        edges = []
        for i, node1 in enumerate(all_nodes):
            for node2 in all_nodes[i+1:]:
                if self.G.has_edge(node1, node2):
                    edge_data = self.G.get_edge_data(node1, node2)
                    edges.append({
                        'source': node1,
                        'target': node2,
                        'description': edge_data.get('description', ''),
                        'weight': edge_data.get('weight', 1.0)
                    })
                elif self.G.has_edge(node2, node1):
                    edge_data = self.G.get_edge_data(node2, node1)
                    edges.append({
                        'source': node2,
                        'target': node1,
                        'description': edge_data.get('description', ''),
                        'weight': edge_data.get('weight', 1.0)
                    })

        return {
            'primary_concept': primary_concept,
            'matched_concepts': matched_concepts,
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
        
        if subgraph['related_concepts']:
            context_parts.append("\n## Related Concepts:")
            for concept in subgraph['related_concepts'][:10]:  # Limit to 10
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