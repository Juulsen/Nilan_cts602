"""Pytest starts here so the Home Assistant plugin can see this project.

The 2026.11 logger patch lives in ``integration_tests/sitecustomize.py``.
The CI job puts that directory on ``PYTHONPATH`` before pytest loads plugins.
"""
