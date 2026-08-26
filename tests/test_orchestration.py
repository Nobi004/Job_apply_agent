"""Tests for Sprint 7D: Pipeline Orchestration.

Tests PipelineOrchestrator, EventBus, CronScheduler.
"""
import time

import pytest

from src.orchestration.pipeline import (
    PipelineOrchestrator, PipelineRun, PipelineStatus, StageStatus,
)
from src.orchestration.events import EventBus, Event
from src.orchestration.cron import CronScheduler, ScheduledJob


# ─────────────────────────────────────────────────────
# PipelineOrchestrator Tests
# ─────────────────────────────────────────────────────

class TestPipelineOrchestrator:
    def test_create_run(self):
        orch = PipelineOrchestrator()
        run = orch.create_run(["fetch", "analyze", "apply"])
        assert isinstance(run, PipelineRun)
        assert run.status == PipelineStatus.CREATED
        assert len(run.stages) == 3

    def test_create_run_with_custom_id(self):
        orch = PipelineOrchestrator()
        run = orch.create_run(["s1"], pipeline_id="my-pipeline")
        assert run.pipeline_id == "my-pipeline"

    def test_create_run_with_context(self):
        orch = PipelineOrchestrator()
        run = orch.create_run(["s1"], context={"key": "value"})
        assert run.context["key"] == "value"

    def test_get_run(self):
        orch = PipelineOrchestrator()
        run = orch.create_run(["s1"], pipeline_id="test-id")
        fetched = orch.get_run("test-id")
        assert fetched is not None
        assert fetched.pipeline_id == "test-id"

    def test_get_nonexistent_run(self):
        orch = PipelineOrchestrator()
        assert orch.get_run("nonexistent") is None

    def test_list_runs(self):
        orch = PipelineOrchestrator()
        orch.create_run(["s1"], pipeline_id="a")
        orch.create_run(["s2"], pipeline_id="b")
        assert len(orch.list_runs()) == 2

    def test_list_runs_by_status(self):
        orch = PipelineOrchestrator()
        orch.create_run(["s1"], pipeline_id="a")
        orch.create_run(["s2"], pipeline_id="b")
        assert len(orch.list_runs(PipelineStatus.CREATED)) == 2

    def test_execute_simple_pipeline(self):
        orch = PipelineOrchestrator()
        results = []
        orch.register_stage("step1", lambda ctx: {"step1_done": True})
        orch.register_stage("step2", lambda ctx: {"step2_done": True})

        run = orch.create_run(["step1", "step2"], pipeline_id="simple")
        run = orch.execute("simple")
        assert run.status == PipelineStatus.COMPLETED
        assert run.context["step1_done"] is True
        assert run.context["step2_done"] is True

    def test_execute_with_failure(self):
        orch = PipelineOrchestrator()
        orch.register_stage("ok", lambda ctx: {"ok": True})
        orch.register_stage("fail", lambda ctx: (_ for _ in ()).throw(ValueError("boom")))

        run = orch.create_run(["ok", "fail"], pipeline_id="fail-test")
        run = orch.execute("fail-test")
        assert run.status == PipelineStatus.FAILED

    def test_execute_no_stop_on_failure(self):
        orch = PipelineOrchestrator()
        orch.register_stage("ok", lambda ctx: {"ok": True})

        run = orch.create_run(["ok", "missing"], pipeline_id="no-stop")
        run = orch.execute("no-stop", stop_on_failure=False)
        assert run.status == PipelineStatus.COMPLETED

    def test_pause_run(self):
        orch = PipelineOrchestrator()
        orch.create_run(["s1"], pipeline_id="pause-test")
        orch._runs["pause-test"].status = PipelineStatus.RUNNING
        run = orch.pause_run("pause-test")
        assert run.status == PipelineStatus.PAUSED

    def test_resume_run(self):
        orch = PipelineOrchestrator()
        orch.register_stage("s1", lambda ctx: {"done": True})
        orch.create_run(["s1"], pipeline_id="resume-test")
        orch._runs["resume-test"].status = PipelineStatus.PAUSED
        run = orch.resume_run("resume-test")
        assert run.status == PipelineStatus.COMPLETED

    def test_retry_stage(self):
        orch = PipelineOrchestrator()
        call_count = [0]

        def sometimes_fail(ctx):
            call_count[0] += 1
            if call_count[0] == 1:
                raise ValueError("First attempt fails")
            return {"retried": True}

        orch.register_stage("flaky", sometimes_fail)
        orch.create_run(["flaky"], pipeline_id="retry-test")
        orch.execute("retry-test", stop_on_failure=False)
        assert orch.get_run("retry-test").stages[0].status == StageStatus.FAILED

        run = orch.retry_stage("retry-test", "flaky")
        assert run.status == PipelineStatus.COMPLETED

    def test_delete_run(self):
        orch = PipelineOrchestrator()
        orch.create_run(["s1"], pipeline_id="delete-me")
        assert orch.delete_run("delete-me") is True
        assert orch.get_run("delete-me") is None

    def test_to_dict(self):
        orch = PipelineOrchestrator()
        run = orch.create_run(["s1"])
        d = run.to_dict()
        assert "pipeline_id" in d
        assert "stages" in d
        assert "status" in d

    def test_nonexistent_pipeline_raises(self):
        orch = PipelineOrchestrator()
        with pytest.raises(ValueError):
            orch.execute("nonexistent")
        with pytest.raises(ValueError):
            orch.pause_run("nonexistent")
        with pytest.raises(ValueError):
            orch.resume_run("nonexistent")


