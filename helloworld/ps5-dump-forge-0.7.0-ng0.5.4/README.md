# Dump Forge 0.7.0 mit ampr-emu-ng 0.5.4 (eigener Bau)

`helloworld/ps5-dump-forge_v0.7.0.elf` ist **nicht** die Datei aus der Freigabe v0.7.0 von
[quer3q/ps5-dump-forge](https://github.com/quer3q/ps5-dump-forge), sondern ein eigener Bau aus demselben Quelltext. Einziger
inhaltlicher Unterschied: Er bringt die AMPR-Laufzeit **ampr-emu-ng 0.5.4** mit statt 0.5.1.

Dump Forge setzt beim Umwandeln auf der PS5 die ampr-emu-ng ein, die in sein ELF einkompiliert ist
(`crates/ps5-dump-forge-lz4/src/runtime.rs`); einen Schalter für eine andere gibt es nicht. Auch die Freigabe v0.7.0 bringt
noch die 0.5.1 mit (`runtime.rs` ist zwischen v0.6.4 und v0.7.0 unverändert). Damit auch auf der Konsole erstellte
Abbilder die neueste NG bekommen (Wunsch vom 13.12.2026), ist das ELF mit der Freigabe v0.5.4 von
[quer3q/ampr-emu-ng](https://github.com/quer3q/ampr-emu-ng) neu gebaut - der neuesten normalen NG-Fassung im Versionsspeicher
des Programms (`PlayGo & AMPR_EMU/AMPR_EMU/0.5.4 ng/`). Am PC tauscht das Programm die NG weiterhin selbst (die Befehlszeile in
`Dump-Forge-CLI/` ist unverändert die Freigabe).

Am 19.12.2026 lag hier zuerst derselbe Bau mit ampr-emu-ng 0.5.3 (`ps5-dump-forge-0.7.0-ng0.5.3/`, SHA-256 der ELF
`887d3bb168eb72885759dbd1caa91017a2be2f8ed927b95bed3055cd9eb1e326`), davor der Bau aus der Marke v0.6.4
(`ps5-dump-forge-0.6.4-ng0.5.3/`, `3a122291c7aad152ae503cc7b916ea20f54e69cb48673c2e9b0c8d6c83ee39c2`). Der Patch für 0.5.4
erkennt zusätzlich die 0.5.3 an ihrem Hash.

## Lizenz und Quelltext

Dump Forge und ampr-emu-ng stehen unter der GPL-3.0-or-later (Lizenztext: `helloworld/LICENSE-GPL-3.0.txt`). Der
entsprechende Quelltext dieses Baus besteht aus:

| Teil | Quelle |
|---|---|
| Dump Forge 0.7.0 | Marke `v0.7.0` von https://github.com/quer3q/ps5-dump-forge (Commit `5fd2ce865fcf6d51f1f29f46b57d57fd22a94c70`) |
| Änderung | `ng054.patch` in diesem Ordner (`git apply`, 8 Textdateien, siehe unten) |
| ampr-emu-ng 0.5.4 | Freigabe `v0.5.4` von https://github.com/quer3q/ampr-emu-ng (Commit `3c06e1d462c067ca23fcb087417cfd33ded32a33`) |

Die beiden Binärdateien, die der Patch nicht enthält, kommen unverändert aus diesen Quellen:

| Datei im Forge-Baum | Herkunft | Byte | SHA-256 |
|---|---|---:|---|
| `vendor/ampr-emu-ng/libSceAmpr.sprx` | Anhang `libSceAmpr.sprx` der Freigabe v0.5.4 (= `PlayGo & AMPR_EMU/AMPR_EMU/0.5.4 ng/`) | 708272 | `61ad78cf0bcb8baa5f64d356139b501e696818dcf58dcd64828d0b1b2c753e15` |
| `vendor/ampr-emu-ng/ampr-emu-ng-0.5.4-src.tar.gz` | `git archive --prefix=ampr-emu-ng-0.5.4/ v0.5.4 \| gzip -n -9` | 691515 | `b195d529fdfe707f3232260ee239ba2b25206cd1f8d193cc17e9793d4d73f61b` |

Die Datei `vendor/ampr-emu-ng/ampr-emu-ng-0.5.1-src.tar.gz` entfällt.

## Was der Patch ändert

- `vendor/ampr-emu-ng/`: `SHA256SUMS` und `VERSION` der Freigabe 0.5.4, `README.md` (Hinweis auf den eigenen Bau, Tabelle).
- `crates/ps5-dump-forge-lz4/src/runtime.rs`: `NG_VERSION` = `0.5.4`, `ZSTD_SHA256` = Hash der 0.5.4; die 0.5.3, 0.5.2 und
  0.5.1 bleiben am Hash erkannt (`V053_ZSTD_SHA256`, `V052_ZSTD_SHA256`, `V051_ZSTD_SHA256`), die festgeschriebenen Tests auf
  708272 Byte.
- `vendor/ps5upload-fpkg/src/ampr_pack/ng.rs`: Freigabeliste um 0.5.4, 0.5.3 und 0.5.2 ergänzt.
- `ps5/Dockerfile`: PS5-Payload-SDK v0.50 statt v0.43 (Prüfsumme = Digest der GitHub-Freigabe).
- `THIRD-PARTY-NOTICES.md`, `vendor/README.md`: Fassung 0.5.4 genannt.

## Bauen

Wie in `ps5/README.md` von Dump Forge beschrieben (`ps5/build.sh`, zwei Stufen mit Selbstkopie):

```sh
git clone --branch v0.7.0 https://github.com/quer3q/ps5-dump-forge.git && cd ps5-dump-forge
git apply <dieser Ordner>/ng054.patch
cp <Freigabe v0.5.4>/libSceAmpr.sprx vendor/ampr-emu-ng/libSceAmpr.sprx
git rm vendor/ampr-emu-ng/ampr-emu-ng-0.5.1-src.tar.gz
git -C <ampr-emu-ng> archive --prefix=ampr-emu-ng-0.5.4/ v0.5.4 | gzip -n -9 > vendor/ampr-emu-ng/ampr-emu-ng-0.5.4-src.tar.gz
ps5/build.sh
```

Gebaut am 19.12.2026 ohne Docker in derselben Umgebung, die `ps5/Dockerfile` beschreibt: Rust 1.100.0 mit `rust-src` und dem
FreeBSD-11-Std-Patch (`ps5/prepare-rust-std.py`), clang/lld/llvm 19, PS5-Payload-SDK v0.50, Node 24 für die Weboberfläche,
Pfade `/work`, `/usr/local/rustup` und `CARGO_HOME=/work/target/ps5/cargo` wie im Abbild (in WSL mit bubblewrap statt Docker).
Ergebnis:

| Datei | Byte | SHA-256 |
|---|---:|---|
| `ps5-dump-forge_v0.7.0.elf` (Stufe 2, in `helloworld/`) | 21548912 | `3883d2d4d05fcd9d85f5d9954e6887afcf746bae548562018a19aa352362565c` |
| Stufe 1 (Selbstkopie im ELF) | 16371568 | `32cd14c90afeba899851e369ca38431595dff9a96c08656f8e8c883e5db55767` |

Geprüft: alle Rust-Tests des Workspace ohne die Desktop-App (658 bestanden, 0 fehlgeschlagen; darunter `runtime::tests` zur NG-Erkennung) und Forges `scripts/release-ps5.sh` (ELF64 PIE,
NEEDED-Liste, Weboberfläche eingebettet, Fassung 0.7.0, Selbstkopie byte-gleich zu Stufe 1; `llvm-readelf` direkt statt im
Container). Der Wächter `tests/test_forge_konsole_ng.py` hält fest, dass ELF und Selbstkopie die NG 0.5.4 byte-gleich
enthalten; am ELF der Freigabe (SHA-256 `f7d33b34ae368b5b9b5d4ab778d300d9230d6e62fcf9ae53e2c76bac6f547824`) findet er in
beiden die 0.5.1.

## Bei einer neuen Forge-Fassung

Holt der Knopf „Updates“ eine neuere Forge-Freigabe, legt er sie in den Einstellungsordner (`Werkzeug-Updates/helloworld`);
das Programm sendet dann die neuere Fassung – mit der NG, die deren Autor einkompiliert hat. Dasselbe gilt für Forges
eigenen Update-Knopf auf der Konsole: Er holt die Freigabe des Autors.

Wird eine neue Forge-Fassung oder eine neue NG eingespielt, schlägt `tests/test_forge_konsole_ng.py` an, solange die ELF
nicht die neueste NG mitbringt. Dann diesen Bau wiederholen (Skill `ps5-forge-ng-update`, `references/konsolen-elf.md`; oder
entfallen lassen, sobald Forge selbst die neueste NG mitbringt) und diesen Ordner nachführen.
