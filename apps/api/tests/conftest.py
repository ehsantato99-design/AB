"""Shared fixtures for the generated API tests."""

from collections.abc import Iterator
from typing import Any

import opentelemetry.metrics as otel_metrics
import pytest
from api.routers.api.internal.health import draining
from env.telemetry import env as telemetry_env
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics._internal.instrument import Counter, Histogram, UpDownCounter
from opentelemetry.sdk.metrics.export import AggregationTemporality, InMemoryMetricReader

telemetry_env.telemetry_enabled = False


class MetricReader:
    """The counts one ``InMemoryMetricReader`` has collected, read as named totals."""

    def __init__(self, reader: InMemoryMetricReader) -> None:
        self._reader = reader

    def total(self, name: str, attrs: dict[str, Any] | None = None) -> int:
        data = self._reader.get_metrics_data()
        total = 0
        for resource_metric in data.resource_metrics if data else []:
            for scope_metric in resource_metric.scope_metrics:
                for metric in scope_metric.metrics:
                    if metric.name != name:
                        continue
                    for point in metric.data.data_points:
                        if attrs and not all(point.attributes.get(key) == value for key, value in attrs.items()):
                            continue
                        if hasattr(point, "count"):
                            total += point.count
                        else:
                            total += point.sum
        return int(total)


# OpenTelemetry allows one `set_meter_provider` per process, so the provider is installed at
# collection time, before any test instruments a client or builds an app: every meter binds to it.
# Delta temporality makes each `get_metrics_data` read report only what was recorded since the last
# read, so a test's totals are its own requests, and the setup read drops everything earlier.
_READER: InMemoryMetricReader | None = None


def _install_reader() -> InMemoryMetricReader:
    global _READER
    if _READER is None:
        _READER = InMemoryMetricReader(
            preferred_temporality={
                Counter: AggregationTemporality.DELTA,
                Histogram: AggregationTemporality.DELTA,
                UpDownCounter: AggregationTemporality.CUMULATIVE,
            }
        )
        otel_metrics.set_meter_provider(MeterProvider(metric_readers=[_READER]))
    return _READER


_install_reader()


@pytest.fixture
def metric_reader() -> Iterator[MetricReader]:
    """The process meter provider's collected totals, reset to this test's window.

    ``configure_metrics`` leaves an already-installed provider alone, so the app's own exporter
    never replaces this one, and nothing is sent anywhere.
    """
    reader = _install_reader()
    reader.get_metrics_data()
    yield MetricReader(reader)


def build_app(
    *,
    hooks: FastAPIHooks | None = None,
    routers: str = "api.routers",
    prefix: str = "",
) -> FastAPI:
    # Importing api.main constructs its module-level app, so do it only after telemetry is disabled.
    from api.main import create_app

    app = create_app(hooks=hooks if hooks is not None else FastAPIHooks.empty())
    if routers != "api.routers" or prefix:
        from mistralai_capabilities.fastapi.routing import create_api_router

        app.router.routes.clear()
        app.include_router(create_api_router(routers, prefix=prefix))
    app.dependency_overrides[draining] = lambda: False
    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(build_app())