# ─────────────────────────────────────────────────────
# EventBus Tests
# ─────────────────────────────────────────────────────

class TestEventBus:
    def test_subscribe_and_publish(self):
        bus = EventBus()
        received = []
        bus.subscribe("test.event", lambda e: received.append(e))
        bus.emit("test.event", {"key": "value"})
        assert len(received) == 1
        assert received[0].data["key"] == "value"

    def test_multiple_subscribers(self):
        bus = EventBus()
        count = [0, 0]
        bus.subscribe("multi", lambda e: count.__setitem__(0, count[0] + 1))
        bus.subscribe("multi", lambda e: count.__setitem__(1, count[1] + 1))
        bus.emit("multi")
        assert count == [1, 1]

    def test_wildcard_subscriber(self):
        bus = EventBus()
        received = []
        bus.subscribe("*", lambda e: received.append(e))
        bus.emit("any.event")
        bus.emit("another.event")
        assert len(received) == 2

    def test_unsubscribe(self):
        bus = EventBus()
        handler = lambda e: None
        bus.subscribe("test", handler)
        assert bus.unsubscribe("test", handler) is True
        assert bus.unsubscribe("test", handler) is False

    def test_event_history(self):
        bus = EventBus()
        bus.emit("a")
        bus.emit("b")
        bus.emit("c")
        history = bus.get_history(limit=2)
        assert len(history) == 2

    def test_event_history_filtered(self):
        bus = EventBus()
        bus.emit("a")
        bus.emit("b")
        bus.emit("a")
        history = bus.get_history(event_type="a")
        assert len(history) == 2

    def test_subscriber_count(self):
        bus = EventBus()
        bus.subscribe("test", lambda e: None)
        bus.subscribe("test", lambda e: None)
        assert bus.subscriber_count("test") == 2

    def test_clear_history(self):
        bus = EventBus()
        bus.emit("a")
        bus.clear_history()
        assert len(bus.get_history()) == 0

    def test_clear_all(self):
        bus = EventBus()
        bus.subscribe("test", lambda e: None)
        bus.emit("test")
        bus.clear_all()
        assert bus.subscriber_count("test") == 0
        assert len(bus.get_history()) == 0

    def test_publish_returns_count(self):
        bus = EventBus()
        bus.subscribe("test", lambda e: None)
        count = bus.emit("test")
        assert count == 1

    def test_handler_error_doesnt_crash(self):
        bus = EventBus()
        def bad_handler(e):
            raise RuntimeError("oops")
        bus.subscribe("test", bad_handler)
        count = bus.emit("test")
        assert count == 0  # handler errored

    def test_event_to_dict(self):
        event = Event(event_type="test", data={"x": 1})
        d = event.to_dict()
        assert d["event_type"] == "test"
        assert d["data"]["x"] == 1


# ─────────────────────────────────────────────────────
# CronScheduler Tests
# ─────────────────────────────────────────────────────

