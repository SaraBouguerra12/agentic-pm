import math
import re
import zlib

from langchain_core.embeddings import Embeddings


class HashEmbeddings(Embeddings):
    """Deterministic bag-of-words embeddings: similar wording gives similar vectors."""

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if len(word) > 3 and word.endswith("s"):
                word = word[:-1]  # crude plural stripping
            vector[zlib.crc32(word.encode()) % self.dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class ScriptedLLM:
    """Stand-in chat model: streams a fixed answer word by word and records its prompts."""

    def __init__(self, answer: str = "The limit is five books (section 2.2).") -> None:
        self.answer = answer
        self.fail = False
        self.calls: list[list] = []

    def stream(self, messages, config=None):
        from langchain_core.messages import AIMessageChunk

        self.calls.append(messages)
        if self.fail:
            raise RuntimeError("model unavailable")
        for word in self.answer.split(" "):
            yield AIMessageChunk(content=word + " ")
