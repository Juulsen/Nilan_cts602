# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Juulsen
"""Controller clock through the real sensor entity.

Home Assistant stores a timestamp sensor state in UTC. A controller wall
clock of 20:12 in Europe/Copenhagen must become 19:12Z, not 20:12Z.
``dt_util.get_default_time_zone()`` is lru-cached and can stay UTC while
``dt_util.now()`` and ``hass.config.time_zone`` are already Copenhagen.
"""

from __future__ import annotations

import sys
import types
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "nilan_cts602"
if str(ROOT / "custom_components") not in sys.path:
    sys.path.insert(0, str(ROOT / "custom_components"))

pkg = sys.modules.get("nilan_cts602")
if pkg is None:
    pkg = types.ModuleType("nilan_cts602")
    pkg.__path__ = [str(COMPONENT)]
    pkg.__package__ = "nilan_cts602"
    sys.modules["nilan_cts602"] = pkg


def _ensure(name: str) -> types.ModuleType:
    module = sys.modules.get(name)
    if module is None:
        module = types.ModuleType(name)
        sys.modules[name] = module
    return module


CPH = ZoneInfo("Europe/Copenhagen")


def _install_stubs() -> None:
    ha = _ensure("homeassistant")
    const = _ensure("homeassistant.const")
    ha.const = const
    const.PERCENTAGE = "%"
    const.CONCENTRATION_PARTS_PER_MILLION = "ppm"
    const.UnitOfTemperature = types.SimpleNamespace(CELSIUS="°C")
    const.UnitOfTime = types.SimpleNamespace(DAYS="d", MINUTES="min")
    const.UnitOfRatio = types.SimpleNamespace(PARTS_PER_MILLION="ppm")
    if not hasattr(const, "Platform"):

        class _Platform:
            SENSOR = "sensor"
            BINARY_SENSOR = "binary_sensor"
            NUMBER = "number"
            SELECT = "select"
            BUTTON = "button"

        const.Platform = _Platform

    components = _ensure("homeassistant.components")
    components.__path__ = []
    ha.components = components
    sensor_mod = _ensure("homeassistant.components.sensor")
    components.sensor = sensor_mod

    class _DeviceClass:
        TEMPERATURE = "temperature"
        HUMIDITY = "humidity"
        CO2 = "co2"
        ENUM = "enum"
        TIMESTAMP = "timestamp"

    class _StateClass:
        MEASUREMENT = "measurement"

    class _SensorEntity:
        pass

    sensor_mod.SensorDeviceClass = _DeviceClass
    sensor_mod.SensorStateClass = _StateClass
    sensor_mod.SensorEntity = _SensorEntity

    core = _ensure("homeassistant.core")
    ha.core = core
    core.HomeAssistant = object
    core.callback = lambda fn: fn

    helpers = _ensure("homeassistant.helpers")
    helpers.__path__ = []
    ha.helpers = helpers
    entity = _ensure("homeassistant.helpers.entity")
    helpers.entity = entity

    class _Category:
        DIAGNOSTIC = "diagnostic"
        CONFIG = "config"

    entity.EntityCategory = _Category

    event = _ensure("homeassistant.helpers.event")
    helpers.event = event
    event.async_track_state_change_event = lambda *args, **kwargs: None

    device_registry = _ensure("homeassistant.helpers.device_registry")
    helpers.device_registry = device_registry
    device_registry.DeviceInfo = dict

    coordinator_mod = _ensure("homeassistant.helpers.update_coordinator")
    helpers.update_coordinator = coordinator_mod

    class DataUpdateCoordinator:
        def __init__(self, hass, logger, *, config_entry, name, update_interval, always_update=True) -> None:
            self.hass = hass
            self.data = None

        def __class_getitem__(cls, item):
            return cls

    class UpdateFailed(Exception):
        pass

    class CoordinatorEntity:
        def __init__(self, coordinator) -> None:
            self.coordinator = coordinator

        def __class_getitem__(cls, item):
            return cls

        @property
        def unique_id(self):
            return getattr(self, "_attr_unique_id", None)

    coordinator_mod.DataUpdateCoordinator = DataUpdateCoordinator
    coordinator_mod.UpdateFailed = UpdateFailed
    coordinator_mod.CoordinatorEntity = CoordinatorEntity

    exceptions = _ensure("homeassistant.exceptions")
    ha.exceptions = exceptions

    class HomeAssistantError(Exception):
        pass

    exceptions.HomeAssistantError = HomeAssistantError

    dt = _ensure("homeassistant.util.dt")
    util = _ensure("homeassistant.util")
    util.__path__ = []
    ha.util = util
    util.dt = dt
    dt.UTC = UTC
    # The bug: this stays UTC even after the configured zone is Copenhagen.
    dt.get_default_time_zone = lambda: UTC
    dt.get_time_zone = lambda name: ZoneInfo(name)
    dt.now = lambda: datetime(2026, 12, 8, 19, 8, 47, tzinfo=CPH)


_install_stubs()

from nilan_cts602.catalog import ENTITIES
from nilan_cts602.coordinator import NilanDataUpdateCoordinator, configured_clock_zone
from nilan_cts602.decode import BypassState
from nilan_cts602.sensor import NilanSensor


def _ha_timestamp_state(value: datetime) -> str:
    """What SensorEntity.state stores for device class timestamp."""

    if value.tzinfo is None:
        raise AssertionError(f"naive timestamp {value}")
    if value.tzinfo != UTC:
        value = value.astimezone(UTC)
    return value.isoformat(timespec="seconds")


