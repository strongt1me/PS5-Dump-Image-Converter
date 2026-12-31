# -*- coding: utf-8 -*-
"""Kraken Mount auf der Konsole fragen: Welche Fassung bindet dort gerade Spiele ein, und legt sie ihre eigene ampr-emu-ng darueber?

Die Bibliothek zeigt je Spiel, welche Einbauten beim Start zaehlen. Fuer ein Spiel, das ShadowMount+ einbindet, sagt das dessen Fassung
(:mod:`shadowmount_api`). Laeuft ShadowMount+ nicht, kann Kraken Mount (quer3q) das Spiel einbinden - mit eigenen Regeln:

* Ab 0.6.3 liegt das ``fakelib`` des Backport-Ordners ueber dem des Spiels, bis 0.6.2 zaehlte nur der Backport-Ordner
  (``merges_game_lib`` in ``cache.rs``; ein ``fakelib2`` bleibt allein).
* Beim Start eines Spielordners legt es seine ampr-emu-ng ueber ``libSceAmpr.sprx`` aus Spiel und Backport-Ordner, ausser die
  Einstellung ``inject_ampr`` ist aus, das Spiel steht in ``ampr_off`` oder dort liegt eine neuere ampr-emu-ng (``injects_ampr``,
  ``keep_game_ng``). Ein mit zstd oder LZ4 gepackter Ordner fragt ``ampr_off`` nicht.

Am Quelltext v0.6.3 gelesen (25.12.2026; in v0.6.4 und v0.6.5 unveraendert, 31.12.2026), an der Konsole ist nur ``GET /api/state`` mit ``version`` gemessen (24.11.2026, 0.3.2).

**Nur lesen**, und nur die zwei Seiten ``/api/state`` und ``/api/settings``. Keine Antwort ist ein gewoehnlicher Fall: Kraken Mount laeuft
nicht, oder seine Seite ist auf die Konsole selbst beschraenkt (``web_ui = "loopback"``).
"""
from __future__ import annotations

import http.client
import json
import logging
from dataclasses import dataclass

from .shadowmount_api import GROESSTE_ANTWORT, ZEITGRENZE, _oeffner_ohne_proxy

logger = logging.getLogger(__name__)

STANDARD_PORT = 8097


@dataclass(frozen=True)
class Stand:
    """Was Kraken Mount ueber sich sagt, wenn es gerade Spiele einbindet."""

    fassung: str
    #: Die Einstellung ``inject_ampr``; ``None``, wenn die Einstellungen nicht lesbar waren.
    ampr: "bool | None" = None
    #: Title-IDs, deren Ordner keine ampr-emu-ng von Kraken Mount bekommen.
    ampr_aus: "frozenset[str]" = frozenset()

    def setzt_ampr(self, title_id: str, gepackt: bool = False) -> bool:
        """Legt Kraken Mount beim Start dieses Spielordners seine ampr-emu-ng ein? Unbekannt heisst nein: nichts behaupten."""
        return self.ampr is True and (gepackt or str(title_id or "").strip().upper() not in self.ampr_aus)


def _holen(host: str, port: int, pfad: str, zeitgrenze: float) -> dict:
    """``GET`` auf eine JSON-Seite; ``{}``, wenn dort nichts Brauchbares antwortet."""
    try:
        with _oeffner_ohne_proxy().open("http://%s:%d%s" % (host, port, pfad), timeout=zeitgrenze) as verbindung:
            roh = verbindung.read(GROESSTE_ANTWORT + 1)
        if len(roh) > GROESSTE_ANTWORT:
            return {}
        daten = json.loads(roh.decode("utf-8"))
    except (OSError, http.client.HTTPException, ValueError, RecursionError) as fehler:      # HTTPError/URLError sind OSError
        logger.debug("Kraken Mount: %s auf %s antwortet nicht (%s)", pfad, host, fehler)
        return {}
    return daten if isinstance(daten, dict) else {}


def stand(host: str, *, port: int = STANDARD_PORT, zeitgrenze: float = ZEITGRENZE) -> "Stand | None":
    """Der Stand des laufenden Kraken Mount - ``None``, wenn es nicht antwortet oder wartet (etwa auf das Ende von ShadowMount+)."""
    if not str(host or "").strip():
        return None
    zustand = _holen(host, port, "/api/state", zeitgrenze)
    # Die Fassung steht ganz oben in der Antwort; ``games`` und ``install`` tragen eigene ``version`` (die der Spiele).
    fassung = zustand.get("version")
    if not isinstance(fassung, str) or not fassung.strip() or not isinstance(zustand.get("games"), list) or zustand.get("waiting"):
        return None
    einstellungen = _holen(host, port, "/api/settings", zeitgrenze)
    ampr, aus = einstellungen.get("inject_ampr"), einstellungen.get("ampr_off")
    return Stand(fassung.strip(), ampr if isinstance(ampr, bool) else None,
                 frozenset(str(t).strip().upper() for t in aus) if isinstance(aus, list) else frozenset())
