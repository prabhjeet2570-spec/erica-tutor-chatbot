"""
Chainlit UI for Erica AI Tutor
Integrates M4 Query Engine with GraphRAG
"""

import chainlit as cl
from dotenv import load_dotenv
import yaml
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from query.erica_query_engine import EricaQueryEngine
from llm.open_router_llm import OpenRouterLLM

# Load environment variables
load_dotenv()

# Global variables for engine and LLM
engine = None
llm = None

def load_config(config_path: str = './config.yaml') -> dict:
    """Load configuration from YAML file"""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

@cl.on_chat_start
async def start():
    """Initialize the chatbot when a session starts"""
    global engine, llm
    
    # Send welcome message
    await cl.Message(
        content="👋 Hello! I'm Erica, your AI tutor for Introduction to AI.\n\n"
                "I can help explain concepts like:\n"
                "- Attention mechanisms in transformers\n"
                "- CLIP and contrastive learning\n"
                "- Variational autoencoders and ELBO\n"
                "- And many other AI/ML topics!\n\n"
                "Ask me anything! 🚀"
    ).send()
    
    # Initialize engine and LLM if not already done
    if engine is None or llm is None:
        try:
            config = load_config('./config.yaml')
            
            # Show loading message
            loading_msg = cl.Message(content="🔄 Loading knowledge graph...")
            await loading_msg.send()
            
            # Initialize LLM
            llm = OpenRouterLLM(config)
            
            # Initialize query engine
            graphml_path = Path(config['graphrag']['working_dir']) / 'graph_chunk_entity_relation.graphml'
            engine = EricaQueryEngine(str(graphml_path))
            
            # Update loading message
            loading_msg.content = "✅ Ready! Ask me anything about AI concepts."
            await loading_msg.update()
            
        except Exception as e:
            await cl.Message(
                content=f"❌ Error initializing: {str(e)}\n\n"
                        "Please check your configuration and try again."
            ).send()

@cl.on_message
async def main(message: cl.Message):
    """Handle incoming messages"""
    global engine, llm
    
    if engine is None or llm is None:
        await cl.Message(
            content="⚠️ System not initialized. Please refresh the page."
        ).send()
        return
    
    user_question = message.content
    
    # Show thinking message
    thinking_msg = cl.Message(content="🤔 Searching knowledge graph and generating answer...")
    await thinking_msg.send()
    
    try:
        # Query the engine (M4 pipeline)
        result = engine.query(user_question, llm)
        
        if 'error' in result:
            await cl.Message(
                content=f"❌ Error: {result['error']}\n\n"
                        "Try rephrasing your question or ask about a different AI concept."
            ).send()
            return
        
        # Remove thinking message
        await thinking_msg.remove()
        
        # Send the answer
        await cl.Message(content=result['answer']).send()

        # Create subgraph visualization link
        import json
        import urllib.parse

        subgraph_data = {
            'question': user_question,
            'primary_concept': result['subgraph']['primary_concept'],
            'all_nodes': result['subgraph']['all_nodes'],
            'edges': result['subgraph'].get('edges', []),
            'node_details': result['subgraph']['node_details']
        }

        encoded_data = urllib.parse.quote(json.dumps(subgraph_data))
        subgraph_url = f"http://localhost:8000/public/subgraph_viewer.html?data={encoded_data}"
        full_graph_url = "http://localhost:8000/public/visualize.html"

        # Send visualization links
        await cl.Message(
            content=f"""### 📊 Knowledge Graph Visualizations

**🎯 Subgraph (Nodes used for this answer):**
🔍 **[View Subgraph →]({subgraph_url})**

Shows the {len(result['subgraph']['all_nodes'])} nodes and their connections used to answer your question.

---

**🌐 Complete Knowledge Graph:**
🗺️ **[View Full Graph →]({full_graph_url})**

Explore all {3058} nodes in the complete knowledge graph.
"""
        ).send()

        # Format citations properly
        kg_nodes = result['subgraph']['all_nodes'][:10]
        source_ids = sorted(set(
            details.get('source_id', '') 
            for details in result['subgraph']['node_details'].values() 
            if details.get('source_id')
        ))[:5]
        
        citations_text = f"""---
**📚 Knowledge Graph Nodes Used:** {len(result['subgraph']['all_nodes'])} nodes

{chr(10).join(f"• {node}" for node in kg_nodes)}

---
**📄 Source References:**

{chr(10).join(f"• {src}" for src in source_ids)}
"""
        
        await cl.Message(content=citations_text).send()
        
    except Exception as e:
        await cl.Message(
            content=f"❌ Error processing your question: {str(e)}\n\n"
                    "Please try again or ask a different question."
        ).send()

@cl.on_chat_end
async def end():
    """Handle chat session end"""
    await cl.Message(
        content="👋 Thanks for learning with Erica! Come back anytime."
    ).send()