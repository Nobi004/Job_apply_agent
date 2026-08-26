"""Pipeline Orchestrator.

Manages multi-stage job application pipelines with pause, resume,
retry, and status tracking. Supports dependency-based stage execution.
"""
from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class StageStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"
    SKIPPED = "skipped"


class PipelineStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class StageResult:
    stage: str
    status: StageStatus
    output: Dict[str, Any] = field(default_factory=dict)
    error: str = ""
    started_at: float = 0.0
    completed_at: float = 0.0

    def to_dict(self) -> dict:
        return {
            "stage": self.stage,
            "status": self.status.value,
            "output": self.output,
            "error": self.error,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


@dataclass
class PipelineRun:
    pipeline_id: str = ""
    status: PipelineStatus = PipelineStatus.CREATED
    current_stage: str = ""
    stages: List[StageResult] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: float = 0.0
    updated_at: float = 0.0
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "pipeline_id": self.pipeline_id,
            "status": self.status.value,
            "current_stage": self.current_stage,
            "stages": [s.to_dict() for s in self.stages],
            "context": self.context,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "error": self.error,
        }


class PipelineOrchestrator:
    """Orchestrate multi-stage pipelines with pause/resume support."""

    def __init__(self):
        self._stages: Dict[str, Callable] = {}
        self._runs: Dict[str, PipelineRun] = {}

    def register_stage(self, name: str, handler: Callable) -> None:
        """Register a pipeline stage handler."""
        self._stages[name] = handler

    def create_run(
        self,
        stages: List[str],
        context: Optional[Dict[str, Any]] = None,
        pipeline_id: Optional[str] = None,
    ) -> PipelineRun:
        """Create a new pipeline run."""
        pid = pipeline_id or str(uuid.uuid4())
        now = time.time()
        run = PipelineRun(
            pipeline_id=pid,
            status=PipelineStatus.CREATED,
            stages=[
                StageResult(stage=s, status=StageStatus.PENDING)
                for s in stages
            ],
            context=context or {},
            created_at=now,
            updated_at=now,
        )
        self._runs[pid] = run
        return run

    def get_run(self, pipeline_id: str) -> Optional[PipelineRun]:
        """Get a pipeline run by ID."""
        return self._runs.get(pipeline_id)

    def list_runs(self, status: Optional[PipelineStatus] = None) -> List[PipelineRun]:
        """List all runs, optionally filtered by status."""
        runs = list(self._runs.values())
        if status:
            runs = [r for r in runs if r.status == status]
        return runs

    def execute(
        self,
        pipeline_id: str,
        stop_on_failure: bool = True,
    ) -> PipelineRun:
        """Execute all pending stages in a pipeline.

        Args:
            pipeline_id: ID of the pipeline run.
            stop_on_failure: Stop execution if a stage fails.

        Returns:
            Updated PipelineRun.
        """
        run = self._runs.get(pipeline_id)
        if not run:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        run.status = PipelineStatus.RUNNING
        run.updated_at = time.time()

        for stage_result in run.stages:
            if stage_result.status in (StageStatus.COMPLETED, StageStatus.SKIPPED):
                continue

            if stage_result.status == StageStatus.PAUSED:
                continue

            run.current_stage = stage_result.stage
            stage_result.status = StageStatus.RUNNING
            stage_result.started_at = time.time()

            handler = self._stages.get(stage_result.stage)
            if not handler:
                stage_result.status = StageStatus.SKIPPED
                stage_result.error = f"No handler registered for stage: {stage_result.stage}"
                continue

            try:
                output = handler(run.context)
                if isinstance(output, dict):
                    run.context.update(output)
                    stage_result.output = output
                stage_result.status = StageStatus.COMPLETED
                stage_result.completed_at = time.time()
            except Exception as e:
                stage_result.status = StageStatus.FAILED
                stage_result.error = str(e)
                stage_result.completed_at = time.time()
                logger.error("Stage %s failed: %s", stage_result.stage, e)

                if stop_on_failure:
                    run.status = PipelineStatus.FAILED
                    run.error = f"Stage {stage_result.stage} failed: {e}"
                    break

        if run.status == PipelineStatus.RUNNING:
            all_done = all(
                s.status in (StageStatus.COMPLETED, StageStatus.SKIPPED)
                for s in run.stages
            )
            run.status = PipelineStatus.COMPLETED if all_done else PipelineStatus.PAUSED

        run.updated_at = time.time()
        return run

    def pause_run(self, pipeline_id: str) -> PipelineRun:
        """Pause a running pipeline."""
        run = self._runs.get(pipeline_id)
        if not run:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        if run.status == PipelineStatus.RUNNING:
            run.status = PipelineStatus.PAUSED
            for s in run.stages:
                if s.status == StageStatus.RUNNING:
                    s.status = StageStatus.PAUSED
            run.updated_at = time.time()

        return run

    def resume_run(self, pipeline_id: str) -> PipelineRun:
        """Resume a paused pipeline."""
        run = self._runs.get(pipeline_id)
        if not run:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        if run.status == PipelineStatus.PAUSED:
            return self.execute(pipeline_id)

        return run

    def retry_stage(self, pipeline_id: str, stage_name: str) -> PipelineRun:
        """Retry a specific stage."""
        run = self._runs.get(pipeline_id)
        if not run:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        for s in run.stages:
            if s.stage == stage_name and s.status == StageStatus.FAILED:
                s.status = StageStatus.PENDING
                s.error = ""
                s.output = {}
                break

        run.status = PipelineStatus.RUNNING
        run.updated_at = time.time()
        return self.execute(pipeline_id)

    def delete_run(self, pipeline_id: str) -> bool:
        """Delete a pipeline run."""
        return self._runs.pop(pipeline_id, None) is not None
