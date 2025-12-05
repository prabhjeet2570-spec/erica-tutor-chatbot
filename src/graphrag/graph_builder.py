"""
GraphRAG ingestion pipeline for Milestone 3.

This module ties together nano-graphrag, the configured LLM provider,
and our PostgreSQL storage layer so that we can populate the concept
graph tables from previously scraped raw content.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from nano_graphrag import GraphRAG
from nano_graphrag._utils import (
    EmbeddingFunc,
    compute_mdhash_id,
    split_string_by_multi_markers,
)
from nano_graphrag.prompt import GRAPH_FIELD_SEP
from sentence_transformers import SentenceTransformer
import os
import shutil

from src.llm.llm_factory import LLMFactory
from src.storage.database import Database


def _deterministic_uuid(namespace: str, value: str) -> uuid.UUID:
    """Create a deterministic UUID so we can safely upsert rows."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"{namespace}:{value}")


def _json(value: Any) -> str:
    return json.dumps(value or {})


@dataclass(frozen=True)
class DocumentRecord:
    doc_id: str
    raw_id: int
    url: str
    title: str
    content_type: str
    metadata: Dict[str, Any]


class GraphBuilder:
    """High-level orchestrator for turning raw_content into a stored graph."""

    def __init__(self, config: Dict[str, Any], batch_size: Optional[int] = None):
        self.config = config
        self.graph_config = config.get("graphrag", {})
        self.batch_size = batch_size or self.graph_config.get("ingest_batch_size", 8)
        self.db = Database(config["database"])

    async def build(self) -> None:
        """Entry point used by scripts/build_graph.py."""
        await self.db.connect()
        try:
            raw_rows = await self.db.fetch(
                """
                SELECT id, url, content_type, title, raw_content, metadata
                FROM raw_content
                ORDER BY id
                """
            )
            if not raw_rows:
                print("No scraped content found in raw_content – skipping graph build.")
                return

            documents, doc_order = self._prepare_documents(raw_rows)
            if not doc_order:
                print("All raw_content rows are empty – nothing to ingest.")
                return

            self._reset_working_dir_if_needed()

            llm_func = LLMFactory.create_llm_func(self.config)
            graph = self._create_graphrag_instance(llm_func)
            await self._ingest_documents(graph, doc_order)

            writer = GraphDatabaseWriter(
                db=self.db,
                graph=graph,
                documents=documents,
            )
            await writer.persist()
        finally:
            await self.db.disconnect()

    def _prepare_documents(
        self, rows: Sequence[Dict[str, Any]]
    ) -> Tuple[Dict[str, DocumentRecord], List[Tuple[str, str]]]:
        documents: Dict[str, DocumentRecord] = {}
        ordered_payloads: List[Tuple[str, str]] = []

        for row in rows:
            content = (row.get("raw_content") or "").strip()
            if not content:
                continue
            doc_id = compute_mdhash_id(content, prefix="doc-")
            documents[doc_id] = DocumentRecord(
                doc_id=doc_id,
                raw_id=row["id"],
                url=row.get("url", ""),
                title=row.get("title") or row.get("url", "Untitled"),
                content_type=row.get("content_type", "web"),
                metadata=self._normalize_metadata(row.get("metadata")),
            )
            ordered_payloads.append((doc_id, content))

        return documents, ordered_payloads

    async def _ingest_documents(
        self,
        graph: GraphRAG,
        ordered_payloads: List[Tuple[str, str]],
    ) -> None:
        batch: List[str] = []
        for _, content in ordered_payloads:
            batch.append(content)
            if len(batch) >= self.batch_size:
                await graph.ainsert(batch)
                batch.clear()
        if batch:
            await graph.ainsert(batch)

    def _create_graphrag_instance(self, llm_func):
        cfg = self.graph_config
        embedding_func = self._resolve_embedding_func()
        return GraphRAG(
            working_dir=cfg.get("working_dir", "./erica_graph"),
            enable_naive_rag=cfg.get("enable_naive_rag", False),
            chunk_token_size=cfg.get("chunk_size", 1200),
            chunk_overlap_token_size=cfg.get("chunk_overlap", 100),
            entity_extract_max_gleaning=cfg.get("entity_extraction_max_gleaning", 1),
            best_model_func=llm_func,
            cheap_model_func=llm_func,
            best_model_max_async=cfg.get("best_model_max_async", 4),
            cheap_model_max_async=cfg.get("cheap_model_max_async", 4),
            best_model_max_token_size=cfg.get("best_model_max_token_size", 8192),
            cheap_model_max_token_size=cfg.get("cheap_model_max_token_size", 4096),
            embedding_func=embedding_func,
            embedding_batch_num=self.config.get("embedding", {})
            .get("local", {})
            .get("batch_size", 32),
            embedding_func_max_async=self.config.get("embedding", {}).get(
                "embedding_func_max_async", 4
            ),
        )

    def _reset_working_dir_if_needed(self) -> None:
        """Clear cached nano-graphrag artifacts when config changes."""
        work_dir = self.graph_config.get("working_dir", "./erica_graph")
        if not self.graph_config.get("reset_working_dir", True):
            return
        if os.path.exists(work_dir):
            print(f"Removing previous GraphRAG working directory: {work_dir}")
            shutil.rmtree(work_dir)

    def _resolve_embedding_func(self) -> Optional[EmbeddingFunc]:
        embedding_cfg = self.config.get("embedding", {})
        provider = embedding_cfg.get("provider", "local")
        if provider != "local":
            return None
        local_cfg = embedding_cfg.get("local", {})
        model_name = local_cfg.get("model", "sentence-transformers/all-MiniLM-L6-v2")
        device = local_cfg.get("device", "cpu")
        batch_size = local_cfg.get("batch_size", 32)
        model = SentenceTransformer(model_name, device=device)
        embedding_dim = model.get_sentence_embedding_dimension()
        max_token_size = embedding_cfg.get("max_token_size", 2048)

        async def _embed(texts: List[str]):
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(
                None,
                lambda: model.encode(
                    texts,
                    batch_size=batch_size,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                ),
            )

        return EmbeddingFunc(
            embedding_dim=embedding_dim,
            max_token_size=max_token_size,
            func=_embed,
        )


