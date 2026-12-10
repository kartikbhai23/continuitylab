"""Project services: wires configuration, database, museum and orchestrator.

The project configuration file (``continuitylab.json``) is the source of truth
for version registration; the SQLite database mirrors it for fast queries.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .config import Project, new_run_id
from .core.models import VersionRef
from .core.session import AdapterClientFactory, RunOrchestrator
from .museum.database import Database
from .museum.fixtures import FixtureStore


class ProjectServices:
    """Facade over a project's persistent services."""

    def __init__(
        self,
        project: Project,
        *,
        adapter_factory: AdapterClientFactory | None = None,
        tool_version: str = "0.1.0",
    ) -> None:
        self.project = project
        project.ensure_dirs()
        self.db = Database(project.data_dir / "continuitylab.sqlite3")
        self._mirror_versions()
        self.fixtures = FixtureStore(
            project.museum_dir,
            self.db,
            version_exists=lambda vid: project.get_version(vid) is not None,
        )
        self.orchestrator = RunOrchestrator(
            project=project,
            fixtures=self.fixtures,
            adapter_factory=adapter_factory,
            tool_version=tool_version,
        )

    def _mirror_versions(self) -> None:
        for version in self.project.config.versions:
            self.db.upsert_version(
                {
                    "version_id": version.version_id,
                    "game_id": version.game_id,
                    "label": version.label,
                    "adapter": version.adapter,
                    "launch": version.launch.model_dump(),
                    "metadata": version.metadata,
                    "created_at": "",
                }
            )

    # -- versions ---------------------------------------------------------------

    def add_version(self, version: VersionRef) -> None:
        self.project.add_version(version)
        self._mirror_versions()

    def list_versions(self) -> list[VersionRef]:
        return list(self.project.config.versions)

    def remove_version(self, version_id: str) -> bool:
        removed = self.project.remove_version(version_id)
        if removed:
            self.db.delete_version(version_id)
        return removed

    # -- runs ---------------------------------------------------------------------

    def new_run_id(self) -> str:
        return new_run_id()

    def close(self) -> None:
        self.db.close()

    def __enter__(self) -> "ProjectServices":
        return self

    def __exit__(self, *exc) -> None:
        self.close()