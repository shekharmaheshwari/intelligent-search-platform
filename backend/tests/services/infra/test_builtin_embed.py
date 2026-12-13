"""Built-in (Typesense) embedding: long timeout and small batches.

A 1,000-page sitemap crawl with ts/all-MiniLM-L12-v2 failed with "timed out":
128 long pages per call ran past the shared client's 10 s timeout and aborted
the whole ingest.
"""
from unittest.mock import MagicMock, patch

import pytest

from isp.services.infra import embedding_service, typesense_client


def test_embed_client_has_long_timeout():
    typesense_client._embed_client = None
    with patch.object(typesense_client.typesense, "Client") as Client:
        typesense_client.get_embed_client()
        typesense_client.get_embed_client()
    Client.assert_called_once()
    assert Client.call_args.args[0]["connection_timeout_seconds"] >= 120
    typesense_client._embed_client = None


def test_builtin_embed_imports_through_embed_client_not_shared_client():
    embed_client = MagicMock()
    embed_client.collections.__getitem__.return_value.documents.import_.return_value = [
        {"success": True, "document": {"vec": [3.0, 4.0]}},
    ]
    with patch.object(typesense_client, "ensure_embedder_collection", return_value="emb"), \
         patch.object(typesense_client, "get_embed_client", return_value=embed_client), \
         patch.object(typesense_client, "get_client", side_effect=AssertionError("shared client used")):
        vecs = typesense_client.embed_with_builtin_model("ts/all-MiniLM-L12-v2", ["hello"])
    assert vecs == [[0.6, 0.8]]


@pytest.mark.asyncio
async def test_builtin_provider_embeds_in_small_batches(monkeypatch):
    calls: list[int] = []

    def fake_embed(model, texts):
        calls.append(len(texts))
        return [[1.0] for _ in texts]

    monkeypatch.setattr(embedding_service, "_current_model", "ts/all-MiniLM-L12-v2")
    monkeypatch.setattr(embedding_service, "_redis_client", None)
    embedding_service._lru.clear()
    with patch.object(typesense_client, "embed_with_builtin_model", side_effect=fake_embed):
        vecs = await embedding_service.embed_texts([f"page {i}" for i in range(100)],
                                                   model="ts/all-MiniLM-L12-v2")
    assert len(vecs) == 100
    assert calls and max(calls) <= embedding_service._BUILTIN_EMBED_BATCH
    assert sum(calls) == 100
