"""Zaehltexte in der Einzahl: "1 Datei geprueft" statt "1 Dateien geprueft".

Die Texte in ``i18n.STRINGS`` stehen in der Mehrzahl ("{n} Dateien geprueft") oder in einer Klammerform
("{n} Datei(en) geprueft"). :func:`anpassen` aendert die Vorlage VOR dem ``.format()``, und nur dort, wo ein
Platzhalter eine Anzahl traegt:

* Wert 1 (``1`` oder ``"1"``): Hauptwort, Beiwort und Verb stehen in der Einzahl.
* jede andere ganze Zahl: Klammerformen werden zur Mehrzahl ("2 Dateien"), sonst bleibt alles gleich.
* alles andere (Text, ``None``, Wahrheitswerte, Kommazahlen): Die Vorlage bleibt, wie sie ist.

Gezaehlt wird ein Wort nur von dem Platzhalter, der davor steht: Bei "{fertig} von {gesamt} Dateien" ist das
``gesamt``. Der Wert eines Pfads, Namens oder einer Fassung aendert deshalb nichts.

Zwei Teile: die **Regel** (Worttabellen je Sprache) und :data:`AUSNAHMEN` fuer Saetze, in denen das Verb weiter
hinten steht oder ein Wort davor mitgeht. Neue Texte brauchen meist nur ein Wort in den Tabellen;
``tests/test_einzahl.py`` nennt die Stelle, wenn eines fehlt.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from functools import lru_cache


def _tabelle(paare: str, gleich: str = "") -> dict[str, str]:
    """"Dateien=Datei; Pfade=Pfad" -> Woerterbuch Mehrzahl -> Einzahl; ``gleich``: in beiden Zahlen dasselbe Wort."""
    tabelle: dict[str, str] = {}
    for paar in filter(None, map(str.strip, paare.split(";"))):
        mehrzahl, _gleich, einzahl = paar.partition("=")
        tabelle[mehrzahl] = einzahl
    tabelle.update((wort, wort) for wort in map(str.strip, gleich.split(";")) if wort)
    return tabelle


#: Hauptwoerter je Sprache, Mehrzahl -> Einzahl. Beiwoerter VOR dem Hauptwort gehoeren mit zum Eintrag, weil ihre Endung
#: vom Geschlecht abhaengt ("unsignierte Programme" -> "unsigniertes Programm"). Unveraenderliche Woerter stehen als
#: zweite Liste dabei, damit die Regel das Verb dahinter findet ("{n} Ordner fehlen" -> "1 Ordner fehlt").
NOMEN: dict[str, dict[str, str]] = {
    "de": _tabelle(
        "Adressen=Adresse; Aktualisierungen=Aktualisierung; Altlasten=Altlast; angeforderten Funktionen=angeforderte Funktion; "
        "Auffälligkeiten=Auffälligkeit; Aufgaben=Aufgabe; Basispakete=Basispaket; Befunde=Befund; "
        "bereiten Einträgen=bereiten Eintrag; Bestandsdateien=Bestandsdatei; Bibliotheken=Bibliothek; Blöcke=Block; "
        "Blöcken=Block; Byte-Änderungen=Byte-Änderung; Bytes=Byte; Bänder=Band; Bändern=Band; Chunks=Chunk; Dateien=Datei; "
        "Dienste=Dienst; Diensten=Dienst; doppelte Pfad-Hashes=doppelter Pfad-Hash; Dumper-Kopien=Dumper-Kopie; "
        "Durchläufe=Durchlauf; Durchläufen=Durchlauf; Ebenen=Ebene; eigene Passwörter=eigenes Passwort; Einträge=Eintrag; "
        "Einträgen=Eintrag; Ergebnisse=Ergebnis; Ersatzbibliotheken=Ersatzbibliothek; Fassungen=Fassung; Funktionen=Funktion; "
        "Fäden=Faden; gepackte Dateien=gepackte Datei; gepackte Originale=gepacktes Original; Geräte=Gerät; "
        "Großbuchstaben oder Ziffern=Großbuchstabe oder Ziffer; Gruppen=Gruppe; Hinweise/Fehler=Hinweis/Fehler; Hinweise=Hinweis; "
        "Inodes=Inode; Kerne=Kern; Kernen=Kern; Kopien=Kopie; leere Ordner=leerer Ordner; "
        "liegengebliebene Temp-Ordner=liegengebliebener Temp-Ordner; lose Dateien=lose Datei; Metadaten-Blöcke=Metadaten-Block; "
        "Minuten=Minute; Namen=Name; Ordnerebenen=Ordnerebene; Ordnern=Ordner; Originale=Original; Packdateien=Packdatei; "
        "Pakete=Paket; Paketen=Paket; Patches=Patch; Pfade=Pfad; Pfaden=Pfad; PFSC-Blöcken=PFSC-Block; Programme=Programm; "
        "Prüfungen=Prüfung; PS4-Pakete=PS4-Paket; PS5-Pakete=PS5-Paket; Punkte=Punkt; Quelldateien=Quelldatei; Quellen=Quelle; "
        "Regeln=Regel; Segmente=Segment; Sekunden=Sekunde; Sicherungen=Sicherung; Spiele=Spiel; Spielen=Spiel; Stellen=Stelle; "
        "Stichproben=Stichprobe; Stubs=Stub; symbolische Verknüpfungen=symbolische Verknüpfung; Systemdateien=Systemdatei; "
        "Szenarien=Szenario; Teile=Teil; Teilen=Teil; temporäre Artefakte=temporäres Artefakt; Threads=Thread; "
        "TRP-Dateien=TRP-Datei; unsignierte Kopien=unsignierte Kopie; unsignierte Programme=unsigniertes Programm; "
        "Updates=Update; verlangten Funktionen=verlangte Funktion; verschachtelte Abbilder=verschachteltes Abbild; "
        "verschlüsselte Segmente=verschlüsseltes Segment; Versuche=Versuch; Versuchen=Versuch; Verzeichnisse=Verzeichnis; "
        "Verzeichnissen=Verzeichnis; Videos=Video; Warnungen=Warnung; weitere Befunde=weiterer Befund; "
        "weitere Zeilen=weitere Zeile; Werte=Wert; Zeilen=Zeile; Änderungen=Änderung",
        "Cluster; DLC; echte PS5; Fehler; Lesefehler; Ordner; Pixel; Scan-Ordner; Schlüssel; Suchordner; Titel; Zeichen"),
    "en": _tabelle(
        "addresses=address; attempts=attempt; backups=backup; base packages=base package; blocks=block; bytes=byte; "
        "capital letters or digits=capital letter or digit; characters=character; checks=check; chunks=chunk; clusters=cluster; "
        "compression threads=compression thread; cores=core; directories=directory; dumper copies=dumper copy; "
        "duplicate path hashes=duplicate path hash; empty folders=empty folder; encrypted segments=encrypted segment; "
        "entries=entry; errors=error; failures=failure; files=file; findings=finding; folder levels=folder level; folders=folder; "
        "games=game; groups=group; inodes=inode; layers=layer; levels=level; libraries=library; loose files=loose file; "
        "metadata blocks=metadata block; minutes=minute; missing functions=missing function; more findings=more finding; "
        "more lines=more line; names=name; nested images=nested image; notes=note; own passwords=own password; "
        "pack files=pack file; packaged files=packaged file; packages=package; packed files=packed file; "
        "packed originals=packed original; parts=part; paths=path; PFSC blocks=PFSC block; pixels=pixel; places=place; "
        "points=point; programs=program; PS5 packages=PS5 package; ready entries=ready entry; records=record; "
        "replacement libraries=replacement library; requested functions=requested function; required functions=required function; "
        "samples=sample; scan folders=scan folder; scenarios=scenario; seconds=second; services=service; "
        "source files=source file; sources=source; symbolic links=symbolic link; tasks=task; "
        "temporary artifacts=temporary artifact; threads=thread; titles=title; unsigned copies=unsigned copy; "
        "unsigned programs=unsigned program; updates=update; values=value; volumes=volume; warnings=warning",
        "actual PS5; DLC"),
    "es": _tabelle(
        "actualizaciones=actualización; archivos de pack eliminados=archivo de pack eliminado; "
        "archivos o carpetas=archivo o carpeta; archivos=archivo; artefactos=artefacto; avisos=aviso; bibliotecas=biblioteca; "
        "bloques=bloque; bytes=byte; caracteres=carácter; carpetas=carpeta; chunks=chunk; clústeres=clúster; "
        "comprobaciones=comprobación; contraseñas=contraseña; copias del dumper omitidas=copia del dumper omitida; copias=copia; "
        "direcciones=dirección; directorios=directorio; elementos ilegibles=elemento ilegible; elementos=elemento; "
        "enlaces=enlace; entradas listas seleccionadas=entrada lista seleccionada; entradas=entrada; errores=error; "
        "escenarios=escenario; fuentes=fuente; funciones=función; grupos=grupo; hallazgos=hallazgo; hashes=hash; hilos=hilo; "
        "imágenes=imagen; inodos=inodo; intentos=intento; juegos=juego; lugares=lugar; líneas=línea; "
        "mayúsculas o cifras=mayúscula o cifra; mayúsculas=mayúscula; minutos=minuto; muestras=muestra; niveles=nivel; "
        "nombres=nombre; núcleos=núcleo; originales=original; orígenes=origen; paquetes=paquete; partes=parte; "
        "programas=programa; puntos=punto; píxeles=píxel; rutas=ruta; segmentos=segmento; segundos=segundo; servicios=servicio; "
        "tareas=tarea; títulos=título; valores=valor; veces=vez; volúmenes=volumen",
        "DLC"),
    "it": _tabelle(
        "aggiornamenti=aggiornamento; artefatti=artefatto; avvisi=avviso; blocchi=blocco; campioni=campione; caratteri=carattere; "
        "cartelle=cartella; collegamenti=collegamento; copie del dumper omesse=copia del dumper omessa; copie=copia; "
        "elementi=elemento; errori=errore; file di pack rimossi=file di pack rimosso; file o cartelle=file o cartella; "
        "fonti=fonte; funzioni=funzione; giochi=gioco; gruppi=gruppo; immagini=immagine; indirizzi=indirizzo; librerie=libreria; "
        "livelli=livello; maiuscole o cifre=maiuscola o cifra; maiuscole=maiuscola; minuti=minuto; nomi=nome; "
        "originali=originale; origini=origine; pacchetti=pacchetto; parti=parte; percorsi=percorso; programmi=programma; "
        "PS5 reali=PS5 reale; punti=punto; righe=riga; risultati=risultato; scenari=scenario; secondi=secondo; segmenti=segmento; "
        "servizi=servizio; tentativi=tentativo; titoli=titolo; valori=valore; verifiche=verifica; "
        "voci pronte selezionate=voce pronta selezionata; voci=voce; volte=volta; volumi=volume",
        "attività; backup; byte; chunk; cluster; core; directory; DLC; file; hash; inode; password; patch; pixel; record; stub; "
        "thread; video"),
    "fr": _tabelle(
        "adresses=adresse; artefacts=artefact; autres constats=autre constat; autres lignes=autre ligne; "
        "bibliothèques=bibliothèque; blocs=bloc; caractères=caractère; chemins=chemin; chunks=chunk; clusters=cluster; "
        "copies du dumper omises=copie du dumper omise; copies=copie; cœurs=cœur; dossiers=dossier; endroits=endroit; "
        "enregistrements=enregistrement; entrées prêtes sélectionnées=entrée prête sélectionnée; entrées=entrée; erreurs=erreur; "
        "fichiers de pack supprimés=fichier de pack supprimé; fichiers ou dossiers=fichier ou dossier; "
        "fichiers source=fichier source; fichiers=fichier; fonctions=fonction; groupes=groupe; hachages=hachage; images=image; "
        "inodes=inode; jeux=jeu; liens=lien; lignes=ligne; majuscules ou chiffres=majuscule ou chiffre; majuscules=majuscule; "
        "minutes=minute; mises à jour=mise à jour; mots de passe=mot de passe; niveaux=niveau; noms=nom; octets=octet; "
        "originaux=original; paquets=paquet; parties=partie; pixels=pixel; points=point; programmes=programme; "
        "remarques=remarque; répertoires=répertoire; scénarios=scénario; secondes=seconde; segments=segment; services=service; "
        "sources=source; tentatives=tentative; threads=thread; titres=titre; tâches=tâche; valeurs=valeur; "
        "vérifications=vérification; véritables PS5=véritable PS5; échantillons=échantillon; éléments=élément",
        "DLC; fois"),
}

#: Was unmittelbar hinter dem Gezaehlten steht und sich mit ihm richtet: Verbformen, in es/it/fr auch das angeglichene
#: Mittel- und Beiwort. Mehrere Woerter hintereinander werden der Reihe nach angepasst ("archivos sueltos copiados").
FOLGE: dict[str, dict[str, str]] = {
    "de": _tabelle(
        "bleiben=bleibt; brauchen=braucht; enden=endet; enthalten=enthält; fehlen=fehlt; gehen=geht; gehören=gehört; haben=hat; "
        "kommen=kommt; konnten=konnte; können=kann; lassen=lässt; laufen=läuft; liegen=liegt; ließen=ließ; müssen=muss; "
        "passen=passt; sind=ist; sollen=soll; sprechen=spricht; stammen=stammt; standen=stand; stehen=steht; tragen=trägt; "
        "unterscheiden=unterscheidet; verlangen=verlangt; waren=war; weichen=weicht; werden=wird; wurden=wurde"),
    "en": _tabelle(
        "are=is; contain=contains; differ=differs; do=does; exist=exists; fail=fails; have=has; lie=lies; "
        "no longer exist=no longer exists; now exist=now exists; remain=remains; sit=sits; speak=speaks; stay=stays; were=was"),
    "es": _tabelle(
        "actualizados=actualizado; ajustadas=ajustada; analizados=analizado; anidadas=anidada; asignados=asignado; "
        "añadidas=añadida; cambiados=cambiado; cargadas=cargada; cifrados=cifrado; comparados=comparado; compartidos=compartido; "
        "comprobados=comprobado; confirmados=confirmado; contados=contado; contienen=contiene; copiados=copiado; "
        "descomprimidos=descomprimido; difieren=difiere; disponibles=disponible; duplicados=duplicado; eliminados=eliminado; "
        "empaquetados=empaquetado; encontrados=encontrado; enviados=enviado; estaban=estaba; están=está; fallaron=falló; "
        "fallidos=fallido; faltan=falta; firmados=firmado; guardadas=guardada; ilegibles=ilegible; indexados=indexado; "
        "iniciados=iniciado; instalados=instalado; integradas=integrada; legibles=legible; leídos=leído; "
        "lo desaconsejan=lo desaconseja; medidos=medido; no accesibles=no accesible; no existen=no existe; "
        "no legibles=no legible; no se pudieron=no se pudo; no son=no es; omitidas=omitida; omitidos=omitido; "
        "permanecen=permanece; propias=propia; quedan=queda; rebajados=rebajado; reducidas=reducida; registrados=registrado; "
        "renombrados=renombrado; requeridas=requerida; restaurados=restaurado; se diferencian=se diferencia; "
        "se reducirán=se reducirá; simbólicos=simbólico; solicitadas=solicitada; solo se diferencian=solo se diferencia; son=es; "
        "sueltos=suelto; superadas=superada; temporales=temporal; tienen=tiene; tomadas=tomada; vacías=vacía; "
        "verificados=verificado; vistos=visto; ya estaban=ya estaba"),
    "it": _tabelle(
        "abbassati=abbassato; acquisiti=acquisito; aggiornati=aggiornato; aggiunte=aggiunta; analizzati=analizzato; "
        "annidate=annidata; annidati=annidato; avviati=avviato; caricate=caricata; caricati=caricato; cifrati=cifrato; "
        "condivisi=condiviso; confermati=confermato; contati=contato; contengono=contiene; controllati=controllato; "
        "copiati=copiato; declassati=declassato; decompressi=decompresso; differiscono=differisce; disponibili=disponibile; "
        "duplicati=duplicato; eliminati=eliminato; erano=era; estratti=estratto; firmati=firmato; hanno=ha; ignorati=ignorato; "
        "illeggibili=illeggibile; impacchettati=impacchettato; impostati=impostato; indicizzati=indicizzato; "
        "installati=installato; integrate=integrata; invariati=invariato; inviati=inviato; letti=letto; "
        "lo sconsigliano=lo sconsiglia; mancanti=mancante; misurate=misurata; modificate=modificata; modificati=modificato; "
        "non esistono=non esiste; non firmate=non firmata; non firmati=non firmato; non leggibili=non leggibile; "
        "non pacchettizzati=non pacchettizzato; non raggiungibili=non raggiungibile; non riusciti=non riuscito; non sono=non è; "
        "omesse=omessa; pacchettizzati=pacchettizzato; proprie=propria; restano=resta; richieste=richiesta; ricreati=ricreato; "
        "rilevati=rilevato; rimossi=rimosso; rinominati=rinominato; ripristinati=ripristinato; saltati=saltato; salvate=salvata; "
        "sciolti=sciolto; si trovano=si trova; simbolici=simbolico; sono=è; sostitutive=sostitutiva; superate=superata; "
        "temporanei=temporaneo; trovate=trovata; trovati=trovato; verificati=verificato; verranno=verrà; visti=visto; "
        "vuote=vuota; vuoti=vuoto"),
    "fr": _tabelle(
        "abaissés=abaissé; analysés=analysé; chargées=chargée; chiffrés=chiffré; comparés=comparé; comptés=compté; "
        "confirmés=confirmé; contiennent=contient; copiées=copiée; copiés=copié; demandées=demandée; diffèrent=diffère; "
        "disponibles=disponible; décompressés=décompressé; démarrés=démarré; dépassent=dépasse; empaquetés=empaqueté; "
        "enregistrés=enregistré; envoyés=envoyé; extraits=extrait; figuraient=figurait; ignorés=ignoré; illisibles=illisible; "
        "imbriquées=imbriquée; inaccessibles=inaccessible; inchangés=inchangé; indexés=indexé; intégrées=intégrée; lus=lu; "
        "manquantes=manquante; manquants=manquant; manquent=manque; mesurées=mesurée; modifiés=modifié; n'existent=n'existe; "
        "n'ont pas pu être restaurés=n'a pas pu être restauré; n'ont pas pu être sauvegardés=n'a pas pu être sauvegardé; "
        "n'ont pas pu être supprimés=n'a pas pu être supprimé; n'ont pas pu=n'a pas pu; ne contiennent=ne contient; "
        "ne diffèrent=ne diffère; ne sont=n'est; non empaquetés=non empaqueté; non signées=non signée; non signés=non signé; "
        "nécessaires=nécessaire; omises=omise; ont été envoyés=a été envoyé; ont=a; partagés=partagé; personnels=personnel; "
        "recensés=recensé; renommés=renommé; requises=requise; restaurés=restauré; restent=reste; réglés=réglé; réussies=réussie; "
        "réussites=réussite; s'y opposent=s'y oppose; se trouvent=se trouve; seront abaissés=sera abaissé; signés=signé; "
        "sont=est; supprimés=supprimé; symboliques=symbolique; séparés=séparé; temporaires=temporaire; trouvées=trouvée; "
        "trouvés=trouvé; vides=vide; vus=vu; vérifiés=vérifié; étaient=était"),
}

#: Was unmittelbar VOR der Zahl steht und mit ihr geht ("Im Abbild liegen {n} Dateien", "Se copiaron {n} archivos").
VORHER: dict[str, dict[str, str]] = {
    "de": _tabelle(
        "bleiben=bleibt; fehlen=fehlt; liegen=liegt; sind=ist; stehen=steht; waren=war; werden=wird; wurden=wurde"),
    "en": _tabelle(
        "are=is; were=was"),
    "es": _tabelle(
        "Faltan en la carpeta=Falta en la carpeta; Faltan=Falta; faltan=falta; las=la; los=el; quedan=queda; "
        "Se copiaron=Se copió; Se eliminaron=Se eliminó; se eliminaron=se eliminó; Se empaquetan=Se empaqueta; "
        "Se encontraron=Se encontró; se encontraron=se encontró; se esperaban=se esperaba; se extrajeron=se extrajo; "
        "se leen de nuevo=se lee de nuevo; se necesitan=se necesita; Se omitieron=Se omitió; "
        "se pudieron eliminar=se pudo eliminar; se pudieron guardar=se pudo guardar; se pudieron restaurar=se pudo restaurar; "
        "supera los=supera; supere los=supere; sus=su; unos=aprox."),
    "it": _tabelle(
        "ci sono solo=c'è solo; ci sono=c'è; Copiate=Copiata; dei suoi=del suo; estratti=estratto; i suoi=il suo; "
        "Mancano ancora=Manca ancora; mancano ancora=manca ancora; Mancano nella cartella=Manca nella cartella; Mancano=Manca; "
        "mancano=manca; previsti=previsto; restano=resta; Rimosse=Rimossa; servono=serve; Sono presenti=È presente; sono=è; "
        "sotto i=sotto; supera i=supera; Trovate=Trovata; Trovati=Trovato; vengono riletti=viene riletto"),
    "fr": _tabelle(
        "des=de; manquent=manque; restent=reste; ses=son"),
}

#: Klammer- und Schraegstrichformen, die sich nicht aus der Schreibweise ergeben: Text -> (Einzahl, Mehrzahl).
#: Alles Regelmaessige - "Datei(en)", "file(s)", "pacchetto/i", "libreria/e" - loest :func:`_klammerform` auf.
KLAMMERN: dict[str, dict[str, tuple[str, str]]] = {
    "de": {
        "Band/Bänder": ("Band", "Bänder"),
        "Band/Bändern": ("Band", "Bändern"),
        "Block/Blöcke": ("Block", "Blöcke"),
        "Durchlauf/Durchläufen": ("Durchlauf", "Durchläufen"),
        "Eintrag/Einträge": ("Eintrag", "Einträge"),
        "gepackte Original(e)": ("gepacktes Original", "gepackte Originale"),
        "leer gewordene(r) Ordner": ("leer gewordener Ordner", "leer gewordene Ordner"),
        "nummerierte(s) Teil(e)": ("nummeriertes Teil", "nummerierte Teile"),
        "symbolische Verknüpfung(en), Junction(s) oder Reparsepunkt(e)":
            ("symbolische Verknüpfung, Junction oder Reparsepunkt",
             "symbolische Verknüpfungen, Junctions oder Reparsepunkte"),
    },
    "en": {
        "entr(y/ies)": ("entry", "entries"),
        "entry/entries": ("entry", "entries"),
        "irregularity(ies)": ("irregularity", "irregularities"),
        "issue(s)/error(s)": ("issue/error", "issues/errors"),
        "librar(ies)": ("library", "libraries"),
        "library/ies": ("library", "libraries"),
        "library/libraries": ("library", "libraries"),
        "symbolic link(s), junction(s) or reparse point(s)":
            ("symbolic link, junction or reparse point", "symbolic links, junctions or reparse points"),
    },
    "es": {
        "archivo(s) del conjunto (manifiesto, sumas de comprobación, volúmenes) eliminado(s)":
            ("archivo del conjunto (manifiesto, sumas de comprobación, volúmenes) eliminado",
             "archivos del conjunto (manifiesto, sumas de comprobación, volúmenes) eliminados"),
        "aviso(s)/error(es)": ("aviso/error", "avisos/errores"),
        "dirección(es)": ("dirección", "direcciones"),
        "enlace(s) simbólico(s), junction(s) o punto(s) de reanálisis":
            ("enlace simbólico, junction o punto de reanálisis", "enlaces simbólicos, junctions o puntos de reanálisis"),
        "función(es)": ("función", "funciones"),
        "origen(es)": ("origen", "orígenes"),
        "que ha(n) quedado vacía(s)": ("que ha quedado vacía", "que han quedado vacías"),
        "versión(es)": ("versión", "versiones"),
        "versión(es) con download0.dat encontrada(s)":
            ("versión con download0.dat encontrada", "versiones con download0.dat encontradas"),
        "versión(es) con y2jb_update.zip encontrada(s)":
            ("versión con y2jb_update.zip encontrada", "versiones con y2jb_update.zip encontradas"),
        "volumen(es)": ("volumen", "volúmenes"),
    },
    "it": {
        "blocco/blocchi": ("blocco", "blocchi"),
        "chiave/chiavi": ("chiave", "chiavi"),
        "gioco/giochi": ("gioco", "giochi"),
        "gioco/i": ("gioco", "giochi"),
        "libreria/librerie": ("libreria", "librerie"),
        "modifica/che": ("modifica", "modifiche"),
        "modifica/modifiche": ("modifica", "modifiche"),
        "versione/i con download0.dat trovata/e":
            ("versione con download0.dat trovata", "versioni con download0.dat trovate"),
        "versione/i con y2jb_update.zip trovata/e":
            ("versione con y2jb_update.zip trovata", "versioni con y2jb_update.zip trovate"),
        "voce/voci": ("voce", "voci"),
    },
    "fr": {
        "bibliothèque(s) de FW{fw} copiée(s)": ("bibliothèque de FW{fw} copiée", "bibliothèques de FW{fw} copiées"),
        "fichier(s) de l'ensemble (manifeste, sommes de contrôle, volumes) supprimé(s)":
            ("fichier de l'ensemble (manifeste, sommes de contrôle, volumes) supprimé",
             "fichiers de l'ensemble (manifeste, sommes de contrôle, volumes) supprimés"),
        "lien(s) symbolique(s), jonction(s) ou point(s) d’analyse":
            ("lien symbolique, jonction ou point d’analyse", "liens symboliques, jonctions ou points d’analyse"),
        "original/originaux": ("original", "originaux"),
        "remarque(s)/erreur(s)": ("remarque/erreur", "remarques/erreurs"),
        "version(s) avec download0.dat trouvée(s)":
            ("version avec download0.dat trouvée", "versions avec download0.dat trouvées"),
        "version(s) avec y2jb_update.zip trouvée(s)":
            ("version avec y2jb_update.zip trouvée", "versions avec y2jb_update.zip trouvées"),
    },
}

#: Platzhalter, hinter denen auch ohne Hauptwort gezaehlt wird: "{anzahl} fehlen", "{skipped} omitidos". Fuer alle
#: anderen braucht es das Hauptwort - sonst aenderte "bei {fassung} bleiben" oder "auf {ordner} liegen" mit.
ZAEHLNAMEN = frozenset(("aktuell", "anzahl", "count", "failed", "fehlend", "fehler", "funde", "installiert", "loose", "n",
                        "patched", "pending", "skipped", "sichtbar"))
#: Platzhalter, die nie eine Anzahl tragen, auch wenn ein Hauptwort folgt: "{engine} titles", "scenario {nr} names chunk 3".
KEINE_ZAEHLER = frozenset(("engine", "nr", "nummer"))

#: Saetze, in denen die Regel nicht reicht: Schluessel -> Sprache -> Platzhalter -> ((alt, neu), ...). Die Ersetzungen
#: gelten, wenn der Platzhalter 1 ist, und kommen zur Regel dazu; an derselben Stelle haben sie Vorrang. "alt" steht genau
#: einmal in der Vorlage - die gleichbleibenden Woerter dienen nur dazu, die Stelle eindeutig zu machen. Ein Paar mit
#: zweimal demselben Wort nimmt die Stelle von der Regel aus ("inode {n} points at": "points" ist hier das Verb).
AUSNAHMEN: dict[str, dict[str, dict[str, tuple[tuple[str, str], ...]]]] = {
    "ampr.update_geholt": {
        "de": {"anzahl": (("sie stehen", "sie steht"),)},
        "en": {"anzahl": (("they now appear", "it now appears"),)},
        "es": {"anzahl": (("ahora aparecen", "ahora aparece"),)},
        "it": {"anzahl": (("ora compaiono", "ora compare"),)},
        "fr": {"anzahl": (("ils apparaissent", "il apparaît"),)},
    },
    "main.integrate_dlc_ini_angelegt": {
        "de": {"count": (("sie stammen", "er stammt"),)},
        "en": {"count": (("check them - they come", "check it - it comes"),)},
        "es": {"count": (("Revíselas: proceden", "Revísela: procede"),)},
        "it": {"count": (("Controllale: provengono", "Controllala: proviene"),)},
        "fr": {"count": (("Vérifiez-les", "Vérifiez-la"), ("elles viennent", "elle vient"))},
    },
    "ampr_index.log_done": {
        "es": {"count": (("escritos en", "escrito en"),)},
        "it": {"count": (("scritti in", "scritto in"),)},
        "fr": {"count": (("écrits dans", "écrit dans"),)},
    },
    "ampr_index.log_dupes": {
        "es": {"count": (("ruta duplicados", "ruta duplicado"),)},
        "it": {"count": (("percorso duplicati", "percorso duplicato"),)},
    },
    "remote_ini.status_entries_loaded_forced": {
        "de": {"forced": (("Fassung bleiben", "Fassung bleibt"),)},
        "en": {"forced": (("revision stay", "revision stays"),)},
        "es": {"forced": (("permanecen predeterminados", "permanece predeterminado"),)},
        "it": {"forced": (("rimangono predefiniti", "rimane predefinito"),)},
        "fr": {"forced": (("restent prédéfinies", "reste prédéfinie"),)},
    },
    "streaming.frage_mehrere": {
        "de": {"anzahl": (("Betroffen sind", "Betroffen ist"),)},
        "en": {"anzahl": (("games are", "games is"),)},
        "it": {"anzahl": (("Sono interessati", "È interessato"),)},
        "fr": {"anzahl": (("sont concernés", "est concerné"),)},
    },
    "library.status_initial": {
        "es": {"count": (("escaneo guardadas", "escaneo guardada"),)},
        "it": {"count": (("scansione salvate", "scansione salvata"), ("ancora scansionate", "ancora scansionata"))},
        "fr": {"count": (("d'analyse enregistrés", "d'analyse enregistré"), ("encore analysés", "encore analysé"))},
    },
    "library.ordner_verschwunden": {
        "de": {"anzahl": (("sie wurden", "er wurde"),)},
        "en": {"anzahl": (("and were", "and was"),)},
        "es": {"anzahl": (("no existen", "no existe"), ("se omitieron", "se omitió"))},
        "it": {"anzahl": (("non esistono più e sono state ignorate", "non esiste più ed è stata ignorata"),)},
        "fr": {"anzahl": (("n'existent plus et ont été ignorés", "n'existe plus et a été ignoré"),)},
    },
    "batch.skipped_summary": {
        "de": {"count": (("vorlagen", "vorlag"),)},
        "en": {"count": (("they were", "it was"),)},
        "es": {"count": (("ya estaban", "ya estaba"),)},
    },
    "batch.skipped_summary_namensgleich": {
        "en": {"count": (("their result", "its result"), ("Convert them", "Convert it"), ("into their own", "into its own"))},
        "es": {"count": (("Conviértalos", "Conviértalo"),)},
        "it": {"count": (("Convertile", "Convertila"),)},
        "fr": {"count": (("leur résultat", "son résultat"), ("Convertissez-les", "Convertissez-la"))},
    },
    "temp.groesse_abweichend": {
        "es": {"erhalten": (("se obtuvieron", "se obtuvo"),)},
        "it": {"erhalten": (("ottenuti", "ottenuto"),)},
    },
    "ufs2_extract.incomplete_found": {
        "de": {"count": (("oder sind", "oder ist"), ("sie werden", "sie wird"))},
        "en": {"count": (("retrying them", "retrying it"),)},
        "es": {
            "count": (("Faltan o están incompletos", "Falta o está incompleto"),
                      ("se recuperan uno por uno", "se recupera por separado")),
        },
        "it": {"count": (("o incompleti – vengono recuperati", "o incompleto – viene recuperato"),)},
        "fr": {"count": (("ils sont récupérés", "il est récupéré"),)},
    },
    "ufs2_extract.names_unsafe": {
        "de": {"count": (("lassen sich", "lässt sich"), ("Sie bekämen", "Er bekäme"), ("oder landeten", "oder landete"))},
        "en": {"count": (("They would", "It would"),)},
        "es": {
            "count": (("imagen no se pueden", "imagen no se puede"), ("recibirían otro", "recibiría otro"),
                      ("o acabarían", "o acabaría")),
        },
        "it": {
            "count": (("non possono essere scritti", "non può essere scritto"), ("Lì riceverebbero", "Lì riceverebbe"),
                      ("o finirebbero", "o finirebbe")),
        },
        "fr": {
            "count": (("ne peuvent pas être écrits tels quels", "ne peut pas être écrit tel quel"),
                      ("Ils y recevraient", "Il y recevrait"), ("se retrouveraient", "se retrouverait")),
        },
    },
    "ufs2_extract.names_collide": {
        "de": {"count": (("Abbild unterscheiden", "Abbild unterscheidet"), ("würde sie", "würde beide"))},
        "en": {"count": (("image differ", "image differs"), ("map them", "map both"))},
        "es": {"count": (("se diferencian", "se diferencia"), ("Windows los asignaría", "Windows asignaría ambos"))},
        "it": {"count": (("differiscono solo", "differisce solo"), ("Windows li assocerebbe", "Windows assocerebbe entrambi"))},
        "fr": {
            "count": (("ne diffèrent que", "ne diffère que"),
                      ("Windows les ferait correspondre", "Windows ferait correspondre les deux")),
        },
    },
    "ufs2_extract.incomplete_failed": {
        "de": {"count": (("fehlen weiterhin", "fehlt weiterhin"),)},
        "en": {"count": (("files are", "files is"),)},
        "es": {"count": (("siguen faltando", "sigue faltando"),)},
        "fr": {"count": (("manquent encore", "manque encore"),)},
    },
    "ufs2_extract.complete": {
        "de": {"count": (("bestätigt: alle", "bestätigt: die"), ("Abbilds liegen", "Abbilds liegt"))},
        "en": {"count": (("all", "the"), ("image are", "image is"))},
        "es": {"count": (("los {count} archivos de la imagen están", "el único archivo de la imagen ({count}) está"),)},
        "it": {"count": (("tutti i {count} file dell'immagine sono", "l'unico file dell'immagine ({count}) è"),)},
        "fr": {"count": (("les {count} fichiers de l'image se trouvent", "le seul fichier de l'image ({count}) se trouve"),)},
    },
    "downloads.batch_summary": {
        "fr": {"neu": (("récupérées", "récupérée"),)},
    },
    "ftp.fehler.pkg_endrahmen": {
        "de": {"n": (("gesendet wurden", "gesendet wurde"),)},
        "es": {"n": (("se enviaron", "se envió"),)},
        "it": {"n": (("ne sono stati inviati", "ne è stato inviato"),)},
    },
    "exfat.fehler.namen_kollidieren": {
        "de": {"count": (("Abbild unterscheiden", "Abbild unterscheidet"), ("würde sie", "würde beide"))},
        "en": {"count": (("image differ", "image differs"), ("merge them", "merge both"))},
        "es": {"count": (("se diferencian", "se diferencia"), ("Windows los fusionaría", "Windows fusionaría ambos"))},
        "it": {"count": (("differiscono solo", "differisce solo"), ("Windows li unirebbe", "Windows unirebbe entrambi"))},
        "fr": {"count": (("ne diffèrent que", "ne diffère que"), ("Windows les fusionnerait", "Windows fusionnerait les deux"))},
    },
    "exfat.fehler.namen_gekuerzt": {
        "de": {"count": (("Abbild enden", "Abbild endet"), ("würde sie", "würde ihn"))},
        "en": {"count": (("image end", "image ends"), ("rename them", "rename it"))},
        "es": {"count": (("terminan en", "termina en"), ("los cambiaría", "lo cambiaría"))},
        "it": {"count": (("terminano con", "termina con"), ("li rinominerebbe", "lo rinominerebbe"))},
        "fr": {"count": (("se terminent", "se termine"), ("les renommerait", "le renommerait"))},
    },
    "backport.log_libs_skipped": {
        "es": {"count": (("no son", "no es"),)},
        "it": {"count": (("librerie ignorati", "librerie ignorato"),)},
    },
    "backport.log_libs_unnoetig": {
        "en": {"count": (("import them", "import it"),)},
        "es": {"count": (("no instaladas", "no instalada"), ("no las importa", "no la importa"))},
        "it": {"count": (("non installate", "non installata"), ("non le importa", "non la importa"))},
        "fr": {"count": (("ne les important", "ne l'important"),)},
    },
    "backport.folder_nachkorrigiert": {
        "de": {"anzahl": (("und wurden", "und wurde"), ("sie liegen", "sie liegt"))},
        "en": {"anzahl": (("they are", "it is"),)},
        "es": {"anzahl": (("se corrigieron; también están", "se corrigió; también está"),)},
        "it": {
            "anzahl": (("erano già abbassati e sono stati solo corretti; si trovano", "era già abbassato ed è stato solo corretto; si trova"),),
        },
        "fr": {
            "anzahl": (("étaient déjà abaissés et ont seulement été corrigés", "était déjà abaissé et a seulement été corrigé"),
                       ("ils se trouvent", "il se trouve")),
        },
    },
    "ps4dib.nicht_ps4_header": {
        "de": {"anzahl": (("keine PS4-Pakete", "kein PS4-Paket"), ("und werden", "und wird"))},
        "en": {"anzahl": (("not PS4 packages", "not a PS4 package"), ("and are", "and is"))},
        "es": {"anzahl": (("son paquetes PS4", "es un paquete PS4"), ("se omiten", "se omite"))},
        "it": {"anzahl": (("sono pacchetti PS4", "è un pacchetto PS4"), ("vengono ignorati", "viene ignorato"))},
        "fr": {"anzahl": (("ne sont pas des paquets PS4", "n'est pas un paquet PS4"), ("et sont ignorés", "et est ignoré"))},
    },
    "ps4dib.status_mit_fehlern": {
        "de": {"fehler": (("Aufgaben sind", "Aufgaben ist"),)},
        "es": {"fehler": (("fallaron", "falló"),)},
        "it": {"fehler": (("non sono riuscite", "non è riuscita"),)},
        "fr": {"fehler": (("ont échoué", "a échoué"),)},
    },
    "ps4pkg.ps5_packages": {
        "de": {"anzahl": (("Sie bleiben", "Es bleibt"),)},
        "en": {"anzahl": (("They are", "It is"),)},
        "es": {"anzahl": (("Quedan sin", "Queda sin"),)},
        "it": {"anzahl": (("Restano esclusi", "Resta escluso"),)},
        "fr": {"anzahl": (("Ils ne sont pas pris", "Il n'est pas pris"),)},
    },
    "ps4pkg.and_more": {
        "de": {"anzahl": (("{anzahl} weitere", "{anzahl} weiteres"),)},
        "it": {"anzahl": (("altri {anzahl}", "{anzahl} altro"),)},
    },
    "ps4pkg.rejected_header": {
        "de": {"anzahl": (("Sie fehlen", "Es fehlt"),)},
        "en": {"anzahl": (("They are", "It is"),)},
        "es": {"anzahl": (("faltan en", "falta en"),)},
        "it": {"anzahl": (("Per questo mancano", "Per questo manca"),)},
        "fr": {"anzahl": (("Ils sont donc absents", "Il est donc absent"),)},
    },
    "amprgen.scan_found": {
        "es": {"count": (("son PS5 reales", "es una PS5 real"),)},
    },
    "backport.korr_stub_summe": {
        "es": {"anzahl": (("que faltaban", "que faltaba"),)},
    },
    "backport.coverage_line": {
        "es": {"verlangt": (("requeridas", "requerida"),)},
        "it": {"verlangt": (("richieste", "richiesta"),)},
        "fr": {"verlangt": (("requises", "requise"),)},
    },
    "backport.coverage_ok": {
        "de": {"verlangt": (("alle", "die"),)},
        "en": {"verlangt": (("all", "the"),)},
        "es": {
            "verlangt": (("están presentes todas las {verlangt} funciones requeridas", "está presente la única función requerida ({verlangt})"),),
        },
        "it": {
            "verlangt": (("tutte le {verlangt} funzioni richieste sono presenti", "l'unica funzione richiesta ({verlangt}) è presente"),),
        },
        "fr": {
            "verlangt": (("les {verlangt} fonctions requises sont toutes présentes", "la seule fonction requise ({verlangt}) est présente"),),
        },
    },
    "backport.log_fw_analyse_kopiert": {
        "es": {"kopiert": (("copiadas a", "copiada a"),)},
        "it": {"kopiert": (("copiate in", "copiata in"),)},
    },
    "status.kopiert_fortschritt": {
        "it": {"dateien": (("Copiati", "Copiato"),)},
    },
    "backport.log_libs": {
        "fr": {"count": (("copiées vers", "copiée vers"),)},
    },
    "ps5pkg.log_ordner_verknuepfungen": {
        "en": {"anzahl": (("remove them", "remove it"),)},
        "es": {"anzahl": (("elimínelos", "elimínelo"),)},
        "it": {"anzahl": (("rimuoverli", "rimuoverlo"),)},
        "fr": {"anzahl": (("supprimez-les", "supprimez-le"),)},
    },
    "ps5pkg.forge_pruefsummen_beim_schreiben": {
        "de": {"n": (("gelesen wurden, werden", "gelesen wurde, wird"),)},
        "en": {"n": (("that were", "that was"),)},
        "es": {"n": (("se leyeron enteros", "se leyó entero"),)},
        "it": {"n": (("non sono stati letti", "non è stato letto"),)},
        "fr": {"n": (("n'ont pas été lus", "n'a pas été lu"), ("sont relus", "est relu"))},
    },
    "ps5pkg.forge_ffpfsc_geschrieben": {
        "es": {"n": (("que contienen", "que contiene"),)},
        "it": {"n": (("che contengono", "che contiene"),)},
    },
    "ps5pkg.forge_index_grund_zu_gross": {
        "de": {"grenze": (("mehr als die", "mehr als das"), ("die für", "das für"), ("gelesen werden", "gelesen wird"))},
        "es": {"grenze": (("los {grenze} bytes que se leen", "el único byte ({grenze}) que se lee"),)},
        "it": {"grenze": (("più dei {grenze} byte letti", "più dell'unico byte ({grenze}) letto"),)},
        "fr": {"grenze": (("que les {grenze} octets lus", "que le seul octet ({grenze}) lu"),)},
    },
    "ps5pkg.forge_abbild_grund_ufs2_block": {
        "en": {"n": (("points", "points"),)},
    },
    "ps5pkg.forge_abbild_grund_exfat_cluster_ausserhalb": {
        "de": {"grenze": (("außerhalb der", "außerhalb des"), ("Cluster des", "Clusters des"))},
        "es": {"grenze": (("de los {grenze} clústeres del volumen", "del único clúster ({grenze}) del volumen"),)},
        "it": {"grenze": (("fuori dai {grenze} cluster del volume", "fuori dall'unico cluster ({grenze}) del volume"),)},
        "fr": {"grenze": (("hors des {grenze} clusters du volume", "hors du seul cluster ({grenze}) du volume"),)},
    },
    "ps5pkg.forge_abbild_grund_exfat_ordner_zu_gross": {
        "de": {"grenze": (("als seine", "als sein"),)},
    },
    "ps5pkg.forge_check_quellhashes_bau": {
        "de": {"gleich": (("Paket sind", "Paket ist"),), "alle": (("Paket sind", "Paket ist"),)},
        "en": {"gleich": (("files are", "files is"),)},
        "es": {"gleich": (("paquete son", "paquete es"), ("byte los del", "byte el del"))},
        "it": {"gleich": (("pacchetto sono", "pacchetto è"), ("byte quelli", "byte quello"))},
        "fr": {"gleich": (("sont octet pour octet ceux", "est octet pour octet celui"),)},
    },
    "ps5pkg.forge_check_quellhashes": {
        "de": {"gleich": (("Paket sind", "Paket ist"),), "alle": (("Paket sind", "Paket ist"),)},
        "en": {"gleich": (("files are", "files is"),)},
        "es": {"gleich": (("paquete son", "paquete es"), ("byte los del", "byte el del"))},
        "it": {"gleich": (("pacchetto sono", "pacchetto è"), ("byte quelli", "byte quello"))},
        "fr": {"gleich": (("sont octet pour octet ceux", "est octet pour octet celui"),)},
    },
    "ps5pkg.forge_pruefpunkt_letzte_gruppe": {
        "de": {"meta": (("als ihre", "als ihr"),)},
    },
    "ps5pkg.forge_pruefpunkt_container": {
        "es": {"n": (("almacenados en", "almacenado en"),)},
        "it": {"n": (("memorizzati in", "memorizzato in"),)},
        "fr": {"n": (("stockés dans", "stocké dans"),)},
    },
    "ps5pkg.forge_check_quellhashes_bau_mehr": {
        "de": {"gleich": (("Paket sind", "Paket ist"),), "alle": (("Paket sind", "Paket ist"),)},
        "en": {"gleich": (("files are", "files is"),)},
        "es": {"gleich": (("paquete son", "paquete es"), ("byte los del", "byte el del"))},
        "it": {
            "gleich": (("pacchetto sono", "pacchetto è"), ("byte quelli", "byte quello")),
            "mehr": (("altri {mehr}", "{mehr} altro"),),
        },
        "fr": {"gleich": (("sont octet pour octet ceux", "est octet pour octet celui"),), "mehr": (("autres", "autre"),)},
    },
    "ps5pkg.forge_weitere_zeilen": {
        "it": {"n": (("altre {n} righe", "{n} altra riga"),)},
    },
    "ps5pkg.forge_playgo_eigen": {
        "de": {"da": (("Dateien sind", "Dateien ist"),)},
        "en": {"da": (("files are", "files is"),)},
        "es": {"da": (("están asignados", "está asignado"),)},
        "it": {"da": (("sono assegnati", "è assegnato"),)},
        "fr": {"da": (("sont attribués", "est attribué"),)},
    },
    "ps5pkg.check_summary": {
        "es": {"ok": (("superadas", "superada"),)},
        "it": {"ok": (("superate", "superata"),)},
        "fr": {"ok": (("réussites", "réussite"),)},
    },
    "dienste.status_result": {
        "de": {"laufend": (("Diensten laufen", "Diensten läuft"),)},
    },
    "library.ordner_geholt": {
        "es": {"dateien": (("obtenidos en", "obtenido en"),)},
        "it": {"dateien": (("scaricati in", "scaricato in"),)},
        "fr": {"dateien": (("récupérés vers", "récupéré vers"),)},
    },
    "library.ordner_gesendet": {
        "es": {"dateien": (("enviados a", "enviado a"),)},
        "it": {"dateien": (("inviati a", "inviato a"),)},
        "fr": {"dateien": (("envoyés vers", "envoyé vers"),)},
    },
    "preflight.vorab_verweis": {
        "en": {"n": (("stops on them", "stops on it"), ("remove them", "remove it"))},
        "es": {"n": (("con ellos: resuélvalos o elimínelos", "con él: resuélvalo o elimínelo"),)},
        "it": {"n": (("risolverli o rimuoverli", "risolverlo o rimuoverlo"),)},
        "fr": {"n": (("les résoudre ou les supprimer", "le résoudre ou le supprimer"),)},
    },
    "preflight.vorab_kollision": {
        "de": {"n": (("wären das", "wäre das"),)},
    },
    "preflight.vorab_tiefe": {
        "en": {"n": (("fail on them", "fail on it"),)},
    },
    "log.leere_ordner_fehlen": {
        "de": {"n": (("Spiels fehlen", "Spiels fehlt"),)},
        "en": {"n": (("game are", "game is"),)},
        "it": {"n": (("gioco mancano", "gioco manca"),)},
        "fr": {"n": (("manquent dans", "manque dans"),)},
    },
    "preflight.vorab_liste_mehr": {
        "de": {"n": (("{n} weitere", "{n} weiterer"),)},
        "it": {"n": (("altri {n}", "{n} altro"),)},
        "fr": {"n": (("autres", "autre"),)},
    },
    "batch.auswahl_weitere": {
        "it": {"count": (("altri {count}", "{count} altro"),)},
    },
    "verify.mkpfs_stichprobe": {
        "fr": {"anzahl": (("décompressés", "décompressé"),)},
    },
    "verify.count_ufs2_missing": {
        "es": {"found": (("se encontraron", "se encontró"),)},
        "it": {"found": (("trovati solo", "trovato solo"),)},
        "fr": {"found": (("trouvés dans", "trouvé dans"),)},
    },
    "verify.count_exfat_missing": {
        "es": {"found": (("se encontraron", "se encontró"),)},
        "it": {"found": (("trovati solo", "trovato solo"),)},
        "fr": {"found": (("trouvés dans", "trouvé dans"),)},
    },
    "verify.inhalt_zuviel": {
        "en": {"n": (("image do", "image does"),)},
        "es": {"n": (("no existen", "no existe"),)},
        "it": {"n": (("non esistono", "non esiste"),)},
        "fr": {"n": (("n'existent pas", "n'existe pas"),)},
    },
    "verify.inhalt_inhalt": {
        "fr": {"n": (("par leur contenu", "par son contenu"),)},
    },
    "verify.inhalt_ok": {
        "es": {"stichprobe": (("comparados en", "comparado en"),)},
        "it": {"stichprobe": (("confrontati nel", "confrontato nel"),)},
        "fr": {"stichprobe": (("comparés en", "comparé en"),)},
    },
    "validator.pfs_abgeschnitten": {
        "es": {"bloecke": (("{blockgroesse} cada uno", "{blockgroesse}"),)},
        "it": {"bloecke": (("{blockgroesse} ciascuno", "{blockgroesse}"),)},
        "fr": {"bloecke": (("{blockgroesse} chacun", "{blockgroesse}"),)},
    },
    "validator.pfs_aussen_weitere": {
        "it": {"anzahl": (("altri {anzahl} risultati", "{anzahl} altro risultato"),)},
    },
    "validator.pfs_nutzdaten_defekt": {
        "de": {"anzahl": (("lassen sich", "lässt sich"),)},
        "es": {"anzahl": (("se pueden", "se puede"),)},
        "it": {"anzahl": (("si possono", "si può"),)},
        "fr": {"anzahl": (("ne peuvent pas être décompressés", "ne peut pas être décompressé"),)},
    },
    "validator.exfat_inhalt_verwaist": {
        "de": {"anzahl": (("die zu keiner", "der zu keiner"), ("gehören", "gehört"))},
        "en": {"anzahl": (("that belong", "that belongs"),)},
    },
    "appinstallmod.eboot_verschluesselt": {
        "en": {"anzahl": (("keys for them", "keys for it"),)},
        "es": {"anzahl": (("para ellos", "para él"),)},
        "it": {"anzahl": (("Per questi", "Per questo"),)},
    },
    "ampr_pack.strom_auswahl": {
        "de": {"packed": (("werden", "wird"),)},
        "it": {"packed": (("verranno impacchettati", "verrà impacchettato"),)},
        "fr": {"packed": (("seront empaquetés", "sera empaqueté"),)},
    },
    "ampr_pack.strom_auto_loose": {
        "de": {"count": (("hätte, werden", "hätte, wird"),)},
        "en": {"count": (("loose are", "loose is"),)},
        "es": {"count": (("dejado sueltos se empaquetan", "dejado suelto se empaqueta"),)},
        "it": {
            "count": (("file grandi che", "file grande che"),
                      ("lasciato sciolti vengono impacchettati", "lasciato sciolto viene impacchettato")),
        },
        "fr": {"count": (("laissés séparés sont empaquetés", "laissé séparé est empaqueté"),)},
    },
    "ampr_pack.strom_gemessen": {
        "it": {"raw": (("non compressi", "non compresso"),), "shared": (("condivisi", "condiviso"),)},
        "fr": {"raw": (("bruts", "brut"),), "shared": (("partagés", "partagé"),)},
    },
    "ampr_pack.strom_originale_weg": {
        "de": {"count": (("kommen", "kommt"), ("sie liegen", "es liegt"))},
        "en": {"count": (("are not", "is not"), ("they exist", "it exists"))},
        "es": {"count": (("no pasan", "no pasa"), ("solo quedan", "solo queda"))},
        "it": {"count": (("vengono scritti nella", "viene scritto nella"), ("restano solo", "resta solo"))},
        "fr": {"count": (("ne sont pas écrits", "n'est pas écrit"), ("ils n'existent", "il n'existe"))},
    },
    "ampr_pack.systemdatei_folge": {
        "de": {"count": (("diese Dateien", "diese Datei"), ("fehlen sie", "fehlt sie"))},
        "en": {"count": (("these files", "this file"), ("without them", "without it"))},
        "es": {"count": (("estos archivos", "este archivo"), ("si faltan", "si falta"))},
        "it": {"count": (("questi file", "questo file"), ("se mancano", "se manca"))},
        "fr": {"count": (("ces fichiers", "ce fichier"), ("s'ils manquent", "s'il manque"))},
    },
    "ampr_pack.lose_folge": {
        "en": {"count": (("loose are", "loose is"), ("reads them", "reads it"), ("find them", "find it"))},
        "es": {"count": (("los lee", "lo lee"), ("los encontraría", "lo encontraría"))},
        "it": {
            "count": (("indicati come sciolti", "indicato come sciolto"), ("li legge", "lo legge"), ("li troverebbe", "lo troverebbe")),
        },
        "fr": {"count": (("les lit", "le lit"), ("les trouverait", "le trouverait"))},
    },
    "ampr_pack.originale_entfernt": {
        "de": {"count": (("diese Dateien", "diese Datei"),)},
        "en": {"count": (("these files", "this file"),)},
        "es": {"count": (("estos archivos", "este archivo"),)},
        "it": {"count": (("questi file", "questo file"),)},
        "fr": {"count": (("ces fichiers", "ce fichier"),)},
    },
    "ampr_pack.uebersicht": {
        "it": {"packed": (("pacchettizzati", "pacchettizzato"),)},
    },
    "ampr_pack.uebernommen": {
        "es": {"count": (("y verificados", "y verificado"),)},
        "it": {"count": (("incorporati nella", "incorporato nella"), ("e riverificati", "e riverificato"))},
    },
    "ampr_pack.leere_zurueck": {
        "de": {"count": (("fehlen sie", "fehlt sie"),)},
        "en": {"count": (("checks them", "checks it"), ("without them", "without it"))},
        "es": {"count": (("los comprueba", "lo comprueba"), ("si faltan", "si falta"))},
        "it": {"count": (("li verifica", "lo verifica"), ("se mancano", "se manca"))},
        "fr": {"count": (("les vérifie", "le vérifie"), ("s'ils manquent", "s'il manque"))},
    },
    "assetpack_tool.log_befund": {
        "it": {"gepackt": (("pacchettizzati", "pacchettizzato"),), "lose": (("sciolti", "sciolto"),)},
    },
    "assetpack_tool.log_originale_fehlen": {
        "es": {"count": (("existen ya", "existe ya"),)},
        "it": {"count": (("esistono ormai", "esiste ormai"),)},
    },
    "assetpack_tool.log_lose_fehlen": {
        "en": {"count": (("loose are", "loose is"), ("reads them", "reads it"))},
        "es": {"count": (("los lee", "lo lee"),)},
        "it": {"count": (("indicati come sciolti", "indicato come sciolto"), ("li legge", "lo legge"))},
        "fr": {"count": (("les lit", "le lit"),)},
    },
    "assetpack_tool.log_system_im_pack": {
        "de": {"count": (("ohne die Originale", "ohne das Original"),)},
        "en": {"count": (("reads them", "reads it"), ("the originals", "the original"), ("keeps them", "keeps it"))},
        "es": {
            "count": (("sistema están", "sistema está"), ("los lee", "lo lee"), ("sin los originales", "sin el original"),
                      ("los mantiene sueltos", "lo mantiene suelto")),
        },
        "it": {
            "count": (("si trovano", "si trova"), ("li legge", "lo legge"), ("senza gli originali", "senza l'originale"),
                      ("li mantiene sciolti", "lo mantiene sciolto")),
        },
        "fr": {
            "count": (("se trouvent", "se trouve"), ("les lit", "le lit"), ("sans les originaux", "sans l'original"),
                      ("les garde en fichiers séparés", "le garde en fichier séparé")),
        },
    },
    "assetpack_tool.log_unpack_ordner_ok": {
        "it": {"entfernt": (("rimossi", "rimosso"),)},
    },
    "ampr_zstd.strom_originale_weg": {
        "de": {"count": (("kommen", "kommt"), ("sie liegen", "es liegt"))},
        "en": {"count": (("are not", "is not"), ("they exist", "it exists"))},
        "es": {"count": (("no pasan", "no pasa"), ("solo existen", "solo existe"))},
        "it": {"count": (("non entrano", "non entra"), ("esistono solo", "esiste solo"))},
        "fr": {"count": (("ne vont pas", "ne va pas"), ("ils n'existent", "il n'existe"))},
    },
    "dialog.msg.fake_empfohlen": {
        "de": {"count": (("Sollen sie", "Soll es"),)},
        "en": {"count": (("Should they", "Should it"), ("written as fake-signed SELF files", "written as a fake-signed SELF file"))},
        "es": {"count": (("¿Deben", "¿Debe"),)},
        "it": {"count": (("Devono essere scritti", "Deve essere scritto"),)},
        "fr": {"count": (("Faut-il les écrire", "Faut-il l'écrire"),)},
    },
    "ps4sign.start": {
        "de": {"count": (("einfache ELF-Dateien", "einfache ELF-Datei"), ("sie werden", "es wird"))},
        "en": {"count": (("as plain ELF files", "as a plain ELF file"), ("they are", "it is"))},
        "es": {"count": (("como archivos ELF simples; ahora se firman", "como archivo ELF simple; ahora se firma"),)},
        "it": {"count": (("semplici file ELF; ora vengono firmati", "semplice file ELF; ora viene firmato"),)},
        "fr": {"count": (("simples fichiers ELF", "simple fichier ELF"), ("ils reçoivent", "il reçoit"))},
    },
    "ps4sign.start_kopien": {
        "de": {"count": (("stammen", "stammt"), ("kommen wieder", "kommt wieder"))},
        "en": {"count": (("come from", "comes from"), ("and are", "and is"), ("load them", "load it"))},
        "es": {"count": (("provienen", "proviene"), ("se retiran", "se retira"), ("no las carga", "no la carga"))},
        "it": {
            "count": (("provengono dal dumper e vengono tolte", "proviene dal dumper e viene tolta"),
                      ("non le carica", "non la carica")),
        },
        "fr": {
            "count": (("proviennent du dumper et sont retirées", "provient du dumper et est retirée"),
                      ("ne les charge", "ne la charge")),
        },
    },
    "ps4sign.kopien_bleiben": {
        "de": {"count": (("decrypted/ bleiben", "decrypted/ bleibt"), ("sie brauchen", "sie braucht"))},
        "en": {"count": (("decrypted/ stay", "decrypted/ stays"), ("load them, they only take", "load it, it only takes"))},
        "es": {"count": (("decrypted/ quedan", "decrypted/ queda"), ("no las carga, solo ocupan", "no la carga, solo ocupa"))},
        "it": {"count": (("decrypted/ restano", "decrypted/ resta"), ("non le carica, occupano", "non la carica, occupa"))},
        "fr": {
            "count": (("decrypted/ restent", "decrypted/ reste"),
                      ("ne les charge pas, elles n'occupent", "ne la charge pas, elle n'occupe")),
        },
    },
    "main.fake_start": {
        "de": {"count": (("gefunden, werden", "gefunden, wird"),)},
        "en": {"count": (("writing them as fake-signed SELF files", "writing it as a fake-signed SELF file"),)},
        "es": {"count": (("se escriben", "se escribe"),)},
        "it": {"count": (("vengono scritti", "viene scritto"),)},
    },
    "main.fake_weitere": {
        "it": {"count": (("altri {count}", "{count} altro"),)},
    },
    "main.fake_gesichert": {
        "en": {"count": (("next to them", "next to it"),)},
    },
    "main.fake_fertig": {
        "es": {"ok": (("firmados", "firmado"),)},
        "it": {"ok": (("firmati", "firmato"),)},
    },
    "main.fake_bleibt_aus": {
        "es": {"count": (("quedan sin", "queda sin"),)},
    },
    "main.fake_eingeschaltet": {
        "de": {"count": (("sie werden", "es wird"),)},
        "en": {"count": (("they are", "it is"),)},
        "es": {"count": (("se firman", "se firma"),)},
        "it": {"count": (("vengono firmati", "viene firmato"),)},
        "fr": {"count": (("ils sont signés", "il est signé"),)},
    },
    "ampr_zstd.auswahl": {
        "de": {"packed": (("werden", "wird"),)},
        "it": {"packed": (("verranno impacchettati", "verrà impacchettato"),)},
        "fr": {"packed": (("seront empaquetés", "sera empaqueté"),)},
    },
    "ampr_zstd.gepackt": {
        "it": {"raw": (("non compressi", "non compresso"),)},
        "fr": {"raw": (("bruts", "brut"),)},
    },
    "ampr_zstd.uebernommen": {
        "de": {"count": (("liegen", "liegt"),)},
        "en": {"count": (("are in", "is in"),)},
        "es": {"count": (("están en", "está en"),)},
        "it": {"count": (("sono nella", "è nella"),)},
        "fr": {"count": (("sont dans", "est dans"),)},
    },
    "assetpack_tool.zstd_check_roh": {
        "de": {"roh": (("sind", "ist"), ("gibt ihnen", "gibt ihm"), ("ihr Inhalt", "sein Inhalt"))},
        "en": {"roh": (("are stored", "is stored"), ("gives them", "gives it"), ("their content", "its content"))},
        "es": {"roh": (("están guardados", "está guardado"), ("no les da", "no le da"))},
        "it": {"roh": (("sono salvati", "è salvato"), ("per loro", "per esso"))},
        "fr": {"roh": (("sont stockés", "est stocké"), ("ne leur donne", "ne lui donne"), ("leur contenu", "son contenu"))},
    },
    "assetpack_tool.zstd_unpack_ordner_ok": {
        "es": {"files": (("descomprimidos", "descomprimido"),)},
        "it": {"files": (("decompressi", "decompresso"),)},
        "fr": {"files": (("décompressés", "décompressé"),)},
    },
    "log.quelle_wird_geloescht_teile": {
        "de": {"n": (("alle", "insgesamt"),)},
        "en": {"n": (("all {n} parts", "{n} part in total"),)},
        "es": {"n": (("las {n} partes", "{n} parte en total"),)},
        "it": {"n": (("tutte le {n} parti", "{n} parte in totale"),)},
        "fr": {"n": (("les {n} parties", "{n} partie au total"),)},
    },
    "log.quelle_geloescht_teile": {
        "de": {"n": (("alle", "insgesamt"),)},
        "en": {"n": (("all {n} parts", "{n} part in total"),)},
        "es": {"n": (("las {n} partes", "{n} parte en total"),)},
        "it": {"n": (("tutte le {n} parti", "{n} parte in totale"),)},
        "fr": {"n": (("les {n} parties", "{n} partie au total"),)},
    },
    "direkt.pfs.inodes_voll": {
        "de": {"anzahl": (("gebraucht werden", "gebraucht wird"),)},
        "es": {"anzahl": (("se necesitan", "se necesita"),)},
        "it": {"anzahl": (("ne servono", "ne serve"),)},
    },
    "direkt.exfat.cluster_angeschnitten": {
        "en": {"da": (("are in", "is in"),)},
    },
    "direkt.exfat.cluster_angeschnitten_ohne_eintrag": {
        "en": {"rest": (("are in", "is in"),)},
    },
    "direkt.exfat.cluster_angeschnitten_inhalt_weiter": {
        "en": {"rest": (("are in", "is in"),)},
    },
    "backport.deckung_vollstaendig": {
        "de": {"count": (("Alle", "Die"),)},
        "en": {"count": (("all", "the"),)},
        "es": {"count": (("las {count} funciones solicitadas están presentes", "la única función solicitada ({count}) está presente"),)},
        "it": {"count": (("tutte le {count} funzioni richieste sono presenti", "l'unica funzione richiesta ({count}) è presente"),)},
        "fr": {
            "count": (("les {count} fonctions demandées sont toutes présentes", "la seule fonction demandée ({count}) est présente"),),
        },
    },
    "backport.luecken_kern": {
        "de": {"total": (("diese Funktionen", "diese Funktion"),)},
        "en": {"total": (("these functions", "this function"),)},
        "es": {"total": (("estas funciones", "esta función"),)},
        "it": {"total": (("queste funzioni", "questa funzione"),)},
        "fr": {"total": (("de ces fonctions", "de cette fonction"),)},
    },
    "ampr.index_duplicate_hashes": {
        "es": {"count": (("ruta duplicados", "ruta duplicado"), ("en esos casos", "en ese caso"))},
        "it": {"count": (("percorso duplicati", "percorso duplicato"), ("in questi casi", "in questo caso"))},
    },
    "log.manual.and_more_count": {
        "de": {"v0": (("{v0} weitere", "{v0} weiterer"),)},
        "it": {"v0": (("altri {v0}", "{v0} altro"),)},
    },
    "ps4ota.ota_frage": {
        "de": {"anzahl": (("Die Pakete werden", "Das Paket wird"),)},
        "en": {"anzahl": (("The packages are", "The package is"),)},
        "es": {"anzahl": (("Los paquetes se transfieren", "El paquete se transfiere"),)},
        "it": {"anzahl": (("I pacchetti vengono trasferiti", "Il pacchetto viene trasferito"),)},
        "fr": {"anzahl": (("Les paquets sont transférés", "Le paquet est transféré"),)},
    },
    "updates.status_geprueft": {
        "es": {"hinweis": (("nuevos para", "nuevo para"),)},
        "it": {"hinweis": (("nuovi da", "nuovo da"),)},
        "fr": {"hinweis": (("nouveaux", "nouveau"),)},
    },
    "updates.log_frisch": {
        "en": {"anzahl": (("their", "its"),)},
        "it": {"anzahl": (("vale il loro", "vale il suo"),)},
        "fr": {"anzahl": (("leur état", "son état"),)},
    },
    "pkgquelle.namen_geblieben": {
        "de": {"n": (("Paket tragen", "Paket trägt"),)},
        "en": {"n": (("files or folders", "file or folder"), ("package have", "package has"))},
        "es": {"n": (("paquete tienen", "paquete tiene"),)},
        "it": {"n": (("pacchetto hanno", "pacchetto ha"),)},
        "fr": {"n": (("portent un", "porte un"),)},
    },
    "pkgquelle.uebersprungen_summe": {
        "de": {"count": (("sie kein Spiel sind", "es kein Spiel ist"),)},
        "en": {"count": (("they are", "it is"),)},
        "es": {"count": (("no son", "no es"),)},
        "it": {"count": (("non sono", "non è"),)},
        "fr": {"count": (("ce ne sont pas des jeux", "ce n'est pas un jeu"),)},
    },
}

#: Leerzeichen zwischen Zahl und Wort; auch das geschuetzte und das schmale geschuetzte.
_LUECKE = "[ \u00a0\u202f]"
#: Platzhalter, die eine ganze Zahl zeigen koennen: "{n}", "{n:,}", "{n:d}". "{gb:.2f}" und "{wert!r}" gehoeren nicht dazu,
#: "FW{fw}" auch nicht: Dort haengt der Wert an einem Wort und ist keine Anzahl.
_FELD = re.compile(r"(?<![{\w])\{([A-Za-z_]\w*)(?::(?:,|d|,d|n))?\}")
#: "Datei(en)", "file(s)", "jeu(x)" - und nur im Italienischen "pacchetto/i", "libreria/e".
_KLAMMER = r"[^\W\d_][\w'’-]*\((?:en|e|n|es|se|s|x)\)"
_SCHRAEGSTRICH = r"[^\W\d_]{2,}[aeo]/[ie]"
#: Hinter dem Wort darf es nicht weitergehen: "Byte-Sektoren" ist nicht "Byte", "file(s)" nicht "file".
_WORTENDE = r"(?![\w(/'’-])"
#: Hier endet der Satzteil, in dem weitere Klammerformen noch zum selben Platzhalter gehoeren.
_SATZTEILENDE = re.compile(r"[.,;:!?…\n{}–—]|" + _LUECKE + r"\(")
#: Ganze Zahl als Text, auch mit Tausendertrennung: "12", "1.234", "1,234", "1 234".
_GANZZAHL = re.compile(r"\d+|\d{1,3}(?:[.,' \u00a0\u202f]\d{3})+")

#: Stand eines Zaehlers: genau eins oder eine andere ganze Zahl.
EINS, MEHR = "eins", "mehr"

#: Eine Aenderung an der Vorlage: Anfang, Ende, neuer Text.
_Stelle = tuple[int, int, str]


class _Muster:
    """Die Suchausdruecke einer Sprache, aus den Worttabellen gebaut."""

    def __init__(self, sprache: str) -> None:
        klammer = "|".join(filter(None, (self._auswahl(KLAMMERN[sprache]), _KLAMMER,
                                         _SCHRAEGSTRICH if sprache == "it" else "")))
        #: Hauptwort oder Klammerform unmittelbar hinter der Zahl.
        self.erstes = re.compile(f"{_LUECKE}({klammer}|{self._auswahl(NOMEN[sprache])}){_WORTENDE}")
        #: Klammerform nach ein bis drei anderen Woertern: "{n} lose geführte Datei(en)".
        self.spaeter = re.compile(rf"(?:{_LUECKE}[^\W\d_][\w'’-]*){{1,3}}?{_LUECKE}({klammer}){_WORTENDE}")
        #: Verb, Mittel- oder Beiwort unmittelbar dahinter.
        self.folge = re.compile(f"{_LUECKE}({self._auswahl(FOLGE[sprache])}){_WORTENDE}")
        #: Jede weitere Klammerform im selben Satzteil.
        self.klammer = re.compile(rf"(?<![\w'’-])({klammer}){_WORTENDE}")
        #: Verb unmittelbar vor der Zahl.
        self.davor = re.compile(rf"(?<![\w'’-])({self._auswahl(VORHER[sprache])}){_LUECKE}$")

    @staticmethod
    def _auswahl(woerter: dict[str, object]) -> str:
        """Alle Eintraege als Ausdruck, Laengeres zuerst: "leere Ordner" vor "leere"."""
        return "|".join(re.escape(wort) for wort in sorted(woerter, key=len, reverse=True))


@lru_cache(maxsize=None)
def _muster(sprache: str) -> _Muster:
    """Die Suchausdruecke einer Sprache, erst beim ersten Zaehltext gebaut: Alle fuenf kosteten beim Start rund 70 ms."""
    return _Muster(sprache)


def _klammerform(sprache: str, wort: str) -> tuple[str, str] | None:
    """(Einzahl, Mehrzahl) einer Klammer- oder Schraegstrichform; ``None``, wenn das Wort keine ist."""
    if wort in KLAMMERN[sprache]:
        return KLAMMERN[sprache][wort]
    if wort.endswith(")"):
        stamm, _klammer, endung = wort[:-1].rpartition("(")
        return stamm, stamm + endung
    if sprache == "it" and wort[-2:] in ("/i", "/e"):
        return wort[:-2], wort[:-3] + wort[-1]
    return None


def _regel(sprache: str, vorlage: str, feld: re.Match[str]) -> tuple[list[_Stelle], list[_Stelle]]:
    """Was sich um einen Platzhalter herum mit seiner Zahl aendert: (bei 1, bei jeder anderen ganzen Zahl)."""
    muster = _muster(sprache)
    eins: list[_Stelle] = []
    mehr: list[_Stelle] = []

    def _uebernehmen(treffer: re.Match[str]) -> int:
        """Merkt sich das Wort und alle Folgewoerter dahinter; liefert die Stelle danach."""
        while True:
            wort, anfang, ende = treffer.group(1), treffer.start(1), treffer.end(1)
            formen = _klammerform(sprache, wort)
            if formen:
                mehr.append((anfang, ende, formen[1]))
            eins.append((anfang, ende, formen[0] if formen else NOMEN[sprache].get(wort) or FOLGE[sprache][wort]))
            weiter = muster.folge.match(vorlage, ende)
            if not weiter:
                return ende
            treffer = weiter

    erstes = muster.erstes.match(vorlage, feld.end()) or muster.spaeter.match(vorlage, feld.end())
    if not erstes and feld.group(1) in ZAEHLNAMEN:
        erstes = muster.folge.match(vorlage, feld.end())
    if not erstes:
        return eins, mehr
    stelle = _uebernehmen(erstes)
    schluss = _SATZTEILENDE.search(vorlage, stelle)
    grenze = schluss.start() if schluss else len(vorlage)
    while weiteres := muster.klammer.search(vorlage, stelle, grenze):
        stelle = _uebernehmen(weiteres)
        grenze = max(stelle, grenze)
    davor = muster.davor.search(vorlage, 0, feld.start())
    if davor:
        eins.append((davor.start(1), davor.end(1), VORHER[sprache][davor.group(1)]))
    return eins, mehr


def _woertlich(anfang: int, alt: str, neu: str) -> _Stelle:
    """Eine Ersetzung ohne die Woerter, die vorn und hinten gleich bleiben - sie dienen nur zum Finden der Stelle."""
    alte, neue = alt.split(" "), neu.split(" ")
    ende = anfang + len(alt)
    while len(alte) > 1 and len(neue) > 1 and alte[0] == neue[0]:
        anfang += len(alte.pop(0)) + 1
        del neue[0]
    while len(alte) > 1 and len(neue) > 1 and alte[-1] == neue[-1]:
        ende -= len(alte.pop()) + 1
        del neue[-1]
    return anfang, ende, " ".join(neue)


@lru_cache(maxsize=16384)
def zaehler(sprache: str, vorlage: str, schluessel: str = "") -> dict[str, tuple[tuple[_Stelle, ...], tuple[_Stelle, ...]]]:
    """Die zaehlenden Platzhalter einer Vorlage mit ihren Aenderungen (bei 1, bei jeder anderen ganzen Zahl).

    Fuer die meisten Vorlagen leer. Das Ergebnis ist zwischengespeichert - nicht veraendern.
    """
    if sprache not in NOMEN:
        return {}
    stellen: dict[str, tuple[list[_Stelle], list[_Stelle]]] = {}
    for feld in _FELD.finditer(vorlage):
        if feld.group(1) in KEINE_ZAEHLER:
            continue
        eins, mehr = _regel(sprache, vorlage, feld)
        if eins:
            bisher = stellen.setdefault(feld.group(1), ([], []))
            bisher[0].extend(eins)
            bisher[1].extend(mehr)
    for name, ersetzungen in AUSNAHMEN.get(schluessel, {}).get(sprache, {}).items():
        eins, mehr = stellen.setdefault(name, ([], []))
        for alt, neu in ersetzungen:
            if alt in vorlage:
                eigene = _woertlich(vorlage.index(alt), alt, neu)
                eins[:] = [stelle for stelle in eins if stelle[1] <= eigene[0] or stelle[0] >= eigene[1]] + [eigene]
    return {name: (tuple(eins), tuple(mehr)) for name, (eins, mehr) in stellen.items() if eins or mehr}


def _stand(wert: object) -> str:
    """:data:`EINS`, :data:`MEHR` oder ``""``, wenn der Wert keine ganze Zahl ist (Text, ``None``, bool, Kommazahl)."""
    if isinstance(wert, bool):
        return ""
    if isinstance(wert, int):
        return EINS if wert == 1 else MEHR
    if isinstance(wert, str) and _GANZZAHL.fullmatch(wert):
        return EINS if wert == "1" else MEHR
    return ""


@lru_cache(maxsize=16384)
def _angepasst(sprache: str, vorlage: str, schluessel: str, staende: tuple[str, ...]) -> str:
    """Die Vorlage mit allen Aenderungen fuer genau diese Staende (Reihenfolge wie in :func:`zaehler`)."""
    aenderungen: set[_Stelle] = set()
    for (eins, mehr), stand in zip(zaehler(sprache, vorlage, schluessel).values(), staende):
        aenderungen.update(eins if stand == EINS else mehr if stand == MEHR else ())
    teile, stelle = [], 0
    for anfang, ende, neu in sorted(aenderungen):
        if anfang < stelle:  # zwei Zaehler wollen dieselbe Stelle verschieden: der vordere gilt
            continue
        teile += (vorlage[stelle:anfang], neu)
        stelle = ende
    return "".join(teile) + vorlage[stelle:]


def anpassen(sprache: str, vorlage: str, werte: Mapping[str, object], schluessel: str = "") -> str:
    """Setzt gezaehlte Woerter der Vorlage in die Zahl ihrer Werte; die Platzhalter selbst bleiben stehen.

    Args:
        sprache: Kuerzel der Sprache, in der die Vorlage steht (``"de"``, ``"en"``, ``"es"``, ``"it"``, ``"fr"``).
        vorlage: Text mit Platzhaltern, vor dem ``.format()``.
        werte: Werte der Platzhalter.
        schluessel: Schluessel des Textes in ``STRINGS`` - nur noetig, damit :data:`AUSNAHMEN` greifen.

    Returns:
        Die angepasste Vorlage; ohne Zaehler oder ohne passende ganze Zahl unveraendert dieselbe.
    """
    gezaehlt = zaehler(sprache, vorlage, schluessel)
    if not gezaehlt:
        return vorlage
    staende = tuple(_stand(werte.get(name)) for name in gezaehlt)
    return _angepasst(sprache, vorlage, schluessel, staende) if any(staende) else vorlage
