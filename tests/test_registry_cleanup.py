# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Juulsen
"""Registry cleanup disables orphaned entities instead of deleting them."""

from __future__ import annotations

import sys
import types
import unittest
from dataclasses import dataclass
from pathlib import Path

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "nilan_cts602"
pkg = types.ModuleType("nilan_cts602")
pkg.__path__ = [str(COMPONENT)]
pkg.__package__ = "nilan_cts602"
sys.modules.setdefault("nilan_cts602", pkg)

from nilan_cts602.plant import normalize_plant
from nilan_cts602.registry_cleanup import (
    async_cleanup_registry,
    created_keys,
    known_keys,
    unique_id_prefixes,
)

BASE = "modbus_tcp:10.0.0.30:502:10"


@dataclass
class _Row:
    entity_id: str
    unique_id: str
    disabled_by: object = None


class _Registry:
    def __init__(self) -> None:
        self.updates: list[tuple[str, object]] = []

    def async_update_entity(self, entity_id, *, disabled_by) -> None:
        self.updates.append((entity_id, disabled_by))


class _Entry:
    unique_id = BASE
    entry_id = "abc123"


def _row(key: str, domain: str = "sensor", disabled_by=None) -> _Row:
    return _Row(f"{domain}.loft_nilan_comfort_300lr_{key}", f"{BASE}_{key}", disabled_by)


MICHAEL = normalize_plant(
    {
        "preheater": False,
        "reheater": "none",
        "co2": False,
        "t10": False,
        "options_board": False,
        "experimental": True,
        "room_source": "entity",
    }
)


class RegistryCleanupTests(unittest.TestCase):
    def test_reported_orphans_are_not_created_for_michaels_plant(self) -> None:
        created = created_keys(9, MICHAEL)
        for key in (
            "preheater",
            "reheater",
            "circulation_pump",
            "frost_thermostat",
            "reheater_capacity",
            "ctrl_supply_max_summer",
            "ctrl_supply_max_winter",
            "user_function_2_type",
        ):
            self.assertIn(key, known_keys())
            self.assertNotIn(key, created)
        for key in ("supply_max_summer", "supply_max_winter", "t2_inlet", "bypass"):
            self.assertIn(key, created)

    def test_orphans_are_disabled_by_integration(self) -> None:
        rows = [
            _row("preheater", "binary_sensor"),
            _row("reheater", "binary_sensor"),
            _row("circulation_pump", "binary_sensor"),
            _row("frost_thermostat", "binary_sensor"),
            _row("reheater_capacity"),
            _row("ctrl_supply_max_summer", "number"),
            _row("ctrl_supply_max_winter", "number"),
            _row("user_function_2_type"),
            _row("t8_outdoor"),
            _row("supply_max_summer"),
        ]
        registry = _Registry()
        result = async_cleanup_registry(registry, rows, entry=_Entry(), protocol=9, plant=MICHAEL)
        self.assertEqual(len(result.disabled), 8)
        self.assertNotIn("sensor.loft_nilan_comfort_300lr_t8_outdoor", result.disabled)
        self.assertNotIn("sensor.loft_nilan_comfort_300lr_supply_max_summer", result.disabled)
        self.assertTrue(all(disabled_by == "integration" for _, disabled_by in registry.updates))
        self.assertEqual(result.reenabled, [])

    def test_underscore_keys_are_matched_exactly(self) -> None:
        # "reheater" is a prefix of "reheater_capacity"; neither is split on "_".
        rows = [_row("reheater_capacity"), _row("reheater", "binary_sensor")]
        disable, reenable = __import__(
            "nilan_cts602.registry_cleanup", fromlist=["plan_registry_changes"]
        ).plan_registry_changes(rows, prefixes=unique_id_prefixes(_Entry()), protocol=9, plant=MICHAEL)
        self.assertEqual({item.unique_id for item in disable}, {f"{BASE}_reheater_capacity", f"{BASE}_reheater"})
        self.assertEqual(reenable, [])

    def test_foreign_unique_ids_are_ignored(self) -> None:
        rows = [
            _Row("sensor.other", "other-entry_preheater"),
            _Row("sensor.unknown_key", f"{BASE}_not_a_nilan_key"),
        ]
        registry = _Registry()
        result = async_cleanup_registry(registry, rows, entry=_Entry(), protocol=9, plant=MICHAEL)
        self.assertEqual(result.disabled, [])
        self.assertEqual(registry.updates, [])

    def test_entry_id_base_is_also_accepted(self) -> None:
        rows = [_Row("binary_sensor.x_preheater", "abc123_preheater")]
        registry = _Registry()
        result = async_cleanup_registry(registry, rows, entry=_Entry(), protocol=9, plant=MICHAEL)
        self.assertEqual(result.disabled, ["binary_sensor.x_preheater"])

    def test_reenable_when_plant_includes_entity_again(self) -> None:
        fitted = normalize_plant({**MICHAEL, "reheater": "electric", "reheater_electric": True})
        rows = [
            _row("reheater", "binary_sensor", "integration"),
            _row("frost_thermostat", "binary_sensor", "integration"),
            _row("ctrl_supply_max_summer", "number", "user"),
        ]
        registry = _Registry()
        result = async_cleanup_registry(registry, rows, entry=_Entry(), protocol=9, plant=fitted)
        self.assertEqual(
            sorted(result.reenabled),
            [
                "binary_sensor.loft_nilan_comfort_300lr_frost_thermostat",
                "binary_sensor.loft_nilan_comfort_300lr_reheater",
            ],
        )
        # A row the user disabled stays disabled.
        self.assertNotIn("number.loft_nilan_comfort_300lr_ctrl_supply_max_summer", result.reenabled)

    def test_default_disabled_optional_sensor_is_not_reenabled(self) -> None:
        # T2 is always created; Home Assistant disables it by default when the
        # probe was not seen. Cleanup must leave that alone.
        rows = [_row("t2_inlet", disabled_by="integration"), _row("t9_heater", disabled_by="integration")]
        registry = _Registry()
        result = async_cleanup_registry(registry, rows, entry=_Entry(), protocol=9, plant=MICHAEL)
        self.assertEqual(result.reenabled, [])
        self.assertEqual(registry.updates, [])

    def test_unknown_protocol_changes_nothing(self) -> None:
        rows = [_row("ctrl_temperature", "number"), _row("preheater", "binary_sensor")]
        registry = _Registry()
        result = async_cleanup_registry(registry, rows, entry=_Entry(), protocol=0, plant=MICHAEL)
        self.assertEqual(registry.updates, [])
        self.assertEqual(result.disabled, [])

    def test_already_disabled_orphan_is_left_alone(self) -> None:
        rows = [_row("preheater", "binary_sensor", "integration")]
        registry = _Registry()
        result = async_cleanup_registry(registry, rows, entry=_Entry(), protocol=9, plant=MICHAEL)
        self.assertEqual(registry.updates, [])
        self.assertEqual(result.disabled, [])


if __name__ == "__main__":
    unittest.main()
