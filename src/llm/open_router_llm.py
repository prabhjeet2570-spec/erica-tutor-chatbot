import requests
import os

class OpenRouterLLM:    
    def __init__(self, config: dict, config_key: str = 'llm'):
        """
        Initialize OpenRouter LLM.
        
        Args:
            config: Full configuration dictionary
            config_key: Which LLM config to use ('llm' or 'llm-erica'). Defaults to 'llm'.
        """
        llm_config = config[config_key]['openrouter']
        
        api_key = llm_config['api_key']
        if api_key.startswith('${') and api_key.endswith('}'):
            env_var = api_key[2:-1]
            self.api_key = os.environ.get(env_var)
        else:
            self.api_key = api_key
            
        self.model = llm_config['model']
        self.base_url = llm_config['base_url']
        self.timeout = llm_config.get('timeout', 120)
        
        self.params = config.get('llm_params', {})
        
        print(f"Using OpenRouter with model: {self.model}")
    
    def generate(self, system_prompt: str, user_prompt: str) -> str:        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": self.params.get('max_tokens', 4096),
            "temperature": self.params.get('temperature', 0.7),
            "top_p": self.params.get('top_p', 0.9)
        }
        
        api_endpoint = f"{self.base_url}/chat/completions"
        
        try:
            response = requests.post(api_endpoint, headers=headers, 
                                    json=payload, timeout=self.timeout)
            response.raise_for_status()
            result = response.json()
            
            if 'error' in result:
                return f"[ERROR: {result['error']}]"
            
            return result['choices'][0]['message']['content'].strip()
        
        except Exception as e:
            return f"[ERROR: {str(e)}]"
