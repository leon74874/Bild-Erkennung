"""Tests für app/services/vector_index_service.py (NumPy-Backend)."""
import numpy as np
import pytest

from app.core.exceptions import VectorIndexError
from app.services.vector_index_service import NumpyVectorIndexService


def test_numpy_vector_index_returns_nearest_neighbor(tmp_path):
    index = NumpyVectorIndexService(dimension=4, index_path=str(tmp_path / "test.index"))

    vector_a = np.array([1.0, 0.0, 0.0, 0.0], dtype="float32")
    vector_b = np.array([0.0, 1.0, 0.0, 0.0], dtype="float32")
    index.add(vector_a, item_id=1)
    index.add(vector_b, item_id=2)

    results = index.search(vector_a, top_k=1)

    assert len(results) == 1
    assert results[0][0] == 1
    assert results[0][1] > 0.99


def test_numpy_vector_index_returns_results_sorted_by_similarity(tmp_path):
    index = NumpyVectorIndexService(dimension=2, index_path=str(tmp_path / "test.index"))
    index.add(np.array([1.0, 0.0], dtype="float32"), item_id=1)
    index.add(np.array([0.7, 0.7], dtype="float32"), item_id=2)
    index.add(np.array([0.0, 1.0], dtype="float32"), item_id=3)

    results = index.search(np.array([1.0, 0.0], dtype="float32"), top_k=3)

    ids_in_order = [item_id for item_id, _ in results]
    assert ids_in_order == [1, 2, 3]


def test_numpy_vector_index_save_and_reload(tmp_path):
    index_path = str(tmp_path / "persisted.index")
    index = NumpyVectorIndexService(dimension=2, index_path=index_path)
    index.add(np.array([1.0, 0.0], dtype="float32"), item_id=42)
    index.save()

    reloaded = NumpyVectorIndexService(dimension=2, index_path=index_path)
    assert reloaded.size() == 1

    results = reloaded.search(np.array([1.0, 0.0], dtype="float32"), top_k=1)
    assert results[0][0] == 42


def test_numpy_vector_index_empty_search_returns_empty_list(tmp_path):
    index = NumpyVectorIndexService(dimension=4, index_path=str(tmp_path / "empty.index"))
    assert index.search(np.array([1.0, 0.0, 0.0, 0.0], dtype="float32"), top_k=5) == []


def test_numpy_vector_index_raises_on_dimension_mismatch(tmp_path):
    index = NumpyVectorIndexService(dimension=4, index_path=str(tmp_path / "test.index"))
    with pytest.raises(VectorIndexError):
        index.add(np.array([1.0, 0.0], dtype="float32"), item_id=1)
