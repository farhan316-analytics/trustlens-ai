"""Day 3: find the passages that matter for a control, using ChromaDB.

ChromaDB compares vectors (lists of numbers). Here each vector is built from the
words in the text, so it works offline, costs nothing and always gives the same
answer. It matches words and listed synonyms, not deeper meaning.
"""

import hashlib
import math
import re
from collections import Counter
from uuid import uuid4

import chromadb
import numpy as np
from chromadb.config import Settings
from pydantic import BaseModel

DIMENSIONS = 1024
TOP_K = 6

STOPWORDS = set(
    "a an and are as at be been by can do does for from has have if in into is it its may not of "
    "on or our that the their them they this to was we were which who will with you your".split()
)
# Words on one line are treated as the same word.
SYNONYMS = [
    "human person people staff",
    "approve approval authorise authorize signoff",
    "delete erase remove retention retain keep kept store",
    "customer user client consumer",
    "breach incident",
    "notify inform told report disclose reveal",
    "bias fairness discrimination",
    "limit restrict cap",
    "owner own accountable accountability responsible responsibility",
    "test testing audit assess review",
]


class Passage(BaseModel):
    chunk_id: str
    text: str
    source: str
    similarity: float


def stem(word: str) -> str:
    """Cut common endings, so 'refunds' and 'refund' match."""
    for ending in ("ing", "ies", "ed", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[: -len(ending)]
    return word


SAME_WORD = {stem(word): line.split()[0] for line in SYNONYMS for word in line.split()}


def embed(text: str) -> list[float]:
    """Turn text into a vector: each word adds weight to one position."""
    words = [stem(w) for w in re.findall(r"[a-z]{2,}", text.lower()) if w not in STOPWORDS]
    counts = Counter(SAME_WORD.get(word, word) for word in words)
    vector = [0.0] * DIMENSIONS
    for word, count in counts.items():
        position = int(hashlib.md5(word.encode(), usedforsecurity=False).hexdigest(), 16)
        vector[position % DIMENSIONS] += 1 + math.log(count)
    length = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / length for value in vector]


class EvidenceIndex:
    """A temporary ChromaDB collection holding one assessment's passages."""

    def __init__(self, data: dict[str, list]):
        self.client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
        self.name = f"evidence-{uuid4().hex}"
        self.size = len(data["ids"])
        self.collection = self.client.create_collection(self.name, embedding_function=None)
        batch = 1000
        for start in range(0, self.size, batch):
            part = slice(start, start + batch)
            documents = data["documents"][part]
            self.collection.add(
                ids=data["ids"][part],
                documents=documents,
                metadatas=data["metadatas"][part],
                embeddings=[embed(text) for text in documents],
            )
        stored = self.collection.get(include=["documents", "metadatas", "embeddings"])
        self.rows = list(zip(stored["ids"], stored["documents"], stored["metadatas"], strict=True))
        self.vectors = np.asarray(stored["embeddings"])

    def search(self, query: str, limit: int = TOP_K) -> list[Passage]:
        """Return the closest passages, best first. Unrelated ones are dropped.

        Every passage is compared. ChromaDB's own query() takes shortcuts to save time,
        and in testing it missed the right passage in repetitive documents.
        """
        if not self.rows:
            return []
        scores = self.vectors @ np.asarray(embed(query))
        passages = []
        for position in np.argsort(-scores, kind="stable")[:limit]:
            if scores[position] <= 0.01:
                break
            chunk_id, text, details = self.rows[position]
            passages.append(
                Passage(
                    chunk_id=chunk_id,
                    text=text,
                    source=details["source"],
                    similarity=round(float(scores[position]), 3),
                )
            )
        return passages

    def close(self) -> None:
        self.client.delete_collection(self.name)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
