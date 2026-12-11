#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
#   acrescentar.py - põe frases novas (ou corrigidas) nos dicionários de
#   voidbr-utils/i18n/dicionarios/<idioma>.po
#   Created: sex 11 dez 2026 04:53:18 -04
#   Updated: sex 11 dez 2026 04:53:18 -04
#   Version: 1.0.0
#
#   Uso:
#     acrescentar.py <lote.py> [<lote.py>...]
#
#   O lote é um arquivo Python com chamadas t(), uma por frase, com a tradução
#   de cada idioma pelo nome (assim um idioma novo é só mais um argumento):
#
#     t("Fechar", en="Close", es="Cerrar", de="Schließen", ...)
#     t("Imagens", ctx="voidbr-screenshot", en="Pictures", ...)   # sentido próprio num programa
#
#   Confere: idioma que não está no arquivo "idiomas", e %s ou quebra de linha
#   diferente do original. Idioma faltando numa frase só gera aviso (fica em pt_BR).
##############################################################################
import os
import sys

try:
    import polib
except ImportError:
    sys.exit("falta o polib: sudo xbps-install -S python3-polib  (ou pip install polib)")

AQUI = os.path.dirname(os.path.abspath(__file__))


def idiomas():
    with open(os.path.join(AQUI, "idiomas"), encoding="utf-8") as f:
        return [x.strip() for x in f if x.strip() and not x.startswith("#")]


def main():
    if len(sys.argv) < 2:
        sys.exit("uso: acrescentar.py <lote.py> [<lote.py>...]")
    langs = idiomas()
    frases, erros, avisos = [], [], []

    def t(pt, ctx=None, **tr):
        for lang, s in tr.items():
            if lang not in langs:
                erros.append(f"{pt!r}: idioma {lang!r} não está no arquivo idiomas")
            elif s.count("%s") != pt.count("%s") or s.count("\n") != pt.count("\n"):
                erros.append(f"{pt!r} {lang}: %s ou quebra de linha diferente: {s!r}")
        for lang in langs:
            if lang not in tr:
                avisos.append(f"{pt!r}: sem {lang}")
        frases.append((ctx, pt, tr))

    for lote in sys.argv[1:]:
        with open(lote, encoding="utf-8") as f:
            exec(compile(f.read(), lote, "exec"), {"t": t})
    if erros:
        sys.exit("\n".join(erros))

    for lang in langs:
        p = os.path.join(AQUI, "dicionarios", f"{lang}.po")
        po = polib.pofile(p, wrapwidth=0) if os.path.exists(p) else polib.POFile(wrapwidth=0)
        idx = {(e.msgctxt, e.msgid): e for e in po}
        novas = mudadas = 0
        for ctx, pt, tr in frases:
            if lang not in tr:
                continue
            e = idx.get((ctx, pt))
            if e is None:
                po.append(polib.POEntry(msgctxt=ctx, msgid=pt, msgstr=tr[lang]))
                novas += 1
            elif e.msgstr != tr[lang]:
                e.msgstr = tr[lang]
                mudadas += 1
        po.sort(key=lambda e: (e.msgctxt or "", e.msgid))
        po.save(p)
        print(f"{lang}: {novas} novas, {mudadas} corrigidas")
    for a in avisos:
        print("aviso:", a)


if __name__ == "__main__":
    main()
