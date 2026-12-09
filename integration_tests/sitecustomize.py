"""Patch Home Assistant 2026.11 before pytest imports the test plugin.

Python imports this module when ``integration_tests`` is on ``PYTHONPATH``.
That happens before pytest loads entry-point plugins.
``pytest-homeassistant-custom-component`` 0.13.375 still does
``from homeassistant.components.logger import _clear_logger_overwrites``.
Home Assistant 2026.11 moved the function to ``logger.helpers``.
Importing ``homeassistant`` here also installs its httpx alias before
anything else imports httpx.
"""

from __future__ import annotations

try:
    import homeassistant.components.logger as _logger
except ImportError:
    _logger = None

if _logger is not None and not hasattr(_logger, "_clear_logger_overwrites"):
    from homeassistant.components.logger.helpers import _clear_logger_overwrites

    _logger._clear_logger_overwrites = _clear_logger_overwrites
