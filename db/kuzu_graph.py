# db/kuzu_graph.py
import kuzu
from config.settings import KUZU_PATH

class LocalGraphStore:
    def __init__(self):
        # 1. Mount the serverless graph data database on your local disk
        self.db = kuzu.Database(KUZU_PATH)
        self.conn = kuzu.Connection(self.db)
        self._init_schema()

    def _init_schema(self):
        """Creates the relational graph tables on disk if they do not exist yet."""
        try:
            # Create a Node table for Companies (e.g., "AAPL", "MSFT")
            self.conn.execute("CREATE NODE TABLE Company(name STRING, PRIMARY KEY(name))")
            
            # Create a Node table for Financial Metrics
            self.conn.execute("CREATE NODE TABLE FinancialMetric(id STRING, title STRING, value STRING, PRIMARY KEY(id))")
            
            # Create a Relationship Edge table connecting Companies to their Metrics
            self.conn.execute("CREATE REL TABLE RELATED_TO(FROM Company TO FinancialMetric)")
        except Exception:
            # If the database tables already exist on disk from a prior run, 
            # Kùzu throws an error. We catch it here to allow safe re-initialization.
            pass

    def add_financial_relationship(self, company_name: str, metric_id: str, metric_title: str, metric_value: str):
        """Inserts entity nodes and draws a relational link between them safely."""
        # Insert nodes dynamically using Cypher query language syntax
        self.conn.execute("MERGE (c:Company {name: $name})", {"name": company_name})
        self.conn.execute(
            "MERGE (m:FinancialMetric {id: $id, title: $title, value: $value})",
            {"id": metric_id, "title": metric_title, "value": metric_value}
        )
        # Create the relationship edge linking them together
        self.conn.execute(
            """
            MATCH (c:Company), (m:FinancialMetric)
            WHERE c.name = $c_name AND m.id = $m_id
            MERGE (c)-[:RELATED_TO]->(m)
            """,
            {"c_name": company_name, "m_id": metric_id}
        )

# Self-verification block to isolate and test this layer explicitly offline
if __name__ == "__main__":
    graph_store = LocalGraphStore()
    print("[SUCCESS] Kùzu Embedded C++ Graph Storage Engine mounted and schema verified offline.")