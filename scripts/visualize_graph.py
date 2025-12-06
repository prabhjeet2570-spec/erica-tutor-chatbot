#!/usr/bin/env python3
import xml.etree.ElementTree as ET
import json
from pathlib import Path


def extract_relationship_label(description):
    if not description:
        return 'relates_to'
    
    desc_lower = description.lower()
    
    # Check for specific pedagogical relationship types in order of specificity
    
    # 1. Check for prerequisite relationships
    prereq_patterns = [
        'prerequisite', 'prereq', 'must be understood before', 
        'required before', 'foundation for', 'precedes'
    ]
    if any(pattern in desc_lower for pattern in prereq_patterns):
        return 'prereq_of'
    
    # 2. Check for explanation relationships
    explain_patterns = [
        'explains', 'describes', 'teaches', 'introduces',
        'covers', 'discusses', 'presents', 'illustrates'
    ]
    if any(pattern in desc_lower for pattern in explain_patterns):
        return 'explains'
    
    # 3. Check for example/demonstration relationships
    example_patterns = [
        'exemplifies', 'demonstrates', 'example of', 'illustrates',
        'shows', 'applies', 'implements', 'uses'
    ]
    if any(pattern in desc_lower for pattern in example_patterns):
        return 'exemplifies'
    
    # 4. Check for near_transfer relationships with subtypes
    # Sibling relationships
    sibling_patterns = ['sibling', 'related to', 'similar to', 'analogous to']
    if any(pattern in desc_lower for pattern in sibling_patterns):
        return 'near_transfer:sibling'
    
    # Contrast relationships
    contrast_patterns = ['contrasts with', 'differs from', 'opposite of', 'versus']
    if any(pattern in desc_lower for pattern in contrast_patterns):
        return 'near_transfer:contrasts_with'
    
    # Is-a (type/subtype) relationships
    isa_patterns = ['is a', 'type of', 'kind of', 'subclass of', 'instance of']
    if any(pattern in desc_lower for pattern in isa_patterns):
        return 'near_transfer:is_a'
    
    # Part-of (composition) relationships
    partof_patterns = ['part of', 'component of', 'element of', 'contained in', 'belongs to']
    if any(pattern in desc_lower for pattern in partof_patterns):
        return 'near_transfer:part_of'
    
    # Generic near_transfer if none of the above but seems related
    transfer_patterns = ['related', 'connected', 'associated', 'linked']
    if any(pattern in desc_lower for pattern in transfer_patterns):
        return 'near_transfer'
    
    # Default to generic relationship
    return 'relates_to'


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
        
        # Extract a short label from the description for display
        edge_data['label'] = extract_relationship_label(edge_data['description'])
        
        edges.append(edge_data)
    
    return {'nodes': nodes, 'edges': edges}


def main():
    graphml_path = Path('erica_graph/graph_chunk_entity_relation.graphml')
    output_path = Path('public/graph_data.json')
    
    if not graphml_path.exists():
        print(f"Error: GraphML file not found at {graphml_path}")
        return
    
    # Ensure public directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"Parsing {graphml_path}...")
    graph_data = parse_graphml(graphml_path)
    
    print(f"Found {len(graph_data['nodes'])} nodes and {len(graph_data['edges'])} edges")
    
    # Save graph data to JSON
    with open(output_path, 'w') as f:
        json.dump(graph_data, f, indent=2)
    
    print(f"Graph data saved to {output_path}")


if __name__ == '__main__':
    main()
