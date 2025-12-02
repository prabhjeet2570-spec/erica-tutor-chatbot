# LLM Configuration Guide - Hot-Swappable Setup

## Overview

The AI Course Tutor (Erica) system uses a factory pattern to enable hot-swappable LLM providers. You can switch between local (Ollama) and remote (OpenRouter) providers by simply changing a configuration file - no code changes required.

---

## 1. Configuration File Structure

### config.yaml

```yaml
# LLM Configuration
llm:
  provider: "ollama"  # Options: ollama, openrouter
  
  # Ollama Configuration (Local)
  ollama:
    base_url: "http://localhost:11434"
    model: "qwen2.5:7b"
    timeout: 60
    
  # OpenRouter Configuration (Remote)
  openrouter:
    api_key: "${OPENROUTER_API_KEY}"  # Read from environment variable
    base_url: "https://openrouter.ai/api/v1"
    model: "qwen/qwen-2.5-7b-instruct"
    timeout: 60
    max_retries: 3

# LLM Parameters
llm_params:
  temperature: 0.7
  max_tokens: 4096
  top_p: 0.9
  frequency_penalty: 0.0
  presence_penalty: 0.0

# GraphRAG Configuration
graphrag:
  best_model_max_async: 4
  cheap_model_max_async: 4
  best_model_max_token_size: 8192
  cheap_model_max_token_size: 4096

# Embedding Configuration
embedding:
  provider: "local"  # Local embeddings only
  
  local:
    model: "sentence-transformers/all-MiniLM-L6-v2"
    device: "cpu"  # or "cuda" if GPU available
    batch_size: 32
```

---

## 2. Factory Pattern Implementation

### src/llm/llm_factory.py

```python
"""LLM Factory for hot-swappable LLM providers"""

import os
import yaml
from typing import Callable, Optional, Dict, Any, List
from openai import AsyncOpenAI
import asyncio

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False


class LLMFactory:
    """Factory for creating LLM completion functions"""
    
    @staticmethod
    def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
        """Load configuration from YAML file with environment variable substitution"""
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        # Replace environment variables (${VAR_NAME})
        return LLMFactory._substitute_env_vars(config)
    
    @staticmethod
    def _substitute_env_vars(config: Any) -> Any:
        """Recursively substitute environment variables in config"""
        if isinstance(config, dict):
            return {k: LLMFactory._substitute_env_vars(v) for k, v in config.items()}
        elif isinstance(config, list):
            return [LLMFactory._substitute_env_vars(item) for item in config]
        elif isinstance(config, str) and config.startswith("${") and config.endswith("}"):
            var_name = config[2:-1]
            return os.getenv(var_name, "")
        return config
    
    @staticmethod
    def create_llm_func(config: Dict[str, Any]) -> Callable:
        """Create LLM completion function based on configuration"""
        provider = config['llm']['provider']
        llm_params = config.get('llm_params', {})
        
        if provider == "ollama":
            if not OLLAMA_AVAILABLE:
                raise ImportError("Ollama is not installed. Run: pip install ollama")
            return LLMFactory._create_ollama_func(config['llm']['ollama'], llm_params)
        elif provider == "openrouter":
            return LLMFactory._create_openrouter_func(config['llm']['openrouter'], llm_params)
        else:
            raise ValueError(f"Unknown LLM provider: {provider}. Supported: ollama, openrouter")
    
    @staticmethod
    def _create_ollama_func(ollama_config: Dict, llm_params: Dict) -> Callable:
        """Create Ollama completion function"""
        base_url = ollama_config['base_url']
        model = ollama_config['model']
        timeout = ollama_config.get('timeout', 60)
        
        async def ollama_complete(
            prompt: str,
            system_prompt: Optional[str] = None,
            history_messages: List[Dict[str, str]] = [],
            **kwargs
        ) -> str:
            """Ollama completion function"""
            # Pop nano-graphrag specific kwargs
            hashing_kv = kwargs.pop("hashing_kv", None)
            
            # Build messages
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            
            messages.extend(history_messages)
            messages.append({"role": "user", "content": prompt})
            
            # Merge params
            params = {**llm_params, **kwargs}
            
            try:
                response = ollama.chat(
                    model=model,
                    messages=messages,
                    options={
                        "temperature": params.get("temperature", 0.7),
                        "num_ctx": params.get("max_tokens", 4096),
                    }
                )
                return response['message']['content']
            except Exception as e:
                print(f"Ollama error: {e}")
                raise
        
        return ollama_complete
    
    @staticmethod
    def _create_openrouter_func(openrouter_config: Dict, llm_params: Dict) -> Callable:
        """Create OpenRouter completion function"""
        api_key = openrouter_config.get('api_key', '')
        if not api_key:
            raise ValueError("OpenRouter API key not provided")
        
        client = AsyncOpenAI(
            base_url=openrouter_config['base_url'],
            api_key=api_key
        )
        model = openrouter_config['model']
        timeout = openrouter_config.get('timeout', 60)
        max_retries = openrouter_config.get('max_retries', 3)
        
        async def openrouter_complete(
            prompt: str,
            system_prompt: Optional[str] = None,
            history_messages: List[Dict[str, str]] = [],
            **kwargs
        ) -> str:
            """OpenRouter completion function"""
            hashing_kv = kwargs.pop("hashing_kv", None)
            
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            
            messages.extend(history_messages)
            messages.append({"role": "user", "content": prompt})
            
            params = {**llm_params, **kwargs}
            
            for attempt in range(max_retries):
                try:
                    response = await asyncio.wait_for(
                        client.chat.completions.create(
                            model=model,
                            messages=messages,
                            temperature=params.get("temperature", 0.7),
                            max_tokens=params.get("max_tokens", 4096),
                            top_p=params.get("top_p", 0.9),
                        ),
                        timeout=timeout
                    )
                    return response.choices[0].message.content
                except asyncio.TimeoutError:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    raise
                except Exception as e:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)
                        continue
                    raise
        
        return openrouter_complete
```

