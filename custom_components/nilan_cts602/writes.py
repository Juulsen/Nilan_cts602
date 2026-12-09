# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Juulsen
"""Allowlist for CTS602 writes.

Version 0.5.0 writes function code 16. Function code 06 is not used.
Forbidden addresses stay forbidden even when writes are enabled, so a caller
cannot factory-reset the controller or drive the fan relays.
"""

from __future__ import annotations

from datetime import datetime

# Relay and analog outputs. Fan speeds are read from 200/201, never written.
_OUTPUT_ADDRESSES = frozenset(range(100, 206))

# Bus address, model type, service mode, service capacity, factory preset,
# virtual keypress. Holding 1007 = 1 is a factory reset.
NEVER_WRITE_ADDRESSES = _OUTPUT_ADDRESSES | frozenset({0, 1000, 1005, 1006, 1007, 2000})

WEEK_PROGRAM_ADDRESS = 500
WEEK_PROGRAM_ERASE = 4
MODE_SET_ADDRESS = 1002
MODE_SERVICE = 4
ALARM_RESET_ADDRESS = 400
CLOCK_ADDRESS = 300

WRITES_ENABLED = True
PROTOCOL_WRITES = 9


class WriteRejected(Exception):
    """A write must not reach the bus."""


class ForbiddenWrite(WriteRejected):
    """The address or value is permanently excluded."""


class WriteDisabled(WriteRejected):
    """Writes are switched off."""


class RangeError(WriteRejected):
    """The value is outside the allowlisted range or step."""


class DependencyError(WriteRejected):
    """The value breaks a relation the controller expects."""


class ReadbackMismatch(WriteRejected):
    """The controller stored a different word than the one requested."""

    def __init__(self, asked: list[int], stored: list[int]) -> None:
        self.asked = list(asked)
        self.stored = list(stored)
        super().__init__(
            f"Anlægget gemte ikke værdien. Tilbage læst {list(stored)}, skrevet {list(asked)}."
        )


def _settings():
    from .settings import SETTINGS

    return SETTINGS


def _raw_accepted(spec, word: int) -> bool:
    from .settings import decode_raw

    if spec.kind == "button" and spec.key == "ctrl_reset_alarm":
        return 101 <= word <= 199
    if spec.kind == "button":
        return spec.fixed_raw == word
    if spec.kind == "select":
        return any(choice.raw == word for choice in spec.choices)
    if spec.minimum is None or spec.maximum is None or spec.step is None:
        return False
    decoded = decode_raw(spec, word)
    if not isinstance(decoded, (int, float)):
        return False
    if decoded < spec.minimum - 1e-6 or decoded > spec.maximum + 1e-6:
        return False
    steps = (float(decoded) - spec.minimum) / spec.step
    if abs(steps - round(steps)) > 0.02:
        return False
    return True


def assert_write_allowed(
    address: int,
    values: list[int],
    *,
    experimental_enabled: bool = False,
    protocol: int = PROTOCOL_WRITES,
) -> None:
    """Reject anything outside the protocol 9 allowlist."""

    if address < 0 or address > 0xFFFF:
        raise ForbiddenWrite(f"Address {address} is outside the Modbus range")
    if not values:
        raise ForbiddenWrite("Refusing an empty write")

    clock = address == CLOCK_ADDRESS and len(values) == 6
    if not clock and len(values) != 1:
        raise ForbiddenWrite("CTS602 writes must be FC16 with count 1")

    spanned = range(address, address + len(values))
    if any(item in NEVER_WRITE_ADDRESSES for item in spanned):
        raise ForbiddenWrite(f"Address {address} is never written")

    if not WRITES_ENABLED:
        raise WriteDisabled("Modbus writes are disabled")
    if int(protocol) != PROTOCOL_WRITES:
        raise WriteRejected("Skrivning er kun tilladt på Modbus-protokol 9")

    if clock:
        second, minute, hour, day, month, year = [int(item) & 0xFFFF for item in values]
        if not (0 <= second <= 59 and 0 <= minute <= 59 and 0 <= hour <= 23):
            raise RangeError("Klokkeslættet er ugyldigt")
        if not (1 <= day <= 31 and 1 <= month <= 12 and 0 <= year <= 99):
            raise RangeError("Datoen er ugyldig")
        return

    value = int(values[0]) & 0xFFFF
    if address == WEEK_PROGRAM_ADDRESS and value == WEEK_PROGRAM_ERASE:
        raise ForbiddenWrite("Week program value 4 erases the program")
    if address == MODE_SET_ADDRESS and value == MODE_SERVICE:
        raise ForbiddenWrite("Operation mode 4 is service mode")
    if address == MODE_SET_ADDRESS and value == 0:
        raise ForbiddenWrite("Operation mode 0 is hidden")
    if address == ALARM_RESET_ADDRESS and 1 <= value <= 99:
        raise ForbiddenWrite("Alarm reset values 1..99 are reserved")

    matches = [item for item in _settings() if item.address == address or (clock and item.address == CLOCK_ADDRESS)]
    if not matches:
        raise ForbiddenWrite(f"Address {address} is not on the write allowlist")
    if all(item.experimental for item in matches) and not experimental_enabled:
        raise WriteRejected("Eksperimentelle registre er slået fra")
    if not any(_raw_accepted(item, value) for item in matches):
        raise RangeError(f"Value {value} is outside the allowlist for address {address}")


