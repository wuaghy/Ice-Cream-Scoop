"""Evidence-first scientific web research tool."""

__version__ = "2.0.0"

from research_tool.application import CrawlJobRunner, CrawlRequest, JobResult

__all__ = ["CrawlJobRunner", "CrawlRequest", "JobResult", "__version__"]
