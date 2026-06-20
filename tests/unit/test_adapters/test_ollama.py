"""OllamaAdapter tests superseded by test_ollama_utils.py and test_llm.py.

The custom httpx adapter (src/adapters/ollama.py) was replaced by ChatOllama
from langchain-ollama. New tests live in:
  - tests/unit/test_llm.py       → LLMFactory / get_llm()
  - tests/unit/test_ollama_utils.py → health_check, list_models
"""
