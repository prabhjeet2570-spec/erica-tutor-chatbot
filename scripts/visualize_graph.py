#!/usr/bin/env python3
"""
Script to convert GraphML to JSON format for web visualization
"""
import xml.etree.ElementTree as ET
import json
from pathlib import Path


def parse_graphml(graphml_path):
    """Parse GraphML file and extract nodes and edges"""
    tree = ET.parse(graphml_path)
    root = tree.getroot()
    
    # Define namespace
    ns = {'graphml': 'http://graphml.graphdrawing.org/xmlns'}
    
    # Parse nodes
    nodes = []
    node_elements = root.findall('.//graphml:node', ns)
    
    for node in node_elements:
        node_id = node.get('id').strip('"')  # Remove quotes from ID
        node_data = {'id': node_id, 'label': node_id}
        
        # Extract node attributes
        for data in node.findall('graphml:data', ns):
            key = data.get('key')
            value = data.text
            
            if key == 'd1':  # description
                node_data['description'] = value.strip('"') if value else ''
            elif key == 'd2':  # entity_type
                node_data['type'] = value.strip('"') if value else 'UNKNOWN'
            elif key == 'd3':  # clusters
                try:
                    cluster_info = json.loads(value)
                    if cluster_info and len(cluster_info) > 0:
                        node_data['cluster'] = cluster_info[0].get('cluster', 0)
                except:
                    node_data['cluster'] = 0
        
        nodes.append(node_data)
    
    # Parse edges
    edges = []
    edge_elements = root.findall('.//graphml:edge', ns)
    
    for edge in edge_elements:
        source = edge.get('source').strip('"')  # Remove quotes from source
        target = edge.get('target').strip('"')  # Remove quotes from target
        edge_data = {
            'from': source,
            'to': target,
            'weight': 1.0,
            'description': ''
        }
        
        # Extract edge attributes
        for data in edge.findall('graphml:data', ns):
            key = data.get('key')
            value = data.text
            
            if key == 'd4':  # weight
                try:
                    edge_data['weight'] = float(value)
                except:
                    edge_data['weight'] = 1.0
            elif key == 'd5':  # description
                edge_data['description'] = value.strip('"') if value else ''
        
        edges.append(edge_data)
    
    return {'nodes': nodes, 'edges': edges}


def main():
    graphml_path = Path('erica_graph/graph_chunk_entity_relation.graphml')
    output_path = Path('erica_graph/graph_data.json')
    
    if not graphml_path.exists():
        print(f"Error: GraphML file not found at {graphml_path}")
        return
    
    print(f"Parsing {graphml_path}...")
    graph_data = parse_graphml(graphml_path)
    
    print(f"Found {len(graph_data['nodes'])} nodes and {len(graph_data['edges'])} edges")
    
    # Save to JSON
    with open(output_path, 'w') as f:
        json.dump(graph_data, f, indent=2)
    
    print(f"Graph data saved to {output_path}")


if __name__ == '__main__':
    main()
