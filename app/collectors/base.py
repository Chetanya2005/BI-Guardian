from abc import ABC, abstractmethod


class BaseCollector(ABC):
    """Every collector must return plain Python lists of dicts."""

    @abstractmethod
    def get_refresh_history(self) -> list[dict]: ...

    @abstractmethod
    def get_pipeline_runs(self) -> list[dict]: ...

    @abstractmethod
    def get_capacity_metrics(self) -> list[dict]: ...

    def get_report_findings(self) -> list[dict]:
        """Optional: summaries of imported .pbix files."""
        return []

    def get_quality_findings(self) -> list[dict]:
        """Optional: data-quality summaries of imported tables."""
        return []
