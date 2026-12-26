"""Search and Freshness module exports."""

from src.app.search.base import SearchProvider
from src.app.search.exa import ExaSearchService
from src.app.search.orchestrator import (
    PipelineLatencyMetrics,
    PipelineResult,
    SearchAugmentedPipeline,
)
from src.app.search.router import FreshnessRouter
from src.app.search.simulated import SimulatedSearchService
from src.app.search.types import (
    FreshnessDecision,
    SearchAuthenticationError,
    SearchCancelledError,
    SearchConfig,
    SearchConfigurationError,
    SearchEmptyResultsError,
    SearchError,
    SearchProviderError,
    SearchRateLimitError,
    SearchResponse,
    SearchResult,
    SearchTimeoutError,
)

__all__ = [
    "ExaSearchService",
    "FreshnessDecision",
    "FreshnessRouter",
    "PipelineLatencyMetrics",
    "PipelineResult",
    "SearchAugmentedPipeline",
    "SearchAuthenticationError",
    "SearchCancelledError",
    "SearchConfig",
    "SearchConfigurationError",
    "SearchEmptyResultsError",
    "SearchError",
    "SearchProvider",
    "SearchProviderError",
    "SearchRateLimitError",
    "SearchResponse",
    "SearchResult",
    "SearchTimeoutError",
    "SimulatedSearchService",
]
