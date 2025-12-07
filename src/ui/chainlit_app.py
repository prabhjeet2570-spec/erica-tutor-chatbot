import chainlit as cl
from dotenv import load_dotenv
import yaml
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from query.erica_query_engine import EricaQueryEngine
from llm.open_router_llm import OpenRouterLLM

load_dotenv()

engine = None
llm = None

def load_config(config_path: str = './config.yaml') -> dict:
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

@cl.on_chat_start
async def start():
    global engine, llm
    
    await cl.Message(
        content="👋 Hello! I'm Erica, your AI tutor for Introduction to AI.\n\n"
                "I can help explain concepts like:\n"
                "- Attention mechanisms in transformers\n"
                "- CLIP and contrastive learning\n"
                "- Variational autoencoders and ELBO\n"
                "- And many other AI/ML topics!\n"
                "Ask me anything! \n\n"
                "[**View Knowledge Graph**](http://localhost:8000/public/visualize.html)"
    ).send()
    
    if engine is None or llm is None:
        try:
            config = load_config('./config.yaml')
            
            loading_msg = cl.Message(content="🔄 Loading knowledge graph...")
            await loading_msg.send()
            
            # Use llm-erica config (smaller model that only uses provided context)
            llm = OpenRouterLLM(config, config_key='llm-erica')
            
            graphml_path = Path(config['graphrag']['working_dir']) / 'graph_chunk_entity_relation.graphml'
            engine = EricaQueryEngine(str(graphml_path))
            
            loading_msg.content = "✅ Ready! Ask me anything about AI concepts."
            await loading_msg.update()
            
        except Exception as e:
            await cl.Message(
                content=f"Error initializing: {str(e)}\n\n"
                        "Please check your configuration and try again."
            ).send()

@cl.on_message
async def main(message: cl.Message):
    global engine, llm
    
    if engine is None or llm is None:
        await cl.Message(
            content="System not initialized. Please refresh the page."
        ).send()
        return
    
    user_question = message.content
    
    thinking_msg = cl.Message(content="Searching knowledge graph and generating answer...")
    await thinking_msg.send()
    
    try:
        # Query engine handles subgraph generation automatically
        result = engine.query(user_question, llm)
        
        if 'error' in result:
            await cl.Message(
                content=f"Error: {result['error']}\n\n"
                        "Try rephrasing your question or ask about a different AI concept."
            ).send()
            return
        
        await thinking_msg.remove()
        
        # Send the answer
        await cl.Message(content=result['answer']).send()

        # Visualization links
        subgraph_url = "http://localhost:8000/public/subgraph.html"
        full_graph_url = "http://localhost:8000/public/visualize.html"

        await cl.Message(
            content=f"""### Knowledge Graph Visualizations

**📊 Subgraph (Nodes used for this answer):**
**[View Subgraph →]({subgraph_url})**

Shows the {len(result['subgraph']['all_nodes'])} nodes and their connections used to answer your question.

---

**🌐 Complete Knowledge Graph:**
**[View Full Graph →]({full_graph_url})**

Explore all nodes in the complete knowledge graph.
"""
        ).send()

        # Citations - get readable source references
        kg_nodes = result['subgraph']['all_nodes']
        
        # Collect chunk IDs from node details
        chunk_ids = set(
            details.get('source_id', '') 
            for details in result['subgraph']['node_details'].values() 
            if details.get('source_id')
        )
        
        # Resolve chunk IDs to human-readable citations
        doc_citations = {}
        for chunk_id in chunk_ids:
            if chunk_id in engine.chunk_metadata:
                meta = engine.chunk_metadata[chunk_id]
                doc_id = meta.get('full_doc_id', chunk_id)
                if doc_id not in doc_citations:
                    doc_citations[doc_id] = meta
        
        # Format source references
        if doc_citations:
            source_refs = []
            for doc_id, meta in sorted(doc_citations.items())[:5]:
                title = meta['title']
                url = meta['url']
                if url:
                    source_refs.append(f"• [{title}]({url})")
                else:
                    source_refs.append(f"• {title}")
            source_refs_text = chr(10).join(source_refs)
        else:
            # Fallback to chunk IDs
            source_refs_text = chr(10).join(f"• {src}" for src in sorted(chunk_ids)[:5])
        
        citations_text = f"""---
**Knowledge Graph Nodes Used:** {len(result['subgraph']['all_nodes'])} nodes

{chr(10).join(f"• {node}" for node in kg_nodes[:10])}

---
**Source References:**

{source_refs_text}

[**View Subgraph**](http://localhost:8000/public/subgraph.html)
"""
        
        await cl.Message(content=citations_text).send()
        
    except Exception as e:
        await cl.Message(
            content=f"Error processing your question: {str(e)}\n\n"
                    "Please try again or ask a different question."
        ).send()

@cl.on_chat_end
async def end():
    await cl.Message(
        content="👋 Thanks for learning with Erica! Come back anytime."
    ).send()