class TestCronScheduler:
    def test_add_job(self):
        cron = CronScheduler()
        job = cron.add_job("j1", "Test Job", "handler", interval_seconds=60)
        assert isinstance(job, ScheduledJob)
        assert job.job_id == "j1"

    def test_get_job(self):
        cron = CronScheduler()
        cron.add_job("j1", "Test", "handler")
        job = cron.get_job("j1")
        assert job is not None

    def test_list_jobs(self):
        cron = CronScheduler()
        cron.add_job("j1", "A", "h1")
        cron.add_job("j2", "B", "h2")
        assert len(cron.list_jobs()) == 2

    def test_remove_job(self):
        cron = CronScheduler()
        cron.add_job("j1", "Test", "handler")
        assert cron.remove_job("j1") is True
        assert cron.get_job("j1") is None

    def test_enable_disable(self):
        cron = CronScheduler()
        cron.add_job("j1", "Test", "handler")
        cron.disable_job("j1")
        assert cron.get_job("j1").enabled is False
        cron.enable_job("j1")
        assert cron.get_job("j1").enabled is True

    def test_run_job(self):
        cron = CronScheduler()
        called = [False]
        cron.register_handler("my_handler", lambda: called.__setitem__(0, True))
        cron.add_job("j1", "Test", "my_handler")
        result = cron.run_job("j1")
        assert result is True
        assert called[0] is True
        assert cron.get_job("j1").run_count == 1

    def test_run_job_missing_handler(self):
        cron = CronScheduler()
        cron.add_job("j1", "Test", "nonexistent")
        result = cron.run_job("j1")
        assert result is False
        assert cron.get_job("j1").status == "failed"

    def test_run_job_nonexistent(self):
        cron = CronScheduler()
        assert cron.run_job("nonexistent") is False

    def test_tick_executes_due_jobs(self):
        cron = CronScheduler()
        called = [False]
        cron.register_handler("tick_handler", lambda: called.__setitem__(0, True))
        job = cron.add_job("j1", "Test", "tick_handler", interval_seconds=0)
        job.next_run = time.time() - 1  # Force it to be due
        executed = cron.tick()
        assert executed == 1
        assert called[0] is True

    def test_tick_skips_disabled(self):
        cron = CronScheduler()
        cron.register_handler("h", lambda: None)
        job = cron.add_job("j1", "Test", "h", interval_seconds=0)
        job.next_run = time.time() - 1
        job.enabled = False
        assert cron.tick() == 0

    def test_stats(self):
        cron = CronScheduler()
        cron.add_job("j1", "A", "h1")
        cron.add_job("j2", "B", "h2")
        stats = cron.get_stats()
        assert stats["total_jobs"] == 2
        assert stats["enabled_jobs"] == 2

    def test_to_dict(self):
        cron = CronScheduler()
        job = cron.add_job("j1", "Test", "handler")
        d = job.to_dict()
        assert "job_id" in d
        assert "status" in d

    def test_list_enabled_only(self):
        cron = CronScheduler()
        cron.add_job("j1", "A", "h")
        cron.add_job("j2", "B", "h")
        cron.disable_job("j2")
        enabled = cron.list_jobs(enabled_only=True)
        assert len(enabled) == 1


# ─────────────────────────────────────────────────────
# Integration Tests
# ─────────────────────────────────────────────────────

class TestSprint7DIntegration:
    def test_pipeline_with_events(self):
        # 1. Create event bus and subscribe
        bus = EventBus()
        events_received = []
        bus.subscribe("pipeline.started", lambda e: events_received.append(e))
        bus.subscribe("stage.completed", lambda e: events_received.append(e))

        # 2. Create and execute pipeline
        orch = PipelineOrchestrator()
        orch.register_stage("init", lambda ctx: bus.emit("stage.completed", {"stage": "init"}) or {"init": True})
        orch.register_stage("process", lambda ctx: {"processed": True})

        run = orch.create_run(["init", "process"], pipeline_id="event-pipeline")
        bus.emit("pipeline.started", {"pipeline_id": run.pipeline_id})
        run = orch.execute("event-pipeline")

        assert run.status == PipelineStatus.COMPLETED
        assert len(events_received) == 2

    def test_cron_with_pipeline(self):
        # 1. Set up cron
        cron = CronScheduler()
        orch = PipelineOrchestrator()
        orch.register_stage("fetch", lambda ctx: {"fetched": True})

        # 2. Register pipeline as cron handler
        def run_pipeline():
            run = orch.create_run(["fetch"], pipeline_id=f"cron-run-{int(time.time())}")
            orch.execute(run.pipeline_id)

        cron.register_handler("daily_fetch", run_pipeline)
        cron.add_job("daily", "Daily Fetch", "daily_fetch", interval_seconds=3600)

        # 3. Manually trigger
        result = cron.run_job("daily")
        assert result is True
        assert cron.get_job("daily").run_count == 1
