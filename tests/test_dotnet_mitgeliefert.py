# -*- coding: utf-8 -*-
"""Die mitgelieferte .NET-Laufzeit: das Programm nimmt sie, die Bauten tragen sie, das Holskript prueft sie (seit v2.0.17)."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import eigene_bibliotheken, prosperopkg, ps5_pkg_werkzeug as wz   # noqa: E402

_SPEC = importlib.util.spec_from_file_location("dotnet_laufzeit_holen", PROJEKT / "scripts" / "dotnet_laufzeit_holen.py")
assert _SPEC and _SPEC.loader
holer = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(holer)
F = holer.FASSUNG


class _MitOrdner(unittest.TestCase):
    def setUp(self) -> None:
        ablage = tempfile.TemporaryDirectory(prefix="dotnet_mit_", ignore_cleanup_errors=True)
        self.addCleanup(ablage.cleanup)
        self.ordner = Path(ablage.name)

    def _werkzeug(self, *, laufzeit: bool) -> str:
        exe = self.ordner / "PS5-PKG-Tool" / "win-x64" / "ffpfsc-pkg-tool.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")
        if laufzeit:
            for teil in holer.TEILE:
                (self.ordner / "PS5-PKG-Tool" / "dotnet" / "win-x64" / teil / F).mkdir(parents=True)
        return str(exe)


class SucheTests(_MitOrdner):
    def test_die_mitgelieferte_geht_jeder_anderen_vor(self) -> None:
        werkzeug = self._werkzeug(laufzeit=True)
        erwartet = str(self.ordner / "PS5-PKG-Tool" / "dotnet" / "win-x64")
        alt = {"DOTNET_ROOT": str(self.ordner), "DOTNET_ROOT_X64": str(self.ordner)}
        with mock.patch.dict(os.environ, alt):
            self.assertEqual(erwartet, wz.dotnet_ordner(werkzeug))
            umgebung = wz._umgebung(werkzeug=werkzeug)
        self.assertEqual({"DOTNET_ROOT": erwartet}, {n: w for n, w in umgebung.items() if n.upper().startswith("DOTNET_ROOT")})

    def test_ohne_mitgelieferte_gilt_die_installierte(self) -> None:
        werkzeug = self._werkzeug(laufzeit=False)
        with mock.patch.dict(os.environ, {"DOTNET_ROOT": str(self.ordner), "DOTNET_ROOT_X64": "eigene"}):
            self.assertEqual("", wz.mitgelieferte_laufzeit(werkzeug))
            self.assertEqual(str(self.ordner), wz.dotnet_ordner(werkzeug))
            self.assertEqual("eigene", wz._umgebung(werkzeug=werkzeug)["DOTNET_ROOT_X64"])

    def test_auch_der_pkg_leser_bekommt_sie(self) -> None:
        """``prosperopkg`` ("PS4 & PS5 PKG lesen") braucht dieselbe Laufzeit."""
        self._werkzeug(laufzeit=True)
        with mock.patch.object(prosperopkg, "_suchwurzeln", return_value=[str(self.ordner)]), \
                mock.patch.object(wz.sys, "platform", "win32"), mock.patch.dict(os.environ, {"DOTNET_ROOT_X64": "alt"}):
            umgebung = prosperopkg._umgebung()
        assert umgebung is not None
        self.assertEqual(str(self.ordner / "PS5-PKG-Tool" / "dotnet" / "win-x64"), umgebung["DOTNET_ROOT"])
        self.assertNotIn("DOTNET_ROOT_X64", umgebung)
        with mock.patch.object(prosperopkg, "_suchwurzeln", return_value=[str(self.ordner / "leer")]):
            self.assertIsNone(prosperopkg._umgebung())

    def test_der_selbsttest_eigener_bibliotheken_bekommt_sie(self) -> None:
        """Ohne Laufzeit gaebe es keinen Ladefehler, und eine unpassende Bibliothek gaelte als tauglich."""
        huelle = self.ordner / "huelle.exe"
        huelle.write_bytes(b"MZ")
        umgebung = {"DOTNET_ROOT": "mitgeliefert"}
        with mock.patch.object(prosperopkg, "_umgebung", return_value=umgebung), \
                mock.patch.object(eigene_bibliotheken.subprocess, "run") as lauf:
            lauf.return_value = mock.Mock(stdout="RESULT: READY", stderr="")
            self.assertEqual((True, ""), eigene_bibliotheken.kopie_taugt(str(self.ordner), programm=huelle.name))
        self.assertEqual(umgebung, lauf.call_args.kwargs["env"])

    def test_eine_halbe_laufzeit_zaehlt_nicht(self) -> None:
        werkzeug = self._werkzeug(laufzeit=False)
        (self.ordner / "PS5-PKG-Tool" / "dotnet" / "win-x64" / "host" / "fxr").mkdir(parents=True)
        self.assertEqual("", wz.mitgelieferte_laufzeit(werkzeug))


class BauTests(unittest.TestCase):
    def test_jeder_bau_traegt_sie_und_bricht_ohne_sie_ab(self) -> None:
        for name, rid in (("PS5ImageConverter_Pro.spec", "'win-x64'"), ("PS5ImageConverter_Pro_linux.spec", "'linux-x64'"),
                          ("PS5ImageConverter_Pro_macos.spec", "_rid_mac")):
            text = (PROJEKT / name).read_text(encoding="utf-8")
            self.assertIn("_datas.append((_dotnet, 'PS5-PKG-Tool/dotnet/' + %s))" % rid, text, name)
            self.assertIn("raise SystemExit('FEHLER: .NET-Laufzeit fehlt", text, name)

    def test_jedes_bauskript_holt_sie_vor_dem_bau(self) -> None:
        for name in ("Build_EXE.ps1", "Build_Linux.sh", "Build_macOS.sh"):
            text = (PROJEKT / name).read_text(encoding="utf-8-sig")
            self.assertLess(text.index("dotnet_laufzeit_holen.py"), text.index("-m PyInstaller PS5ImageConverter_Pro"), name)

    def test_sie_steht_nicht_in_git(self) -> None:
        self.assertIn("/PS5-PKG-Tool/dotnet/", (PROJEKT / ".gitignore").read_text(encoding="utf-8").splitlines())


def _inhalt() -> "dict[str, bytes]":
    return {"./host/fxr/%s/hostfxr.dll" % F: b"fxr", "./shared/Microsoft.NETCore.App/%s/coreclr.dll" % F: b"clr",
            "./LICENSE.txt": b"MIT", "./dotnet": b"Befehlszeile", "../boese.txt": b"nein"}


def _archiv(name: str, inhalt: "dict[str, bytes]") -> bytes:
    puffer = io.BytesIO()
    if name.endswith(".zip"):
        with zipfile.ZipFile(puffer, "w") as z:
            for n, b in inhalt.items():
                z.writestr(n, b)
    else:
        with tarfile.open(fileobj=puffer, mode="w:gz") as t:
            for n, b in inhalt.items():
                info = tarfile.TarInfo(n)
                info.size = len(b)
                t.addfile(info, io.BytesIO(b))
    return puffer.getvalue()


class HolenTests(_MitOrdner):
    def _holen(self, rid: str, daten: bytes, summe: str = "") -> "tuple[Path, list[str]]":
        geladen: list[str] = []

        def laden(adresse: str) -> bytes:
            geladen.append(adresse)
            return daten
        name = holer.DATEIEN[rid][0]
        with mock.patch.dict(holer.DATEIEN, {rid: (name, summe or hashlib.sha512(daten).hexdigest())}), \
                mock.patch("builtins.print"):
            return holer.holen(rid, self.ordner, laden), geladen

    def test_nur_die_gebrauchten_dateien_und_nur_einmal(self) -> None:
        for rid in ("win-x64", "linux-x64"):
            daten = _archiv(holer.DATEIEN[rid][0], _inhalt())
            ziel, geladen = self._holen(rid, daten)
            namen = {p.relative_to(ziel).as_posix() for p in ziel.rglob("*") if p.is_file()}
            self.assertEqual({"LICENSE.txt", "FASSUNG.json", "host/fxr/%s/hostfxr.dll" % F,
                              "shared/Microsoft.NETCore.App/%s/coreclr.dll" % F}, namen)
            self.assertEqual(1, len(geladen))
            self.assertEqual([], self._holen(rid, daten)[1])
            (ziel / "LICENSE.txt").write_bytes(b"veraendert")
            self.assertEqual(1, len(self._holen(rid, daten)[1]))
        self.assertFalse((self.ordner.parent / "boese.txt").exists())

    def test_falsche_pruefsumme_entpackt_nichts(self) -> None:
        with self.assertRaises(ValueError):
            self._holen("win-x64", _archiv("x.zip", _inhalt()), "0" * 128)
        self.assertEqual([], list(self.ordner.iterdir()))

    def test_unvollstaendiges_archiv_wird_abgelehnt(self) -> None:
        inhalt = {n: b for n, b in _inhalt().items() if "shared" not in n}
        with self.assertRaises(ValueError):
            self._holen("win-x64", _archiv("x.zip", inhalt))
        self.assertEqual([], list(self.ordner.iterdir()))

    def test_jedes_system_hat_eine_festgehaltene_sha512(self) -> None:
        self.assertEqual({"win-x64", "linux-x64", "osx-arm64", "osx-x64"}, set(holer.DATEIEN))
        for name, summe in holer.DATEIEN.values():
            self.assertRegex(summe, r"^[0-9a-f]{128}$")
            self.assertIn(F, name)


if __name__ == "__main__":
    unittest.main()
