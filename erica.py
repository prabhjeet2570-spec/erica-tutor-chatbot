import yaml
from pathlib import Path
from src.query.erica_query_engine import EricaQueryEngine
from src.llm.open_router_llm import OpenRouterLLM

def load_config(config_path: str = './config.yaml') -> dict:
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

def main():
    print("="*80)
    print("ERICA AI TUTOR - M4 MILESTONE")
    print("="*80)
    
    config = load_config('./config.yaml')
    
    llm = OpenRouterLLM(config)
    
    graphml_path = Path(config['graphrag']['working_dir']) / './graph_chunk_entity_relation.graphml'
    engine = EricaQueryEngine(str(graphml_path))
    
    test_questions = [
        "What is attention in transformers and can you provide a python example of how it is used?",
        "What is CLIP and how it is used in computer vision applications?",
        "Can you explain the variational lower bound and how it relates to Jensen's inequality?"
    ]
    
    results = []
    for i, question in enumerate(test_questions, 1):
        print(f"\n\n{'#'*80}")
        print(f"# QUESTION {i} of 3")
        print(f"{'#'*80}")
        
        result = engine.query(question, llm)
        results.append(result)
        
        print("\n" + "="*80)
        print("ANSWER:")
        print("="*80)
        print(result['answer'])
        print(result['citations'])
        
        if i < len(test_questions):
            input("\n\nPress Enter for next question...")
    
    print("\n\n" + "="*80)
    print("SYSTEM PROMPT USED:")
    print("="*80)
    print(results[0]['system_prompt'])
    
    print("\n✓ M4 COMPLETE!")

if __name__ == "__main__":
    main()