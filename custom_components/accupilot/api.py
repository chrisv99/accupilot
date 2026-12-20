"""Lokale verbinding met de batterij (Zendure zenSDK)."""

from __future__ import annotations

from typing import Any

import aiohttp

from .kern.model import Rapport, RapportFout

TIMEOUT = aiohttp.ClientTimeout(total=4)


class VerbindingFout(Exception):
    """De batterij antwoordt niet of niet goed."""


class ZendureApi:
    """Leest het rapport en schrijft instellingen."""

    def __init__(self, sessie: aiohttp.ClientSession, ip: str) -> None:
        self._sessie = sessie
        self._basis = f"http://{ip}/properties"

    async def lees(self) -> tuple[Rapport, dict[str, Any]]:
        """Haal de actuele toestand op; ook het ruwe antwoord, voor diagnose."""
        try:
            async with self._sessie.get(
                f"{self._basis}/report", timeout=TIMEOUT
            ) as antwoord:
                antwoord.raise_for_status()
                data = await antwoord.json(content_type=None)
            return Rapport.van_json(data), data
        except (aiohttp.ClientError, TimeoutError, ValueError, RapportFout) as fout:
            raise VerbindingFout(str(fout) or type(fout).__name__) from fout

    async def schrijf(self, sn: str, waarden: dict[str, int]) -> None:
        """Schrijf een of meer waarden in één keer."""
        try:
            async with self._sessie.post(
                f"{self._basis}/write",
                json={"sn": sn, "properties": waarden},
                timeout=TIMEOUT,
            ) as antwoord:
                antwoord.raise_for_status()
        except (aiohttp.ClientError, TimeoutError) as fout:
            raise VerbindingFout(str(fout) or type(fout).__name__) from fout
