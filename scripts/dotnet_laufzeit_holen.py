# -*- coding: utf-8 -*-
"""Holt Microsofts .NET-Laufzeit fuer das Paketwerkzeug ``ffpfsc-pkg-tool`` - sie geht in die fertigen Programme ein.

Aufruf (aus dem Projektordner):

    python scripts/dotnet_laufzeit_holen.py                 # die Laufzeit dieses Rechners
    python scripts/dotnet_laufzeit_holen.py win-x64 osx-x64 # bestimmte
    python scripts/dotnet_laufzeit_holen.py --pruefen       # nur lesen: gibt es eine neuere? sind die Pruefsummen gleich?

Das Werkzeug der Seite "PKG / FPKG" braucht .NET 10. Bis v2.0.16 musste es jeder Anwender selbst installieren (Forenmeldung
02.01.2027: unter Ubuntu stand dort nur ein Link). Die Laufzeit liegt nach dem Lauf unter ``PS5-PKG-Tool/dotnet/<rid>/``: nur
``host/fxr`` und ``shared/Microsoft.NETCore.App``, dazu Microsofts ``LICENSE.txt`` und ``ThirdPartyNotices.txt``. Der Ordner steht
nicht in git (je System rund 80 MB); die drei Bauskripte rufen dieses Skript vor dem Bau auf, und die Bauvorschriften
(``*.spec``) brechen ab, wenn er fehlt.

Jede Datei wird gegen die hier festgehaltene SHA-512 aus Microsofts Freigabeliste geprueft, bevor sie entpackt wird.
Rueckgabe: 0 = vorhanden oder geholt, 1 = gescheitert (bei ``--pruefen``: neuere Fassung oder Abweichung).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import platform
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

PROJEKT = Path(__file__).resolve().parent.parent
ABLAGE = PROJEKT / "PS5-PKG-Tool" / "dotnet"
FASSUNG = "10.0.16"
ADRESSE = "https://builds.dotnet.microsoft.com/dotnet/Runtime/%s/%s"
FREIGABELISTE = "https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json"
#: rid -> (Dateiname, SHA-512 aus der Freigabeliste).
DATEIEN = {
    "win-x64": ("dotnet-runtime-10.0.16-win-x64.zip",
        "49d59abed15d08c1369a9b8b4441dc472ef95a915d38c0c1090d0b2d6b5fa9e430cf4e6a410629afeab54dac4b3b0d102ebcdc07ae3930f5954dcf8fe0c30858"),
    "linux-x64": ("dotnet-runtime-10.0.16-linux-x64.tar.gz",
        "b4cd850a1a2e35254220372ee825feca202df3f51d869c14e7b98ea348ee125c3bbc4f6fa41270f73041d3a167cac2010f148aa2e3070c7791eeb75ad706265d"),
    "osx-arm64": ("dotnet-runtime-10.0.16-osx-arm64.tar.gz",
        "33373e33c543962c02936761c1f5f0fa766896b503f878bc4b6bcb153175f1595e2788c40a9c8592bfc338cfc13080189668cc9b97dba396d8370dee1ba727f7"),
    "osx-x64": ("dotnet-runtime-10.0.16-osx-x64.tar.gz",
        "d0ee2807121728e01e0520f8e87c6cec3f0b450c86e6ceb41e52b73df2a02cf5f13d9845f7c2df0085ae93346710c4de12c91ddafe079d336f5ce78b9a2fa5cb"),
}
#: Nur das gehoert mit; ``dotnet``/``dotnet.exe`` (die Befehlszeile) braucht das Werkzeug nicht.
TEILE = ("host/fxr/", "shared/Microsoft.NETCore.App/")
BEIGABEN = ("LICENSE.txt", "ThirdPartyNotices.txt")
MERKDATEI = "FASSUNG.json"


def eigene_rid() -> str:
    if sys.platform == "win32":
        return "win-x64"
    if sys.platform == "darwin":
        return "osx-arm64" if platform.machine().lower() in ("arm64", "aarch64") else "osx-x64"
    return "linux-x64"


def _laden(adresse: str) -> bytes:
    anfrage = urllib.request.Request(adresse, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(anfrage, timeout=60) as antwort:  # noqa: S310 - feste https-Adresse von Microsoft
        return antwort.read()


def _gewollt(name: str) -> str:
    """Der Name, unter dem ein Archivmitglied abgelegt wird, sonst ``""`` (nicht gebraucht oder unsicher)."""
    rein = PurePosixPath(name.replace("\\", "/"))
    if rein.is_absolute() or ".." in rein.parts:
        return ""
    text = str(rein)
    return text if text in BEIGABEN or text.startswith(TEILE) else ""


def mitglieder(name: str, daten: bytes) -> "dict[str, bytes]":
    """Die gebrauchten Dateien des Archivs (``.zip`` oder ``.tar.gz``)."""
    ergebnis: dict[str, bytes] = {}
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(daten)) as archiv:
            for info in archiv.infolist():
                ziel = "" if info.is_dir() else _gewollt(info.filename)
                if ziel:
                    ergebnis[ziel] = archiv.read(info)
    else:
        with tarfile.open(fileobj=io.BytesIO(daten), mode="r:gz") as archiv:
            for teil in archiv:
                ziel = _gewollt(teil.name) if teil.isfile() else ""
                strom = archiv.extractfile(teil) if ziel else None
                if strom is not None:
                    ergebnis[ziel] = strom.read()
    return ergebnis


def vollstaendig(ordner: Path) -> bool:
    """Liegt dort genau die festgehaltene Fassung, jede Datei mit ihrer SHA-256?"""
    try:
        merk = json.loads((ordner / MERKDATEI).read_text(encoding="utf-8"))
        return merk["fassung"] == FASSUNG and bool(merk["dateien"]) and all(
            hashlib.sha256((ordner / name).read_bytes()).hexdigest() == summe for name, summe in merk["dateien"].items())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def holen(rid: str, ablage: Path = ABLAGE, laden=_laden) -> Path:
    """Laedt, prueft und entpackt die Laufzeit fuer ``rid``; eine vollstaendige bleibt liegen."""
    name, summe = DATEIEN[rid]
    ziel = ablage / rid
    if vollstaendig(ziel):
        print("%s: .NET %s liegt schon da." % (rid, FASSUNG))
        return ziel
    adresse = ADRESSE % (FASSUNG, name)
    print("%s: lade %s ..." % (rid, adresse), flush=True)
    daten = laden(adresse)
    if hashlib.sha512(daten).hexdigest() != summe:
        raise ValueError("%s: SHA-512 stimmt nicht mit Microsofts Freigabeliste ueberein - nichts entpackt" % name)
    dateien = mitglieder(name, daten)
    for teil in TEILE:
        if not any(n.startswith(teil + FASSUNG + "/") for n in dateien):
            raise ValueError("%s: %s%s fehlt im Archiv" % (name, teil, FASSUNG))
    neu = ablage / (rid + ".neu")
    shutil.rmtree(neu, ignore_errors=True)
    for teil, inhalt in dateien.items():
        pfad = neu / teil
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(inhalt)
    merk = {"fassung": FASSUNG, "quelle": adresse, "sha512": summe,
            "dateien": {n: hashlib.sha256(b).hexdigest() for n, b in sorted(dateien.items())}}
    (neu / MERKDATEI).write_text(json.dumps(merk, indent=1) + "\n", encoding="utf-8", newline="\n")
    if ziel.exists():
        shutil.rmtree(ziel)
    os.replace(neu, ziel)
    print("%s: .NET %s, %d Dateien, %.1f MB, SHA-512 geprueft." % (rid, FASSUNG, len(dateien), sum(map(len, dateien.values())) / 1e6))
    return ziel


def freigabe_pruefen(laden=_laden) -> int:
    """Nur lesend: neuere Fassung bei Microsoft? Stimmen die festgehaltenen Pruefsummen mit der Freigabeliste ueberein?"""
    liste = json.loads(laden(FREIGABELISTE))
    befund = 0
    if liste["latest-runtime"] != FASSUNG:
        print("NEU: .NET %s (im Projekt %s)" % (liste["latest-runtime"], FASSUNG))
        befund = 1
    amtlich = {d["name"]: (d["rid"], d["url"], d["hash"].lower()) for f in liste["releases"]
               if (f.get("runtime") or {}).get("version") == FASSUNG for d in f["runtime"]["files"]}
    for rid, (name, summe) in DATEIEN.items():
        # Der Dateiname der Freigabeliste traegt keine Nummer, die Adresse schon.
        gleich = any(r == rid and u == ADRESSE % (FASSUNG, name) and h == summe for r, u, h in amtlich.values())
        print("%s %s %s" % ("OK" if gleich else "ABWEICHUNG", rid, name))
        befund = befund if gleich else 1
    return befund


def main(argumente: "list[str]") -> int:
    if "--pruefen" in argumente:
        return freigabe_pruefen()
    unbekannt = [a for a in argumente if a not in DATEIEN]
    if unbekannt:
        print("Unbekannt: %s (moeglich: %s)" % (", ".join(unbekannt), ", ".join(DATEIEN)))
        return 1
    try:
        for rid in argumente or [eigene_rid()]:
            holen(rid)
    except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as exc:
        print("FEHLER: %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