class _Config:
    time_zone = "Europe/Copenhagen"


class _Hass:
    config = _Config()


class _Entry:
    entry_id = "abc123"
    unique_id = "modbus_tcp:10.0.0.30:502:10"
    data = {"protocol_version": 9}
    options = {"plant": {}}


class ControllerTimeSensorTests(unittest.TestCase):
    def _sensor_for(self, key: str, snapshot: dict) -> NilanSensor:
        spec = next(item for item in ENTITIES if item.key == key)
        coordinator = types.SimpleNamespace(
            data=snapshot,
            last_update_success=True,
            hass=_Hass(),
        )
        return NilanSensor(coordinator, _Entry(), spec)

    def test_native_value_restamps_utc_labeled_wall_clock(self) -> None:
        """Live 0.6.3: state digits were local time with +00:00.

        now() was +01:00 and get_default_time_zone() stays UTC. The sensor
        must label the digits with hass.config.time_zone anyway.
        """

        from homeassistant.util import dt as dt_util

        dt_util.now = lambda: datetime(2026, 12, 8, 20, 38, 46, tzinfo=UTC)
        dt_util.get_default_time_zone = lambda: UTC
        self.assertEqual(str(_Hass().config.time_zone), "Europe/Copenhagen")

        snapshot = {
            "points": {
                "controller_time": {
                    "value": "2026-12-08T20:39:03+00:00",
                    "available": True,
                    "attributes": {},
                }
            }
        }
        sensor = self._sensor_for("controller_time", snapshot)
        self.assertEqual(sensor.unique_id, "modbus_tcp:10.0.0.30:502:10_controller_time")
        native = sensor.native_value
        self.assertEqual(native.isoformat(timespec="seconds"), "2026-12-08T20:39:03+01:00")
        self.assertEqual(_ha_timestamp_state(native), "2026-12-08T19:39:03+00:00")

        naive = {
            "points": {
                "controller_time": {
                    "value": "2026-12-08T20:39:03",
                    "available": True,
                    "attributes": {},
                }
            }
        }
        native_naive = self._sensor_for("controller_time", naive).native_value
        self.assertEqual(native_naive.isoformat(timespec="seconds"), "2026-12-08T20:39:03+01:00")
        self.assertEqual(_ha_timestamp_state(native_naive), "2026-12-08T19:39:03+00:00")

    def test_snapshot_then_native_value_uses_configured_zone(self) -> None:
        from homeassistant.util import dt as dt_util

        dt_util.now = lambda: datetime(2026, 12, 8, 20, 38, 46, tzinfo=UTC)
        dt_util.get_default_time_zone = lambda: UTC
        self.assertIs(configured_clock_zone(_Hass()).key, "Europe/Copenhagen")

        coordinator = NilanDataUpdateCoordinator.__new__(NilanDataUpdateCoordinator)
        coordinator.hass = _Hass()
        coordinator.entry = _Entry()
        coordinator._inputs = {}
        coordinator._holdings = {300: 3, 301: 39, 302: 20, 303: 8, 304: 12, 305: 26}
        coordinator._bypass = BypassState()
        coordinator._clock_logged = False
        snapshot = coordinator._snapshot(9)

        sensor = self._sensor_for("controller_time", snapshot)
        self.assertEqual(sensor.unique_id, "modbus_tcp:10.0.0.30:502:10_controller_time")
        native = sensor.native_value
        self.assertEqual(native.isoformat(timespec="seconds"), "2026-12-08T20:39:03+01:00")
        self.assertEqual(native.utcoffset(), timedelta(hours=1))
        self.assertEqual(_ha_timestamp_state(native), "2026-12-08T19:39:03+00:00")

    def test_unused_t2_is_unavailable_without_a_hidden_attribute(self) -> None:
        coordinator = NilanDataUpdateCoordinator.__new__(NilanDataUpdateCoordinator)
        coordinator.hass = _Hass()
        coordinator.entry = _Entry()
        coordinator._inputs = {202: 0, 207: 2150, 208: 450}
        coordinator._holdings = {}
        coordinator._bypass = BypassState()
        coordinator._clock_logged = False
        snapshot = coordinator._snapshot(9)
        sensor = self._sensor_for("t2_inlet", snapshot)
        self.assertFalse(sensor.available)
        self.assertNotIn("unavailable_reason", sensor.extra_state_attributes)
        self.assertEqual(sensor.native_value, 0.0)

    def test_readback_mismatch_is_a_home_assistant_error(self) -> None:
        import asyncio

        from homeassistant.exceptions import HomeAssistantError

        from nilan_cts602.entity import write_setting
        from nilan_cts602.writes import ReadbackMismatch

        async def async_write_setting(key, value, actor=None):
            del key, value, actor
            raise ReadbackMismatch([23, 5, 6, 9, 12, 26], [41, 5, 6, 9, 12, 2026])

        entity = types.SimpleNamespace(
            spec=types.SimpleNamespace(key="ctrl_sync_clock"),
            coordinator=types.SimpleNamespace(async_write_setting=async_write_setting),
            hass=None,
            _context=None,
        )
        with self.assertRaises(HomeAssistantError) as caught:
            asyncio.run(write_setting(entity, [1, 2, 3, 4, 5, 6]))
        text = str(caught.exception)
        self.assertIn("2026", text)
        self.assertIn("26", text)


if __name__ == "__main__":
    unittest.main()
