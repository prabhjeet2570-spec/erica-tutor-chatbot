#!/usr/bin/env python3
"""
Command-line helper for running the GraphRAG build pipeline (Milestone 3).
"""
import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.graphrag.graph_builder import GraphBuilder  # noqa: E402
from src.scraper.ingestion_pipeline import load_config  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Erica knowledge graph")
    parser.add_argument(
        "--config",
        type=str,
        default="config.yaml",
        help="Path to configuration file (default: config.yaml)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Override ingestion batch size used for nano-graphrag inserts.",
    )
    return parser.parse_args()


async def async_main() -> None:
    args = parse_args()
    config = load_config(args.config)
    builder = GraphBuilder(config=config, batch_size=args.batch_size)
    await builder.build()


def main() -> None:
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