---

## 3. Usage Example

### main.py

```python
from nano_graphrag import GraphRAG
from src.llm.llm_factory import LLMFactory

# Load configuration
config = LLMFactory.load_config("config.yaml")

# Create LLM function (automatically selects provider from config)
llm_func = LLMFactory.create_llm_func(config)

# Initialize GraphRAG with hot-swappable LLM
graph_rag = GraphRAG(
    working_dir="./erica_graph",
    best_model_func=llm_func,
    cheap_model_func=llm_func,  # Can use different model for cheap operations
    best_model_max_token_size=config['graphrag']['best_model_max_token_size'],
    cheap_model_max_token_size=config['graphrag']['cheap_model_max_token_size'],
    best_model_max_async=config['graphrag']['best_model_max_async'],
    cheap_model_max_async=config['graphrag']['cheap_model_max_async'],
)

# Use GraphRAG
content = "Your course content here..."
await graph_rag.ainsert(content)

query = "What is reinforcement learning?"
result = await graph_rag.aquery(query)
print(result)
```

---

## 4. Switching Between Providers

### Method 1: Edit config.yaml (Recommended)

Simply change the `provider` field in `config.yaml`:

```yaml
llm:
  provider: "openrouter"  # Changed from "ollama"
```

Then restart your application. No code changes needed!

### Method 2: Environment Variable

Set provider via environment variable:

```bash
export LLM_PROVIDER=openrouter
python main.py
```

Update code to read from environment:

```python
provider = os.getenv("LLM_PROVIDER", "ollama")
config['llm']['provider'] = provider
```

### Method 3: Multiple Config Files

Create separate config files:

```bash
config.dev.yaml    # Uses Ollama (local)
config.prod.yaml   # Uses OpenRouter (remote)
```

Load based on environment:

```python
env = os.getenv("ENV", "dev")
config = LLMFactory.load_config(f"config.{env}.yaml")
```

---

## 5. Performance Comparison

### Ollama (Local)

**Pros:**
- ✅ No API costs
- ✅ No rate limits
- ✅ Complete privacy (data stays local)
- ✅ No internet dependency

