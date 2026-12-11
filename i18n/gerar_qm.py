#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
#   gerar_qm.py - gera as traduções Qt (.ts/.qm) de temas SDDM e programas QML
#   do VoidBR, a partir dos dicionários de voidbr-utils/i18n/dicionarios/
#   Created: sex 11 dez 2026 05:19:48 -04
#   Updated: sex 11 dez 2026 05:19:48 -04
#   Version: 1.0.0
#
#   Uso:
#     gerar_qm.py <pasta-do-tema> [--ts <pasta-dos-ts>] [--nome <nome>]
#
#   - Extrai com o lupdate os textos em qsTr()/QT_TR_NOOP() dos .qml da pasta
#     (textos-fonte em pt_BR, como no gettext).
#   - Preenche cada idioma do arquivo "idiomas" com o dicionário; uma entrada
#     com msgctxt=<nome> (nome do tema/programa) ganha da entrada geral.
#   - Grava <pasta-dos-ts>/<idioma>.ts (fonte, fica no repositório) e
#     <pasta-do-tema>/translations/<idioma>.qm (vai no pacote).
#   - O SDDM carrega o .qm pelo idioma do sistema, da pasta indicada em
#     TranslationsDirectory= no metadata.desktop do tema.
#   - Lista as frases sem tradução (ficam em pt_BR) e confere %1, %2...
#
#   Precisa do lupdate e lrelease do Qt (qt6-tools).
##############################################################################
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

try:
    import polib
except ImportError:
    sys.exit("falta o polib: sudo xbps-install -S python3-polib  (ou pip install polib)")

AQUI = os.path.dirname(os.path.abspath(__file__))


def ferramenta(nome):
    for c in (nome + "6", nome + "-qt6", nome, f"/usr/lib/qt6/bin/{nome}", f"/usr/lib/qt5/bin/{nome}"):
        p = shutil.which(c) or (c if os.path.isabs(c) and os.access(c, os.X_OK) else None)
        if p:
            return p
    sys.exit(f"falta o {nome} do Qt: sudo xbps-install -S qt6-tools")


def idiomas():
    with open(os.path.join(AQUI, "idiomas"), encoding="utf-8") as f:
        return [x.strip() for x in f if x.strip() and not x.startswith("#")]


def dicionario(lang):
    p = os.path.join(AQUI, "dicionarios", f"{lang}.po")
    if not os.path.exists(p):
        return {}
    return {(e.msgctxt, e.msgid): e.msgstr for e in polib.pofile(p) if e.msgstr}


def marcas(s):
    return sorted(re.findall(r"%\d", s))


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__ or "uso: gerar_qm.py <pasta-do-tema> [--ts <pasta>] [--nome <nome>]")
    tema = os.path.abspath(args[0])
    nome = os.path.basename(tema)
    tsdir = None
    if "--ts" in args:
        tsdir = os.path.abspath(args[args.index("--ts") + 1])
    if "--nome" in args:
        nome = args[args.index("--nome") + 1]
    tsdir = tsdir or os.path.join(tema, "ts")
    qmdir = os.path.join(tema, "translations")
    os.makedirs(tsdir, exist_ok=True)
    os.makedirs(qmdir, exist_ok=True)

    lupdate, lrelease = ferramenta("lupdate"), ferramenta("lrelease")
    qmls = []
    for raiz, _dirs, arqs in os.walk(tema, followlinks=False):
        qmls += [os.path.join(raiz, a) for a in arqs if a.endswith(".qml")]
    if not qmls:
        sys.exit(f"nenhum .qml em {tema}")

    erros = 0
    faltas = set()
    for lang in idiomas():
        ts = os.path.join(tsdir, f"{lang}.ts")
        r = subprocess.run([lupdate, "-silent", "-no-obsolete", "-locations", "none",
                            "-source-language", "pt_BR", "-target-language", lang,
                            *sorted(qmls), "-ts", ts], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"lupdate: {r.stderr.strip()}")
        dic = dicionario(lang)
        arvore = ET.parse(ts)
        total = 0
        for msg in arvore.iter("message"):
            fonte = msg.findtext("source")
            trad = msg.find("translation")
            total += 1
            texto = dic.get((nome, fonte)) or dic.get((None, fonte))
            if not texto:
                faltas.add(fonte)
                trad.text = None
                trad.set("type", "unfinished")
                continue
            if marcas(texto) != marcas(fonte):
                print(f"ERRO {lang}: marcas %N diferentes em {fonte!r} -> {texto!r}")
                erros += 1
            trad.text = texto
            trad.attrib.pop("type", None)
        if total == 0:
            os.remove(ts)
            continue
        arvore.write(ts, encoding="utf-8", xml_declaration=True)
        qm = os.path.join(qmdir, f"{lang}.qm")
        r = subprocess.run([lrelease, "-silent", ts, "-qm", qm], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"lrelease: {r.stderr.strip()}")
    if not os.listdir(qmdir):
        os.rmdir(qmdir)
        print(f"{nome}: nenhum texto em qsTr(); nada gerado")
        return
    print(f"{nome}: {len(idiomas())} idiomas em {os.path.relpath(qmdir)}")
    for f in sorted(faltas):
        print(f"  sem tradução (fica em pt_BR): {f}")
    if erros:
        sys.exit(1)


if __name__ == "__main__":
    main()