def _clock_year(value: int) -> int:
    """Year as 2000–2099. The controller reads 2026 after a write of 26."""

    year = int(value) & 0xFFFF
    if year >= 2000:
        return year
    return 2000 + (year % 100)


def clock_datetime(words: list[int]) -> datetime:
    """Naive datetime from second, minute, hour, day, month, year."""

    second, minute, hour, day, month, year = [int(item) & 0xFFFF for item in words]
    return datetime(_clock_year(year), month, day, hour, minute, second)


def verify_readback(
    asked: list[int],
    stored: list[int],
    *,
    tolerance_seconds: float = 0,
) -> None:
    """Raise when the controller did not keep the requested words.

    A six-word write is the clock. The year may come back as four digits,
    and the seconds register is a running counter, so the read-back may be
    a few seconds later than the words just written.
    """

    asked_words = [int(item) & 0xFFFF for item in asked]
    stored_words = [int(item) & 0xFFFF for item in stored]
    if len(asked_words) == 6 and len(stored_words) == 6:
        try:
            asked_at = clock_datetime(asked_words)
            stored_at = clock_datetime(stored_words)
        except ValueError as err:
            raise ReadbackMismatch(asked_words, stored_words) from err
        # One second of slack behind the written instant, then the time
        # spent on the wire plus a few seconds of the live seconds counter.
        limit = max(0.0, float(tolerance_seconds)) + 4.0
        delta = (stored_at - asked_at).total_seconds()
        if -1.0 <= delta <= limit:
            return
        raise ReadbackMismatch(asked_words, stored_words)
    if asked_words != stored_words:
        raise ReadbackMismatch(asked_words, stored_words)


async def clock_words_just_before_write() -> list[int]:
    """Six clock words sampled at the next whole second.

    Call this only after the gateway lock is held, immediately before the
    FC16. The button used to sample ``now()`` first and then wait for the
    poll to release the bus. On this gateway that wait is long enough for
    the frozen seconds to be tens of seconds behind the wall clock. The
    CTS602 seconds register then keeps that stale second: a sync that
    captured second 23 and reached the wire around second 41 left the
    controller about 25 seconds slow. The year is written as two digits.
    A later read returns the same year as four digits (26 is stored, 2026
    is read). The seconds register is not a frozen copy of the write; it
    is the controller's running counter and is already a little ahead on
    the read-back.
    """

    import asyncio

    from homeassistant.util import dt as dt_util

    now = dt_util.now()
    delay = (1_000_000 - now.microsecond) / 1_000_000
    if delay < 0.05:
        delay += 1.0
    await asyncio.sleep(delay)
    moment = dt_util.now().replace(microsecond=0)
    return [
        int(moment.second),
        int(moment.minute),
        int(moment.hour),
        int(moment.day),
        int(moment.month),
        int(moment.year) % 100,
    ]
