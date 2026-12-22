"""Shared test setup."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _pet_signals_stay_offline(monkeypatch):
    """A pet (e.g. the robot) shown during a test must not watch real AI
    transcripts or take a real logind shutdown inhibitor."""
    from shell.servicios.teclado import mascota_senales

    monkeypatch.setattr(mascota_senales.VigiaIA, "iniciar", lambda self: None)
    monkeypatch.setattr(mascota_senales.AvisoApagado, "iniciar", lambda self: None)
