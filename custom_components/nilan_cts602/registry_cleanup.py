# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Juulsen
"""Disable registry entities the current plant or protocol no longer creates.

When a plant option such as the reheater or the option board is switched off,
the platforms stop adding the entities gated by ``when=``. Home Assistant keeps
their registry rows and shows them as restored and unavailable. This module
disables those rows with ``disabled_by = integration`` instead of deleting
them, so names, areas and history stay. A row that is disabled by the
integration and belongs to an entity a plant option or the protocol can hide
is enabled again when the plant includes it again.

No Home Assistant imports: the caller passes the registry.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from .catalog import ENTITIES, iter_entities
from .settings import SETTINGS, iter_settings

_LOGGER = logging.getLogger(__name__)

# RegistryEntryDisabler.INTEGRATION is the string "integration".
DISABLED_BY_INTEGRATION = "integration"


@dataclass(slots=True)
class CleanupResult:
    """Registry changes made for one config entry."""

    disabled: list[str] = field(default_factory=list)
    reenabled: list[str] = field(default_factory=list)


def _button_created(spec) -> bool:
    """button.py only adds buttons with a fixed value or a multi-register write."""

    return spec.kind == "button" and (spec.fixed_raw is not None or spec.count > 1)


def known_keys() -> set[str]:
    """Every entity key this integration can register."""

    return {spec.key for spec in ENTITIES} | {spec.key for spec in SETTINGS}


def created_keys(protocol: int, plant: dict) -> set[str]:
    """Keys the platforms add for this protocol and plant."""

    keys = {spec.key for spec in iter_entities(protocol, plant)}
    for spec in iter_settings(plant, protocol=protocol):
        if spec.kind == "button" and not _button_created(spec):
            continue
        keys.add(spec.key)
    return keys


def conditional_keys() -> set[str]:
    """Keys that a plant option or the protocol can hide.

    Catalog entities with ``when != "always"`` and every writable setting
    (settings exist only on protocol 9, and some are gated by plant options or
    the experimental flag). Always-created entities such as T2/T9/T10 are not
    included, so their default-disabled state is never changed here.
    """

    keys = {spec.key for spec in ENTITIES if spec.when != "always"}
    keys.update(spec.key for spec in SETTINGS if spec.kind != "button" or _button_created(spec))
    return keys


def unique_id_prefixes(entry) -> tuple[str, ...]:
    """Prefixes of unique IDs this entry registers.

    Entities use ``f"{entry.unique_id or entry.entry_id}_{key}"``. Both bases
    are accepted in case the entry unique ID was added after entities existed.
    """

    bases = [entry.unique_id or entry.entry_id, entry.entry_id]
    return tuple(dict.fromkeys(f"{base}_" for base in bases if base))


def plan_registry_changes(
    entries,
    *,
    prefixes: tuple[str, ...],
    protocol: int,
    plant: dict,
) -> tuple[list, list]:
    """Return (to_disable, to_reenable) registry entries.

    Only unique IDs that are one of ``prefixes`` followed by a known key are
    considered. The key is matched against the known key list, not split on
    ``_``, because keys such as ``ctrl_supply_max_summer`` contain underscores.
    """

    known = known_keys()
    created = created_keys(protocol, plant)
    conditional = conditional_keys()
    disable: list = []
    reenable: list = []
    for item in entries:
        key = _key_from_unique_id(item.unique_id or "", prefixes, known)
        if key is None:
            continue
        disabled_by = item.disabled_by
        if key not in created:
            if disabled_by is None:
                disable.append(item)
            continue
        # Re-enable only rows that are disabled *because* a plant option or the
        # protocol hid them. Always-created entities are never touched, so an
        # optional sensor that Home Assistant disabled by default (T2/T9/T10
        # without a probe) keeps its disabled state.
        if _disabled_by_integration(disabled_by) and key in conditional:
            reenable.append(item)
    return disable, reenable


def _key_from_unique_id(unique: str, prefixes: tuple[str, ...], known: set[str]) -> str | None:
    for prefix in prefixes:
        if unique.startswith(prefix):
            key = unique[len(prefix):]
            if key in known:
                return key
    return None


def _disabled_by_integration(disabled_by) -> bool:
    if disabled_by is None:
        return False
    value = getattr(disabled_by, "value", disabled_by)
    return str(value) == DISABLED_BY_INTEGRATION


def async_cleanup_registry(
    registry,
    entries,
    *,
    entry,
    protocol: int,
    plant: dict,
    integration_disabler=DISABLED_BY_INTEGRATION,
) -> CleanupResult:
    """Disable orphaned rows and re-enable rows that became valid again."""

    disable, reenable = plan_registry_changes(
        entries,
        prefixes=unique_id_prefixes(entry),
        protocol=protocol,
        plant=plant,
    )
    result = CleanupResult()
    if protocol <= 0:
        # Unknown protocol: settings are hidden for anything but protocol 9,
        # so do not treat them as orphans.
        return result
    for item in disable:
        registry.async_update_entity(item.entity_id, disabled_by=integration_disabler)
        result.disabled.append(item.entity_id)
    for item in reenable:
        registry.async_update_entity(item.entity_id, disabled_by=None)
        result.reenabled.append(item.entity_id)
    if result.disabled:
        _LOGGER.info(
            "Disabled %s Nilan entities that the current plant no longer uses: %s",
            len(result.disabled),
            ", ".join(result.disabled),
        )
    if result.reenabled:
        _LOGGER.info(
            "Re-enabled %s Nilan entities that the current plant uses again: %s",
            len(result.reenabled),
            ", ".join(result.reenabled),
        )
    return result
