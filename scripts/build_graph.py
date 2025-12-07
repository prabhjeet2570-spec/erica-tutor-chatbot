#!/usr/bin/env python3
import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.graphrag.graph_builder import GraphBuilder  # noqa: E402


def setup_logging(verbose: bool = False):
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('build_graph.log')
        ]
    )


def parse_args() -> argparse.Namespace:
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="Build Erica knowledge graph from PostgreSQL raw content using nano-graphrag"
    )
    
    parser.add_argument(
        "--config",
        type=str,
        default="config.yaml",
        help="Path to configuration file (default: config.yaml)",
    )
    
    parser.add_argument(
        "--working-dir",
        type=str,
        default=None,
        help="Override working directory for GraphRAG storage (default: from config)",
    )
    
    parser.add_argument(
        "--content-types",
        type=str,
        nargs="+",
        default=None,
        help="Content types to process (e.g., web pdf video). If not specified, processes all types.",
    )
    
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of documents to process (default: all)",
    )
    
    parser.add_argument(
        "--batch-size",
        type=int,
        default=10,
        help="Number of documents to process in each batch (default: 10)",
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    
    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help="Run a test query after building the graph",
    )
    
    parser.add_argument(
        "--query-mode",
        type=str,
        default="local",
        choices=["local", "global", "naive"],
        help="Query mode: local (entity-focused), global (community summaries), naive (vector search)",
    )
    
    parser.add_argument(
        "--export",
        action="store_true",
        help="Export graph to GraphML format after building",
    )
    
    parser.add_argument(
        "--stats-only",
        action="store_true",
        help="Only show graph statistics, don't build",
    )
    
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing progress file (if it exists)",
    )
    
    parser.add_argument(
        "--fresh-start",
        action="store_true",
        help="Start fresh, ignoring any existing progress file",
    )
    
    return parser.parse_args()


async def async_main() -> None:
    """Main async entry point"""
    args = parse_args()
    setup_logging(args.verbose)
    
    logger = logging.getLogger(__name__)
    logger.info("=" * 80)
    logger.info("Erica GraphRAG Builder")
    logger.info("=" * 80)
    
    # Initialize GraphBuilder
    try:
        builder = GraphBuilder(
            config_path=args.config,
            working_dir=args.working_dir
        )
        
        await builder.initialize()
        
        # If stats-only, just show statistics and exit
        if args.stats_only:
            logger.info("\nGraph Statistics:")
            stats = await builder.get_graph_statistics()
            for key, value in stats.items():
                logger.info(f"  {key}: {value}")
            return
        
        # Build the graph from database
        logger.info("\nStarting graph build process...")
        logger.info(f"  Config: {args.config}")
        logger.info(f"  Working dir: {builder.working_dir}")
        logger.info(f"  Content types: {args.content_types or 'all'}")
        logger.info(f"  Limit: {args.limit or 'none'}")
        logger.info(f"  Batch size: {args.batch_size}")
        
        stats = await builder.build_graph_from_database(
            content_types=args.content_types,
            limit=args.limit,
            batch_size=args.batch_size,
            resume=args.resume,
            fresh_start=args.fresh_start
        )
        
        # Display results
        logger.info("\n" + "=" * 80)
        logger.info("BUILD COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Total documents: {stats['total_docs']}")
        logger.info(f"Successfully processed: {stats['processed']}")
        logger.info(f"Failed: {stats['failed']}")
        logger.info(f"Skipped: {stats['skipped']}")
        
        if 'duration' in stats:
            logger.info(f"Duration: {stats['duration']:.2f} seconds")
            if stats['processed'] > 0:
                logger.info(f"Average time per document: {stats['duration'] / stats['processed']:.2f} seconds")
        
        # Show graph statistics
        logger.info("\n" + "=" * 80)
        logger.info("GRAPH STATISTICS")
        logger.info("=" * 80)
        
        graph_stats = await builder.get_graph_statistics()
        for key, value in graph_stats.items():
            logger.info(f"  {key}: {value}")
        
        # Export if requested
        if args.export:
            logger.info("\n" + "=" * 80)
            logger.info("EXPORTING GRAPH")
            logger.info("=" * 80)
            
            graph_path = await builder.export_graph()
            logger.info(f"Graph exported to: {graph_path}")
        
        # Run test query if provided
        if args.query:
            logger.info("\n" + "=" * 80)
            logger.info("TEST QUERY")
            logger.info("=" * 80)
            logger.info(f"Query: {args.query}")
            logger.info(f"Mode: {args.query_mode}")
            
            response = await builder.query(
                args.query,
                mode=args.query_mode
            )
            
            logger.info("\nResponse:")
            logger.info("-" * 80)
            logger.info(response)
            logger.info("-" * 80)
        
        logger.info("\n✓ All operations completed successfully!")
        
    except Exception as e:
        logger.error(f"\n✗ Error: {e}", exc_info=True)
        sys.exit(1)
    
    finally:
        # Clean up
        if 'builder' in locals():
            await builder.cleanup()


def main() -> None:
    """Main entry point"""
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        sys.exit(0)
    except Exception as e:
        print(f"\nFatal error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
