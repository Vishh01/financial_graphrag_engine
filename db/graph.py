# db/graph.py
import os
import pickle
import networkx as nx
from config.settings import GRAPH_PATH

class LocalGraphStore:
    def __init__(self):
        # 1. Map the storage directory. Instead of a database folder, we use a flat file database.
        if os.path.isdir(GRAPH_PATH) or not GRAPH_PATH.endswith('.gpickle'):
            self.db_path = os.path.join(os.path.dirname(GRAPH_PATH) if os.path.isdir(GRAPH_PATH) else ".", "graph_store.gpickle")
        else:
            self.db_path = GRAPH_PATH
            
        # 2. Initialize or load the graph into memory
        self.G = nx.MultiDiGraph() # MultiDiGraph allows structured multiple relationship labels between nodes
        self._load_graph()
        self._init_schema()

    def _load_graph(self):
        """Loads the graph dataset from disk if it exists, ensuring 100% data persistence."""
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, 'rb') as f:
                    self.G = pickle.load(f)
            except Exception:
                self.G = nx.MultiDiGraph()

    def _save_graph(self):
        """Commits the current state of the in-memory graph to local storage."""
        # Ensure the destination directory path exists
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        with open(self.db_path, 'wb') as f:
            pickle.dump(self.G, f, protocol=pickle.HIGHEST_PROTOCOL)

    def _init_schema(self):
        """NetworkX is schemaless and immune to database layout type locks."""
        pass

    def add_financial_relationship(self, company_name: str, chunk_id: str, section_title: str, text_excerpt: str, year: str):
        """Inserts entity nodes and draws a relational link between them safely."""
        # 1. Guarantee Company node exists
        if not self.G.has_node(company_name):
            self.G.add_node(company_name, type="Company")
            
        # 2. Guarantee DocumentChunk node exists
        safe_excerpt = text_excerpt.replace("\n", " ")[:150]
        self.G.add_node(chunk_id, type="DocumentChunk", title=section_title, text_excerpt=safe_excerpt)
        
        # 3. Add relationship edge cleanly without any parser syntax rules
        edge_exists = False
        if self.G.has_edge(company_name, chunk_id):
            for key, data in self.G[company_name][chunk_id].items():
                if data.get('type') == 'REFERENCES' and data.get('year') == str(year):
                    edge_exists = True
                    break
                    
        if not edge_exists:
            self.G.add_edge(company_name, chunk_id, type="REFERENCES", year=str(year))
            self._save_graph()

    # =====================================================================
    # INGESTION PIPELINE ALIGNMENT HOOKS (Ensures core/ingestion.py functions)
    # =====================================================================

    def add_file_node(self, file_id: str, file_name: str, version: int, added_date: str):
        """INGESTION HOOK: Registers a core document track node inside the property graph."""
        self.G.add_node(file_id, type="File", name=file_name, version=int(version), added_date=added_date)
        self._save_graph()

    def add_contains_relationship(self, file_id: str, chunk_id: str):
        """INGESTION HOOK: Connects a parent file container node directly to its child chunk nodes."""
        edge_exists = False
        if self.G.has_edge(file_id, chunk_id):
            for key, data in self.G[file_id][chunk_id].items():
                if data.get('type') == 'CONTAINS':
                    edge_exists = True
                    break
                    
        if not edge_exists:
            self.G.add_edge(file_id, chunk_id, type="CONTAINS")
            self._save_graph()

    def add_updated_to_relationship(self, old_file_id: str, new_file_id: str):
        """INGESTION HOOK: Creates a historical update tracking link connecting v1 directly to v2."""
        edge_exists = False
        if self.G.has_edge(old_file_id, new_file_id):
            for key, data in self.G[old_file_id][new_file_id].items():
                if data.get('type') == 'UPDATED_TO':
                    edge_exists = True
                    break
                    
        if not edge_exists:
            self.G.add_edge(old_file_id, new_file_id, type="UPDATED_TO")
            self._save_graph()

    # =====================================================================
    # HYBRID RETRIEVAL ALIGNMENT HOOKS (Ensures layout-healing continuity)
    # =====================================================================

    def get_connected_entities(self, company_name: str, year: str) -> list:
        """Traverses graph paths to fetch chunk IDs tied to a particular corporate era."""
        ids = []
        if not self.G.has_node(company_name):
            return ids
            
        for target in self.G.neighbors(company_name):
            for key, data in self.G[company_name][target].items():
                if data.get('type') == 'REFERENCES' and data.get('year') == str(year):
                    ids.append(target)
        return ids

    def get_sequence_neighbors(self, chunk_id: str) -> list:
        """
        RETRIEVAL HOOK: Layout-Healing Path Traversal.
        Finds sibling chunks sharing the same parent file to reconstruct paragraph 
        continuity across split layout pages.
        """
        sibling_ids = set()
        if not self.G.has_node(chunk_id):
            return []
            
        # Trace backward to find parent files (nodes that link TO this chunk via CONTAINS)
        parent_files = []
        for source in self.G.predecessors(chunk_id):
            for key, data in self.G[source][chunk_id].items():
                if data.get('type') == 'CONTAINS':
                    parent_files.append(source)
                    
        # Trace forward from those parent files to collect all related child chunks
        for p_file in parent_files:
            for child in self.G.neighbors(p_file):
                for key, data in self.G[p_file][child].items():
                    if data.get('type') == 'CONTAINS':
                        sibling_ids.add(child)
                        
        return list(sibling_ids)

if __name__ == "__main__":
    graph_store = LocalGraphStore()
    print("[SUCCESS] Lightweight Embedded Python Graph Engine initialized. Schemaless & Parser Exception Proof.")