**Cons:**
- ❌ Requires powerful GPU (8GB+ VRAM for 7B model)
- ❌ Slower processing (~2-5 sec/chunk on decent GPU)
- ❌ Limited to local hardware capacity

**Best For:**
- Development and testing
- Query processing (after graph is built)
- Privacy-sensitive deployments

### OpenRouter (Remote)

**Pros:**
- ✅ Fast processing (~0.5-1 sec/chunk)
- ✅ No local hardware requirements
- ✅ Access to multiple models
- ✅ Affordable pricing (~$0.50-2 per 1M tokens for Qwen)

**Cons:**
- ❌ API costs (though reasonable)
- ❌ Rate limits (typically generous)
- ❌ Requires internet connection
- ❌ Data sent to external service

**Best For:**
- Production ingestion (bulk processing)
- Users without powerful GPUs
- Quick prototyping

---

## 6. Cost Estimation

### For Full Course Ingestion

Estimated content:
- 50-100 web pages
- 10-20 video transcripts
- 500-1000 PDF pages
- **Total: ~500K-1M tokens**

#### Ollama (Local)
- **Cost**: $0 (free)
- **Time**: 2-4 hours (on decent GPU)

#### OpenRouter (Qwen2.5-7B)
- **Cost**: $0.50-2.00
- **Time**: 15-30 minutes

---

## 7. Hybrid Strategy (Recommended)

Use different providers for different tasks:

```yaml
# Development: Use Ollama
ENV=development python main.py

# Bulk Ingestion: Switch to OpenRouter
ENV=production python ingest.py

# User Queries: Back to Ollama (or stay with OpenRouter)
ENV=development python serve.py
```

Or implement adaptive switching:

```python
class AdaptiveLLM:
    """Automatically switch based on workload"""
    
    def __init__(self, local_func, remote_func, local_timeout=10):
        self.local_func = local_func
        self.remote_func = remote_func
        self.local_timeout = local_timeout
    
    async def complete(self, *args, **kwargs):
        try:
            # Try local first with timeout
            return await asyncio.wait_for(
                self.local_func(*args, **kwargs),
                timeout=self.local_timeout
            )
        except asyncio.TimeoutError:
            # Fall back to remote
            print("Local LLM timeout, using remote...")
            return await self.remote_func(*args, **kwargs)
```

---

## 8. Setting Up Each Provider

### Ollama Setup

1. Install Ollama:
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

2. Pull Qwen model:
```bash
ollama pull qwen2.5:7b
```

3. Verify:
```bash
ollama list
```

### OpenRouter Setup

1. Sign up at https://openrouter.ai
2. Get API key from dashboard
3. Set environment variable:
```bash
export OPENROUTER_API_KEY=your_key_here
```

4. Set spending limits (recommended):
   - Go to Settings → Limits
   - Set monthly limit (e.g., $10)

---

## 9. Troubleshooting

### Ollama Issues

**Problem**: Model not found
```bash
ollama pull qwen2.5:7b
```

**Problem**: Slow inference
- Check GPU is being used: `nvidia-smi`
- Reduce model size: `ollama pull qwen2.5:3b`

**Problem**: Out of memory
- Use smaller model or reduce context window

### OpenRouter Issues

**Problem**: Rate limit exceeded
- Add retry logic with exponential backoff (already in factory)
- Reduce concurrent requests

**Problem**: Invalid API key
- Check environment variable: `echo $OPENROUTER_API_KEY`
- Verify key in OpenRouter dashboard

---

## 10. Best Practices

1. **Start Local**: Use Ollama for initial development and testing
2. **Monitor Costs**: Set spending limits on all API providers
3. **Cache Results**: Cache LLM responses to avoid duplicate API calls
4. **Rate Limiting**: Implement rate limiting for API calls
5. **Error Handling**: Always implement retry logic with exponential backoff
6. **Environment Variables**: Never commit API keys to version control
7. **Fallback Strategy**: Have backup provider in case primary fails
8. **Cost Tracking**: Log all API calls for cost monitoring

---

## Document Version
- **Version**: 1.0
- **Date**: December 1, 2025
- **Status**: Initial Release
