# tests/test_ingestion.py
import pytest
from unittest.mock import MagicMock
from core.ingestion import Financial_Ingestion_Pipeline

@pytest.fixture
def mock_subsystems():
    """Generates mocked instances of our database layers matching active signatures."""
    cache = MagicMock()
    v_db = MagicMock()
    g_db = MagicMock()
    return cache, v_db, g_db

def test_compute_hash_integrity(mock_subsystems, tmp_path):
    """Validates that your SHA-256 digital fingerprinting is perfectly deterministic."""
    cache, v_db, g_db = mock_subsystems
    pipeline = Financial_Ingestion_Pipeline(cache, v_db, g_db)
    
    # Create a dummy file on disk to pass to the opening stream buffer
    test_file = tmp_path / "sample_filing.txt"
    test_file.write_text("Consistent operational filing data.")
    
    hash_1 = pipeline._compute_hash(str(test_file))
    hash_2 = pipeline._compute_hash(str(test_file))
    
    assert len(hash_1) == 64  # Verifies valid SHA-256 string size
    assert hash_1 == hash_2   # Must yield exact identical signatures

def test_execute_idempotency_bypass(mock_subsystems, tmp_path):
    """Ensures that files matching registered hashes skip vector/graph processing entirely."""
    cache, v_db, g_db = mock_subsystems
    pipeline = Financial_Ingestion_Pipeline(cache, v_db, g_db)
    
    # Create an arbitrary testing file
    test_file = tmp_path / "aplle_internal_q2_2026.pdf"
    test_file.write_text("Dummy corporate content.")
    
    # Ground-Truth Alignment: Force cache manager to match the existing fingerprint signature
    cache.get_record_by_fingerprint.return_value = {
        "file_id": "existing-uuid-111",
        "fingerprint": "mocked-sha256-string",
        "ticker": "AAPL",
        "clearance": "L2",
        "is_active": 1
    }
    
    # Trigger execution engine using your exact argument layout
    result = pipeline.execute(
        file_path=str(test_file),
        clearance="L2",
        ticker="AAPL",
        year="2026",
        quarter="Q2"
    )
    
    # Assertions tracking your exact codebase calls
    assert result["status"] == "skipped"
    assert result["windows_created"] == 0
    
    # Verify that your core database writers were bypassed to ensure strict idempotency
    v_db.add_chunk.assert_not_called()
    g_db.add_financial_relationship.assert_not_called()
    
