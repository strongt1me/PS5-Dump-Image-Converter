# Dump Forge 0.6.4 mit ampr-emu-ng 0.5.3 (eigener Bau)

`helloworld/ps5-dump-forge_v0.6.4.elf` ist **nicht** die Datei aus der Freigabe v0.6.4 von
[quer3q/ps5-dump-forge](https://github.com/quer3q/ps5-dump-forge), sondern ein eigener Bau aus demselben Quelltext. Einziger
inhaltlicher Unterschied: Er bringt die AMPR-Laufzeit **ampr-emu-ng 0.5.3** mit statt 0.5.1.

Dump Forge setzt beim Umwandeln auf der PS5 die ampr-emu-ng ein, die in sein ELF einkompiliert ist
(`crates/ps5-dump-forge-lz4/src/runtime.rs`); einen Schalter für eine andere gibt es nicht. Damit auch auf der Konsole erstellte
Abbilder die neueste NG bekommen (Wunsch vom 13.12.2026), ist das ELF mit der Freigabe v0.5.3 von
[quer3q/ampr-emu-ng](https://github.com/quer3q/ampr-emu-ng) neu gebaut. Am PC tauscht das Programm die NG weiterhin selbst
(die Befehlszeile in `Dump-Forge-CLI/` ist unverändert die Freigabe).

## Lizenz und Quelltext

Dump Forge und ampr-emu-ng stehen unter der GPL-3.0-or-later (Lizenztext: `helloworld/LICENSE-GPL-3.0.txt`). Der
entsprechende Quelltext dieses Baus besteht aus:

| Teil | Quelle |
|---|---|
| Dump Forge 0.6.4 | Marke `v0.6.4` von https://github.com/quer3q/ps5-dump-forge (Commit `fa201d26d61104e0b26b0905adb28e35d91269d1`) |
| Änderung | `ng053.patch` in diesem Ordner (`git apply`, 8 Textdateien, siehe unten) |
| ampr-emu-ng 0.5.3 | Freigabe `v0.5.3` von https://github.com/quer3q/ampr-emu-ng (Commit `97ccaf538ad44de5f70abe993f66d802aa90134d`) |

Die beiden Binärdateien, die der Patch nicht enthält, kommen unverändert aus diesen Quellen:

| Datei im Forge-Baum | Herkunft | Byte | SHA-256 |
|---|---|---:|---|
| `vendor/ampr-emu-ng/libSceAmpr.sprx` | Anhang `libSceAmpr.sprx` der Freigabe v0.5.3 (= `PlayGo & AMPR_EMU/AMPR_EMU/0.5.3 ng/`) | 708144 | `742f22b7c9993d7ab2462c45aeccb12a8b511ed29d169793cf6b0414e31cd428` |
| `vendor/ampr-emu-ng/ampr-emu-ng-0.5.3-src.tar.gz` | `git archive --prefix=ampr-emu-ng-0.5.3/ v0.5.3 \| gzip -n -9` | 690876 | (Inhalt = Marke v0.5.3) |

Die Datei `vendor/ampr-emu-ng/ampr-emu-ng-0.5.1-src.tar.gz` entfällt.

## Was der Patch ändert

- `vendor/ampr-emu-ng/`: `SHA256SUMS` und `VERSION` der Freigabe 0.5.3, `README.md` (Hinweis auf den eigenen Bau, Tabelle).
- `crates/ps5-dump-forge-lz4/src/runtime.rs`: `NG_VERSION` = `0.5.3`, `ZSTD_SHA256` = Hash der 0.5.3; die 0.5.2 und 0.5.1
  bleiben am Hash erkannt (`V052_ZSTD_SHA256`, `V051_ZSTD_SHA256`), die festgeschriebenen Tests auf 708144 Byte.
- `vendor/ps5upload-fpkg/src/ampr_pack/ng.rs`: Freigabeliste um 0.5.3 und 0.5.2 ergänzt.
- `ps5/Dockerfile`: PS5-Payload-SDK v0.50 statt v0.43 (Prüfsumme = Digest der GitHub-Freigabe).
- `THIRD-PARTY-NOTICES.md`, `vendor/README.md`: Fassung 0.5.3 genannt.

## Bauen

Wie in `ps5/README.md` von Dump Forge beschrieben (`ps5/build.sh`, zwei Stufen mit Selbstkopie):

```sh
git clone --branch v0.6.4 https://github.com/quer3q/ps5-dump-forge.git && cd ps5-dump-forge
git apply <dieser Ordner>/ng053.patch
cp <Freigabe v0.5.3>/libSceAmpr.sprx vendor/ampr-emu-ng/libSceAmpr.sprx
git rm vendor/ampr-emu-ng/ampr-emu-ng-0.5.1-src.tar.gz
git -C <ampr-emu-ng> archive --prefix=ampr-emu-ng-0.5.3/ v0.5.3 | gzip -n -9 > vendor/ampr-emu-ng/ampr-emu-ng-0.5.3-src.tar.gz
ps5/build.sh
```

Gebaut am 13.12.2026 ohne Docker in derselben Umgebung, die `ps5/Dockerfile` beschreibt: Rust 1.100.0 mit `rust-src` und dem
FreeBSD-11-Std-Patch (`ps5/prepare-rust-std.py`), clang/lld/llvm 19, PS5-Payload-SDK v0.50, Pfade `/work`,
`/usr/local/rustup` und `CARGO_HOME=/work/target/ps5/cargo` wie im Abbild. Ergebnis:

| Datei | Byte | SHA-256 |
|---|---:|---|
| `ps5-dump-forge_v0.6.4.elf` (Stufe 2, in `helloworld/`) | 20582256 | `3a122291c7aad152ae503cc7b916ea20f54e69cb48673c2e9b0c8d6c83ee39c2` |
| Stufe 1 (Selbstkopie im ELF) | 15617904 | `7ece0789c34a42914873d593898078b12b21455df1e60daef2649d4acb309168` |

Geprüft: alle Rust-Tests des Workspace ohne die Desktop-App (637 bestanden, 0 fehlgeschlagen) und Forges
`scripts/release-ps5.sh` (ELF64 PIE, NEEDED-Liste, Weboberfläche eingebettet, Fassung 0.6.4, Selbstkopie byte-gleich zu
Stufe 1). Der Wächter `tests/test_forge_konsole_ng.py` hält fest, dass ELF und Selbstkopie die NG 0.5.3 byte-gleich
enthalten.

## Bei einer neuen Forge-Fassung

Holt der Knopf „Updates“ eine neuere Forge-Freigabe, legt er sie in den Einstellungsordner (`Werkzeug-Updates/helloworld`);
das Programm sendet dann die neuere Fassung – mit der NG, die deren Autor einkompiliert hat. Dasselbe gilt für Forges
eigenen Update-Knopf auf der Konsole: Er holt die Freigabe des Autors.

Wird eine neue Forge-Fassung in `helloworld/` eingespielt, schlägt `tests/test_forge_konsole_ng.py` an, solange sie nicht
die neueste NG mitbringt. Dann diesen Bau mit der neuen Marke wiederholen (oder entfallen lassen, sobald Forge selbst die
neueste NG mitbringt) und diesen Ordner nachführen.
