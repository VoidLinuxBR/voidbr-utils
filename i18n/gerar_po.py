#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
#   gerar_po.py - gera as traduções (.pot/.po/.mo) de um repositório do VoidBR
#   a partir dos dicionários revisados de voidbr-utils/i18n/dicionarios/.
#   Created: sex 11 dez 2026 04:41:39 -04
#   Updated: sex 11 dez 2026 06:15:20 -04
#   Version: 1.0.1
#
#   Uso:
#     gerar_po.py <repositório> <programa> [<programa>...] [--pot arquivo.pot...]
#
#   <programa>  arquivo-fonte com textos marcados: Python _("...") ou shell
#               $(gettext '...'). O domínio é o nome do arquivo sem extensão.
#   --pot       .pot já pronto (ex.: módulo em C), quando não dá para extrair aqui.
#
#   Para cada domínio grava, dentro do repositório:
#     pot/<domínio>.pot                  modelo (vazio)
#     pot/<domínio>-<idioma>.po          tradução (pt_BR = cópia do original)
#     usr/share/locale/<idioma>/LC_MESSAGES/<domínio>.mo
#
#   Os idiomas vêm do arquivo "idiomas" (nada aqui presume quantos são).
#   Frase sem tradução num idioma fica vazia: o programa mostra o pt_BR.
#   Erro (para tudo): tradução com %s ou quebra de linha diferente do original.
##############################################################################
import datetime
import os
import re
import subprocess
import sys
import tempfile

try:
    import polib
except ImportError:
    sys.exit("falta o polib: sudo xbps-install -S python3-polib  (ou pip install polib)")

AQUI = os.path.dirname(os.path.abspath(__file__))


def idiomas():
    with open(os.path.join(AQUI, "idiomas"), encoding="utf-8") as f:
        return [x.strip() for x in f if x.strip() and not x.startswith("#")]


def dicionario(lang):
    """{(contexto, frase): tradução}; contexto None = vale para todos os programas."""
    p = os.path.join(AQUI, "dicionarios", f"{lang}.po")
    if not os.path.exists(p):
        return {}
    return {(e.msgctxt, e.msgid): e.msgstr for e in polib.pofile(p) if e.msgstr}


def extrair(fonte, destino, repo):
    with open(fonte, encoding="utf-8", errors="replace") as f:
        primeira = f.readline()
    python = fonte.endswith(".py") or "python" in primeira
    # caminho relativo ao repositório: o .pot não guarda caminhos da máquina
    # de quem gerou (/home/<usuário>/...)
    rel = os.path.relpath(fonte, repo)
    cmd = ["xgettext", "--from-code=UTF-8", "-o", destino, rel]
    cmd[1:1] = ["-L", "Python", "-k_"] if python else ["-L", "Shell", "-kgettext"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=repo)
    if r.returncode:
        sys.exit(f"xgettext {fonte}: {r.stderr.strip()}")
    return os.path.exists(destino)


def plural(lang):
    if lang in ("ja", "ko", "zh_CN", "zh_TW", "vi", "th", "id"):
        return "nplurals=1; plural=0;"
    if lang in ("ru", "uk"):
        return ("nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && "
                "(n%100<10 || n%100>=20) ? 1 : 2);")
    if lang in ("fr", "pt_BR"):
        return "nplurals=2; plural=(n > 1);"
    return "nplurals=2; plural=(n != 1);"


CABECALHO = ("# Chili Tradutor Go - 2.1.31-20261203\n"
             "# Copyright (C) 2019-2026 Vilmar Catafesta <vcatafesta@gmail.com>\n"
             "# This file is distributed under the same license as the {n} package.\n")


def main():
    args = sys.argv[1:]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        print(__doc__ or open(__file__).read().split("####")[0])
        sys.exit(0 if args and args[0] in ("-h", "--help") else 1)
    repo, resto = os.path.abspath(args[0]), args[1:]
    fontes, pots = [], []
    while resto:
        a = resto.pop(0)
        if a == "--pot":
            pots.append(os.path.abspath(resto.pop(0)))
        else:
            fontes.append(os.path.abspath(a))

    langs = idiomas()
    dic = {l: dicionario(l) for l in langs}
    agora = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4)))
    data = agora.strftime("%Y-%m-%d %H:%M-0400")
    erros, faltas = [], {}

    with tempfile.TemporaryDirectory() as tmp:
        for f in fontes:
            dom = os.path.splitext(os.path.basename(f))[0]
            destino = os.path.join(tmp, dom + ".pot")
            if extrair(f, destino, repo):
                pots.append(destino)
            else:
                print(f"aviso: {f} não tem textos marcados")
        os.chdir(repo)
        os.makedirs("pot", exist_ok=True)
        for p in pots:
            dom = os.path.splitext(os.path.basename(p))[0]
            src = polib.pofile(p, wrapwidth=0)
            for lang in [None, "pt_BR"] + langs:
                po = polib.POFile(wrapwidth=0)
                po.metadata = {
                    "Project-Id-Version": dom, "POT-Creation-Date": data, "PO-Revision-Date": data,
                    "Last-Translator": "Vilmar Catafesta <vcatafesta@gmail.com>",
                    "Language-Team": (f"{lang} <https://github.com/chililinux/chili-tradutor-go>"
                                      if lang else "none"),
                    "MIME-Version": "1.0", "Content-Type": "text/plain; charset=UTF-8",
                    "Content-Transfer-Encoding": "8bit", "Language": lang or "",
                    "Plural-Forms": plural(lang) if lang else "nplurals=INTEGER; plural=EXPRESSION;",
                }
                for e in src:
                    if lang is None:
                        s = ""
                    elif lang == "pt_BR":
                        s = e.msgid
                    else:
                        s = dic[lang].get((dom, e.msgid)) or dic[lang].get((None, e.msgid), "")
                        if not s:
                            faltas.setdefault(lang, set()).add(e.msgid)
                        elif (s.count("%s") != e.msgid.count("%s")
                              or s.count("\n") != e.msgid.count("\n")):
                            erros.append(f"{dom} {lang}: %s ou quebra de linha diferente: {s!r}")
                    po.append(polib.POEntry(msgid=e.msgid, msgstr=s, occurrences=e.occurrences,
                                            flags=[x for x in e.flags if x != "fuzzy"]))
                texto = CABECALHO.format(n=dom) + re.sub(r"^#\n", "", str(po))
                saida = f"pot/{dom}.pot" if lang is None else f"pot/{dom}-{lang}.po"
                with open(saida, "w", encoding="utf-8") as fh:
                    fh.write(texto)
                if lang:
                    mo = f"usr/share/locale/{lang}/LC_MESSAGES/{dom}.mo"
                    os.makedirs(os.path.dirname(mo), exist_ok=True)
                    r = subprocess.run(["msgfmt", "-c", saida, "-o", mo], capture_output=True, text=True)
                    if r.returncode:
                        erros.append(f"msgfmt {saida}: {r.stderr.strip()}")

    for lang in langs:
        if lang in faltas:
            print(f"falta traduzir em {lang} ({len(faltas[lang])}): fica em pt_BR até traduzir")
            for m in sorted(faltas[lang]):
                print(f"    {m!r}")
    print("\n".join(erros) if erros else "OK: nenhum erro de %s ou quebra de linha")
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
