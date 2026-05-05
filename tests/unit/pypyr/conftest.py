"""Fixtures for pypyr unit tests."""
import pytest

from pypyr.cache.loadercache import loader_cache


@pytest.fixture
def pipeline_cache_reset():
    """Reset loader cache for each test."""
    loader_cache.clear()
    yield
    loader_cache.clear()
