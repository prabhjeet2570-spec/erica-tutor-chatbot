#!/bin/bash
# Script to backup existing graph and start fresh with optimized settings

set -e  # Exit on error

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="erica_graph_backup_${TIMESTAMP}"
GRAPH_DIR="erica_graph"

echo "=========================================="
echo "GraphRAG Reset Script"
echo "=========================================="
echo ""

# Check if graph directory exists
if [ -d "$GRAPH_DIR" ]; then
    echo "✓ Found existing graph directory: $GRAPH_DIR"
    
    # Calculate total size
    TOTAL_SIZE=$(du -sh "$GRAPH_DIR" | cut -f1)
    echo "  Size: $TOTAL_SIZE"
    
    # Count files
    FILE_COUNT=$(find "$GRAPH_DIR" -type f | wc -l)
    echo "  Files: $FILE_COUNT"
    echo ""
    
    # Create backup
    echo "Creating backup..."
    mv "$GRAPH_DIR" "$BACKUP_DIR"
    echo "✓ Backed up to: $BACKUP_DIR"
    echo ""
else
    echo "ℹ No existing graph directory found. Starting fresh."
    echo ""
fi

# Create fresh directory
echo "Creating fresh graph directory..."
mkdir -p "$GRAPH_DIR"
echo "✓ Created: $GRAPH_DIR"
echo ""

echo "=========================================="
echo "✓ Reset Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "  1. Run: python scripts/build_graph.py"
echo "  2. Monitor token usage in the logs"
echo "  3. Check for 'Each level has communities' - should see ~5-15 total"
echo ""
echo "To restore backup (if needed):"
echo "  rm -rf $GRAPH_DIR && mv $BACKUP_DIR $GRAPH_DIR"
echo ""
