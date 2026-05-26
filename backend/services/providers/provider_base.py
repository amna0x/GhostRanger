from abc import ABC, abstractmethod
from typing import Any, Iterable

class ProviderBase(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        pass

    @abstractmethod
    def is_configured(self) -> bool:
        """Returns True if the provider has the necessary API keys/config to operate."""
        pass

    @abstractmethod
    def probe(self) -> dict[str, Any]:
        """Send a lightweight ping to verify connectivity. Returns dict with 'ok', 'sample' or 'error'."""
        pass

    @abstractmethod
    def generate(self, system_prompt: str, context_prompt: str, history: list[dict[str, str]], message: str, retries: int = 1) -> str:
        """Generate a complete response."""
        pass

    def stream(self, system_prompt: str, context_prompt: str, history: list[dict[str, str]], message: str, retries: int = 1) -> Iterable[str]:
        """Generate a streamed response. Yields string chunks. Subclasses can override if they support true streaming."""
        # Default fallback to pseudo-streaming
        import time
        full_response = self.generate(system_prompt, context_prompt, history, message, retries)
        for token in full_response.split(" "):
            yield token + " "
            time.sleep(0.015)