class GraphDatabaseWriter:
    """Persists GraphRAG outputs into PostgreSQL tables."""

    def __init__(
        self,
        db: Database,
        graph: GraphRAG,
        documents: Dict[str, DocumentRecord],
    ):
        self.db = db
        self.graph = graph
        self.documents = documents
        self.resource_ids: Dict[str, uuid.UUID] = {}
        self.concept_ids: Dict[str, uuid.UUID] = {}
        self.chunk_to_doc: Dict[str, str] = {}
        self.chunk_uuid_map: Dict[str, uuid.UUID] = {}

    async def persist(self) -> None:
        await self._persist_resources()
        await self._persist_chunks()
        await self._persist_concepts_and_entities()
        await self._persist_edges()
        await self._persist_communities()
        print("Graph build complete.")

    async def _persist_resources(self) -> None:
        query = """
        INSERT INTO resources (id, type, url, title, span, timecodes, embedding, raw_content_id, metadata)
        VALUES ($1, $2, $3, $4, $5, $6, NULL, $7, $8)
        ON CONFLICT (url) DO UPDATE SET
            title = EXCLUDED.title,
            raw_content_id = EXCLUDED.raw_content_id,
            metadata = EXCLUDED.metadata
        RETURNING id
        """

        for doc_id, record in self.documents.items():
            resource_id = _deterministic_uuid("resource", doc_id)
            metadata = dict(record.metadata or {})
            metadata.update({"doc_id": doc_id})
            await self.db.fetchval(
                query,
                resource_id,
                record.content_type,
                record.url,
                record.title,
                None,
                None,
                record.raw_id,
                _json(metadata),
            )
            self.resource_ids[doc_id] = resource_id

    async def _persist_chunks(self) -> None:
        chunk_keys = await self.graph.text_chunks.all_keys()
        query = """
        INSERT INTO nanographrag_chunks (id, content, chunk_order, source_id, metadata)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (id) DO UPDATE SET
            content = EXCLUDED.content,
            chunk_order = EXCLUDED.chunk_order,
            source_id = EXCLUDED.source_id,
            metadata = EXCLUDED.metadata
        """

        for chunk_key in chunk_keys:
            chunk = await self.graph.text_chunks.get_by_id(chunk_key)
            if not chunk:
                continue
            doc_id = chunk.get("full_doc_id")
            if not doc_id:
                continue
            self.chunk_to_doc[chunk_key] = doc_id
            chunk_uuid = _deterministic_uuid("chunk", chunk_key)
            self.chunk_uuid_map[chunk_key] = chunk_uuid
            record = self.documents.get(doc_id)
            raw_id = record.raw_id if record else None
            await self.db.execute(
                query,
                chunk_uuid,
                chunk.get("content"),
                chunk.get("chunk_order_index", 0),
                raw_id,
                _json({"chunk_key": chunk_key, "tokens": chunk.get("tokens")}),
            )

    async def _persist_concepts_and_entities(self) -> None:
        nx_graph = getattr(self.graph.chunk_entity_relation_graph, "_graph", None)
        if nx_graph is None:
            print("Graph storage does not expose a networkx graph; skipping node export.")
            return

        concept_query = """
        INSERT INTO concepts (id, title, difficulty, aliases, definitions, embedding, metadata)
        VALUES ($1, $2, NULL, $3, $4, NULL, $5)
        ON CONFLICT (title) DO UPDATE SET
            definitions = EXCLUDED.definitions,
            metadata = EXCLUDED.metadata,
            updated_at = CURRENT_TIMESTAMP
        RETURNING id
        """
        entity_query = """
        INSERT INTO nanographrag_entities (id, entity_name, entity_type, description, source_chunks, metadata)
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (id) DO UPDATE SET
            entity_type = EXCLUDED.entity_type,
            description = EXCLUDED.description,
            source_chunks = EXCLUDED.source_chunks,
            metadata = EXCLUDED.metadata
        """
        explains_query = """
        INSERT INTO explains_relationships (resource_id, concept_id, relevance_score, span_reference, metadata)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (resource_id, concept_id) DO UPDATE SET
            relevance_score = EXCLUDED.relevance_score,
            span_reference = EXCLUDED.span_reference,
            metadata = EXCLUDED.metadata
        """

        for node_id, node_data in nx_graph.nodes(data=True):
            concept_id = _deterministic_uuid("concept", node_id)
            self.concept_ids[node_id] = concept_id
            definition = node_data.get("description") or ""
            aliases = node_data.get("aliases") or []
            metadata = {
                "entity_type": node_data.get("entity_type"),
                "source_id": node_data.get("source_id"),
            }
            await self.db.fetchval(
                concept_query,
                concept_id,
                node_id,
                json.dumps(aliases or []),
                json.dumps([definition] if definition else []),
                _json(metadata),
            )

            source_chunks = split_string_by_multi_markers(
                node_data.get("source_id", ""), [GRAPH_FIELD_SEP]
            )
            chunk_refs = [
                str(self.chunk_uuid_map.get(chunk))
                for chunk in source_chunks
                if chunk in self.chunk_uuid_map
            ]
            chunk_refs = [ref for ref in chunk_refs if ref != "None"]
            await self.db.execute(
                entity_query,
                concept_id,
                node_id,
                node_data.get("entity_type"),
                definition,
                _json(chunk_refs),
                _json(metadata),
            )

            doc_chunk_map: Dict[str, List[str]] = {}
            for chunk in source_chunks:
                doc = self.chunk_to_doc.get(chunk)
                if doc is None:
                    continue
                doc_chunk_map.setdefault(doc, []).append(chunk)

            for doc_id, chunk_list in doc_chunk_map.items():
                resource_id = self.resource_ids.get(doc_id)
                if not resource_id:
                    continue
                await self.db.execute(
                    explains_query,
                    resource_id,
                    concept_id,
                    1.0,
                    f"Chunks: {', '.join(sorted(chunk_list))}",
                    _json({"chunk_ids": chunk_list}),
                )

    async def _persist_edges(self) -> None:
        nx_graph = getattr(self.graph.chunk_entity_relation_graph, "_graph", None)
        if nx_graph is None:
            return

        near_transfer_query = """
        INSERT INTO near_transfer_relationships (concept_a_id, concept_b_id, relationship_type, similarity_score, metadata)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (concept_a_id, concept_b_id, relationship_type) DO UPDATE SET
            similarity_score = EXCLUDED.similarity_score,
            metadata = EXCLUDED.metadata
        """
        raw_rel_query = """
        INSERT INTO nanographrag_relationships (id, source_entity_id, target_entity_id, relationship_type, description, weight, metadata)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON CONFLICT (id) DO NOTHING
        """

        for src, tgt, edge_data in nx_graph.edges(data=True):
            src_id = self.concept_ids.get(src)
            tgt_id = self.concept_ids.get(tgt)
            if not src_id or not tgt_id:
                continue
            a_id, b_id = sorted([src_id, tgt_id])
            metadata = {
                "source_id": edge_data.get("source_id"),
                "order": edge_data.get("order"),
            }
            await self.db.execute(
                near_transfer_query,
                a_id,
                b_id,
                "sibling",
                edge_data.get("weight", 1.0),
                _json(metadata),
            )
            await self.db.execute(
                raw_rel_query,
                uuid.uuid4(),
                src_id,
                tgt_id,
                "relationship",
                edge_data.get("description"),
                edge_data.get("weight", 1.0),
                _json(metadata),
            )

    async def _persist_communities(self) -> None:
        keys = await self.graph.community_reports.all_keys()
        if not keys:
            return
        query = """
        INSERT INTO nanographrag_communities (id, level, title, summary, entities, report, metadata)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON CONFLICT (id) DO UPDATE SET
            level = EXCLUDED.level,
            title = EXCLUDED.title,
            summary = EXCLUDED.summary,
            entities = EXCLUDED.entities,
            report = EXCLUDED.report,
            metadata = EXCLUDED.metadata
        """
        for key in keys:
            data = await self.graph.community_reports.get_by_id(key)
            if not data:
                continue
            community_id = _deterministic_uuid("community", str(key))
            await self.db.execute(
                query,
                community_id,
                data.get("level"),
                data.get("title"),
                data.get("report_json", {}).get("summary"),
                _json(data.get("nodes", [])),
                data.get("report_string"),
                _json({"community_key": key}),
            )
