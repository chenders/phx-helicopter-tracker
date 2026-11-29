"""Isolated endpoint regressions, no database/provider/developer config access."""

import ast
import asyncio
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import SimpleNamespace, ModuleType
from unittest.mock import Mock
from typing import Any

import pytest
from fastapi import Query, Depends, HTTPException, APIRouter, FastAPI
from sqlalchemy import desc

ROOT = Path(__file__).resolve().parents[2]


def load_endpoint(name, with_route=False) -> tuple[Any, dict[str, Any]]:
    # Compile only endpoint functions; use real response schema, no app startup.
    schema = {}
    exec(
        compile(
            (ROOT / "backend/app/schemas/tracking.py").read_text(),
            "tracking.py",
            "exec",
        ),
        schema,
    )
    tree = ast.parse((ROOT / "backend/app/api/endpoints/live_database.py").read_text())
    node = next(
        n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == name
    )
    if not with_route:
        node.decorator_list = []
    env: dict[str, Any] = dict(
        schema,
        Session=object,
        Query=Query,
        Depends=Depends,
        get_db=lambda: None,
        desc=desc,
        logger=Mock(),
        timezone=timezone,
        timedelta=timedelta,
        HTTPException=HTTPException,
        router=APIRouter(),
    )
    exec(
        compile(ast.Module(body=[node], type_ignores=[]), "live_database.py", "exec"),
        env,
    )
    return env[name], env


def test_force_update_openapi_declares_unavailable():
    _, env = load_endpoint("force_api_update", with_route=True)
    app = FastAPI()
    app.include_router(env["router"])
    responses = app.openapi()["paths"]["/force-api-update"]["post"]["responses"]
    assert "200" not in responses
    assert "503" in responses
    assert "no API request" in responses["503"]["description"]


def test_database_tracking_response_contract_and_active_filter():
    endpoint, env = load_endpoint("get_live_tracking_from_database")
    # Mocks supply scalar instance attributes and class query expressions.
    from sqlalchemy import column

    env.update(
        FlightPosition=SimpleNamespace(
            aircraft_id=column("aircraft_id"),
            flight_log_id=column("flight_log_id"),
            timestamp=column("timestamp"),
        ),
        Aircraft=SimpleNamespace(id=column("id"), is_phoenix_pd=column("pd")),
        FlightLog=SimpleNamespace(id=column("id")),
    )
    now = datetime.now(timezone.utc)
    position = SimpleNamespace(
        timestamp=now,
        latitude=1.0,
        longitude=2.0,
        altitude_feet=None,
        ground_speed_knots=None,
        track_degrees=None,
        vertical_rate=None,
        is_hovering=None,
        is_circling=False,
        neighborhood=None,
        altitude_privacy_concern=None,
    )
    aircraft = SimpleNamespace(
        registration="NTEST", icao_code="000001", id=1, is_phoenix_pd=True
    )
    flight = SimpleNamespace(
        id=2,
        callsign="TEST-CALL",
        surveillance_likelihood=None,
        flight_duration_minutes=None,
        pattern_notes=None,
    )
    query = Mock()
    query.join.return_value = query
    query.filter.return_value = query
    query.order_by.return_value = query
    query.all.return_value = [(position, aircraft, flight)]
    db = Mock(query=Mock(return_value=query))

    def call(active):
        return asyncio.run(
            endpoint(
                db=db,
                phoenix_pd_only=True,
                active_only=active,
                min_altitude=None,
                max_altitude=None,
                minutes_back=15,
            )
        )

    result = call(True)[0]
    assert result.icao_code == "000001"
    assert result.callsign == "TEST-CALL"
    assert result.timestamp == now
    assert result.raw_data["aircraft_id"] == 1
    assert result.raw_data["flight_log_id"] == 2
    assert result.raw_data["is_active"] is True
    position.timestamp = now - timedelta(minutes=11)
    assert call(True) == []
    assert call(False)[0].raw_data["is_active"] is False


@pytest.mark.parametrize("registration", ["NTEST", None])
def test_force_update_fails_closed_without_provider_calls(monkeypatch, registration):
    endpoint, _ = load_endpoint("force_api_update")
    api = Mock(
        get_phoenix_pd_live=Mock(
            return_value=[
                SimpleNamespace(aircraft_registration="NTEST"),
                SimpleNamespace(aircraft_registration="NOTHER"),
            ]
        )
    )
    limiter = Mock(can_make_request=Mock(return_value=(True, "ok")))
    for name, attr, value in [
        ("app.services.fr24_official_api", "fr24_official_api", api),
        ("app.services.fr24_rate_limiter", "fr24_rate_limiter", limiter),
    ]:
        module = ModuleType(name)
        setattr(module, attr, value)
        monkeypatch.setitem(__import__("sys").modules, name, module)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(endpoint(db=Mock(), registration=registration))
    assert caught.value.status_code == 503
    assert "No API request was made" in caught.value.detail
    api.get_phoenix_pd_live.assert_not_called()
    api.get_aircraft_positions.assert_not_called()
    limiter.can_make_request.assert_not_called()
