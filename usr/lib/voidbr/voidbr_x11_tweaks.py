# -*- coding: utf-8 -*-
#
#   voidbr_x11_tweaks.py
#   Created: ter 15 dez 2026 20:43:51 -04
#   Updated: ter 15 dez 2026 20:43:51 -04
#
#   Copyright (c) 2026, Vilmar Catafesta <vcatafesta@gmail.com>
#   Copyright (c) 2026, VoidLinuxBR Team
#   Assembled By Vilmar Catafesta for the VoidBR project.
#   All rights reserved.
#
#   ChangeLog:
#   - v1.0 (2026-12-15): Versão inicial — a base comum dos Tweaks dos sabores
#     X11 (Fluxbox, MATE, Cinnamon, i3, bspwm, LXDE e Awesome), no padrão dos
#     outros voidbr-*-tweaks: abas Aparência, Janelas, Barra/Painel, Papel de
#     parede, Áreas de trabalho, Teclado/mouse/touchpad, Idioma e região e Tela
#     de login; botões 👤 Usuário, 🗂️ Perfis, 🔵 Padrão <sabor>, ↩️ Padrão
#     VoidBR e ✅ Aplicar. Cada sabor diz o que ele permite mudar e onde grava.
#     Textos traduzidos (gettext, domínio voidbr_x11_tweaks).
#
#   Licença BSD (a mesma dos voidbr-*-tweaks).
##############################################################################
"""
Base comum dos VoidBR Tweaks dos sabores X11.

Uso (em /usr/bin/voidbr-<sabor>-tweaks):
    sys.path.insert(0, "/usr/lib/voidbr")
    import voidbr_x11_tweaks as x11

    class Sabor(x11.Sabor):
        nome = "Fluxbox"
        chave = "fluxbox"
        campos = {...}           # o que o sabor deixa mudar
        PADRAO = {...}           # valores do padrão VoidBR
        def ler_janelas(self, v): ...
        def gravar_janelas(self, v): ...
        ...

    sys.exit(x11.main(Sabor()))

O que é comum aos sabores sem ambiente próprio (Fluxbox, i3, bspwm, Awesome):
    tema GTK, ícones, cursor e fonte  ~/.config/gtk-3.0 e 4.0/settings.ini,
                                      ~/.gtkrc-2.0, ~/.icons/default, ~/.Xresources
                                      e o xsettingsd (se estiver rodando)
    papel de parede e teclado         ~/.config/voidbr/x11-tweaks.conf, aplicados no
                                      login pelo voidbr-x11-apply (feh e xset)
    mouse e touchpad                  /etc/X11/xorg.conf.d/30-voidbr-input.conf
                                      (pkexec voidbr-x11-input; vale para todos)
MATE e Cinnamon gravam tudo no dconf (gsettings); o LXDE usa o lxsession,
o lxpanel, o openbox e o pcmanfm.
"""

import configparser
import datetime
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading

import gettext
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gio  # noqa: E402

gettext.bindtextdomain("voidbr_x11_tweaks", "/usr/share/locale")
_ = gettext.translation("voidbr_x11_tweaks", "/usr/share/locale", fallback=True).gettext

VERSAO = "1.0"

HOME = os.path.expanduser("~")
CONFIG = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
SKEL = os.environ.get("VOIDBR_SKEL", "/etc/skel")
CONF_X11 = os.path.join(CONFIG, "voidbr", "x11-tweaks.conf")
APPLY = os.environ.get("VOIDBR_X11_APPLY", "/usr/local/bin/voidbr-x11-apply")
INPUT = os.environ.get("VOIDBR_X11_INPUT", "/usr/local/bin/voidbr-x11-input")
ARQ_INPUT = "/etc/X11/xorg.conf.d/30-voidbr-input.conf"
ESCALA_MIN, ESCALA_MAX = 0.7, 2.0

PAPEL_PASTA = "/usr/share/backgrounds"
PAPEL_VOIDBR = "/usr/share/backgrounds/voidbr/voidbr-wallpaper.avif"
PAPEL_EXT = (".avif", ".jpg", ".jpeg", ".png", ".webp", ".svg")

# opções comuns (valor, texto)
FOCOS = [("clique", _("Clique para focar")), ("mouse", _("Ao passar o mouse por cima"))]
POSICOES = [("top", _("Em cima")), ("bottom", _("Embaixo"))]
MODOS_PAPEL = [("fill", _("Preencher (corta as sobras)")), ("fit", _("Ajustar (mostra inteira)")),
               ("center", _("Centralizar (tamanho original)")), ("stretch", _("Esticar")),
               ("tile", _("Lado a lado"))]
DESTAQUES = [("7aa2f7", _("Azul Tokyo Night")), ("7dcfff", _("Ciano")), ("bb9af7", _("Roxo")),
             ("9ece6a", _("Verde")), ("ff9e64", _("Laranja")), ("e0af68", _("Amarelo")),
             ("f7768e", _("Vermelho"))]
BOTOES = [("direita", _("À direita (minimizar, maximizar, fechar)")),
          ("esquerda", _("À esquerda (fechar, minimizar, maximizar)"))]

# grupos de campos: o Aplicar só mexe no que mudou
GRUPOS = {
    "aparencia": ["gtk_tema", "icones", "cursor", "cursor_tamanho", "fonte"],
    "janelas": ["tema_janela", "destaque", "borda", "espaco", "foco", "botoes"],
    "barra": ["barra_posicao", "barra_altura", "barra_esconder"],
    "areas": ["areas"],
    "papel": ["papel", "papel_modo", "papel_trocar"],
    "teclado": ["repeticao_atraso", "repeticao_taxa"],
    "entrada": ["toque", "rolagem_natural", "velocidade"],
}
NOMES_GRUPO = {"aparencia": _("aparência"), "janelas": _("janelas"), "barra": _("barra"),
               "areas": _("áreas de trabalho"), "papel": _("papel de parede"),
               "teclado": _("teclado"), "entrada": _("mouse e touchpad")}

CSS = """
window { background-color: #1e1f29; }
label { color: #f1f1f1; }
.titulo-app { font-size: 20px; font-weight: 800; color: #9ece6a; }
.subtitulo { color: #a9b1d6; font-size: 12px; }
.rotulo-campo { font-weight: bold; }
.dica { color: #8a8fa8; font-size: 11px; }
.secao { color: #7aa2f7; font-weight: bold; margin-top: 6px; }
.aviso { color: #e0af68; }
.atalho { font-family: monospace; color: #9ece6a; }
.conteudo button.botao-verde, .botao-verde { background: linear-gradient(180deg, #34d399, #059669); color: white;
    font-weight: bold; border-radius: 10px; padding: 10px 14px; }
.conteudo button.botao-verde:hover, .botao-verde:hover { background: #34d399; }
.conteudo button.botao-laranja, .botao-laranja { background: linear-gradient(180deg, #fbbf24, #d97706); color: white;
    font-weight: bold; border-radius: 10px; padding: 10px 14px; }
.conteudo button.botao-laranja:hover, .botao-laranja:hover { background: #fbbf24; }
.conteudo button.botao-azul, .botao-azul { background: linear-gradient(180deg, #60a5fa, #2563eb); color: white;
    font-weight: bold; border-radius: 10px; padding: 10px 14px; }
.conteudo button.botao-azul:hover, .botao-azul:hover { background: #60a5fa; }
.caixa-status { background-color: #2a2b3a; border-radius: 10px; padding: 8px; }
.cabecalho-app { background-color: #1a1b26; color: #f1f1f1; }
.botao-fonte { font-weight: bold; padding: 2px 10px; min-height: 24px; background: #3b3d52;
    color: #f1f1f1; border: 1px solid #4b4e66; }
.botao-fonte label { color: #f1f1f1; }
.botao-fonte:hover { background: #4b4e66; }
.botao-fonte:disabled { background: #2a2b3a; }
notebook > header, notebook > stack, scrolledwindow, viewport { background-color: #24283b; }
notebook > header tab label { color: #a9b1d6; }
notebook > header tab:checked label { color: #ffffff; }
.conteudo button { background: #3b3d52; color: #f1f1f1; border: 1px solid #4b4e66; }
.conteudo button label { color: #f1f1f1; }
popover contents, popover arrow { background-color: #2a2b3a; }
window.dialog button, window.messagedialog button { background: #3b3d52; border: 1px solid #4b4e66; }
window.dialog button label, window.messagedialog button label { color: #f1f1f1; }
window.dialog button:hover, window.messagedialog button:hover { background: #4b4e66; }
"""


# ---------------------------------------------------------------------------
#   arquivos
# ---------------------------------------------------------------------------

def ler(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def gravar(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".voidbr-tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    if os.path.exists(caminho):
        shutil.copymode(caminho, tmp)
    os.replace(tmp, caminho)


def rodar(cmd, **kw):
    """Roda um comando sem derrubar o app; devolve o CompletedProcess ou None."""
    if not shutil.which(cmd[0]) and not os.path.isabs(cmd[0]):
        return None
    try:
        return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=kw.pop("timeout", 30), **kw)
    except (OSError, subprocess.TimeoutExpired):
        return None


def saida(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def soltar(cmd):
    """Inicia um programa que fica rodando sozinho (fora do app)."""
    try:
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def rodando(nome):
    return subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", nome],
                          stdout=subprocess.DEVNULL).returncode == 0


def tem_x():
    return bool(os.environ.get("DISPLAY"))


def trocar_chave(txt, padrao, nova, acrescentar=True):
    """Troca a linha que casa com o padrão (regex, multiline); sem ela, acrescenta."""
    if re.search(padrao, txt, flags=re.M):
        return re.sub(padrao, lambda _m: nova, txt, count=1, flags=re.M)
    if not acrescentar:
        return txt
    return txt + ("" if txt.endswith("\n") or not txt else "\n") + nova + "\n"


def bloco_marcado(txt, marca_ini, marca_fim, conteudo, comentario="#"):
    """Põe (ou troca) um bloco entre marcas no fim do texto."""
    ini = f"{comentario} {marca_ini}"
    fim = f"{comentario} {marca_fim}"
    bloco = f"{ini}\n{conteudo.rstrip()}\n{fim}\n"
    padrao = re.escape(ini) + r".*?" + re.escape(fim) + r"\n?"
    if re.search(padrao, txt, flags=re.S):
        return re.sub(padrao, lambda _m: bloco, txt, count=1, flags=re.S)
    return txt + ("" if txt.endswith("\n") or not txt else "\n") + bloco


# ---------------------------------------------------------------------------
#   ~/.config/voidbr/x11-tweaks.conf (lido pelo voidbr-x11-apply no login)
# ---------------------------------------------------------------------------

def conf_ler():
    dados = {}
    for linha in (ler(CONF_X11) or "").splitlines():
        m = re.match(r"\s*(VOIDBR_[A-Z_]+)=(.*)$", linha)
        if m:
            try:
                partes = shlex.split(m.group(2))
                dados[m.group(1)] = partes[0] if partes else ""
            except ValueError:
                pass
    return dados


def conf_gravar(**novos):
    dados = conf_ler()
    dados.update({k: str(v) for k, v in novos.items()})
    texto = ("# Gerado pelos VoidBR Tweaks (sabores X11) - lido pelo voidbr-x11-apply no login\n"
             "# Para voltar ao padrão: Tweaks -> Padrão VoidBR\n")
    texto += "".join(f"{k}={shlex.quote(v)}\n" for k, v in sorted(dados.items()))
    gravar(CONF_X11, texto)


# ---------------------------------------------------------------------------
#   temas, papéis de parede
# ---------------------------------------------------------------------------

def _pastas(sub):
    return [os.path.join(HOME, "." + sub), os.path.join(HOME, ".local", "share", sub),
            os.path.join("/usr/share", sub)]


def _temas(pastas, exige):
    achados = set()
    for pasta in pastas:
        for d in glob.glob(os.path.join(pasta, "*")):
            if any(os.path.exists(os.path.join(d, e)) for e in exige):
                achados.add(os.path.basename(d))
    return [(n, n) for n in sorted(achados, key=str.lower)]


def temas_gtk():
    return _temas(_pastas("themes"), ["gtk-3.0/gtk.css", "gtk-4.0/gtk.css"])


def temas_icones():
    nomes = []
    for nome, _r in _temas(_pastas("icons"), ["index.theme"]):
        dirs = [d for p in _pastas("icons") for d in glob.glob(os.path.join(p, nome, "*"))
                if os.path.isdir(d)]
        if dirs and all(os.path.basename(d) == "cursors" for d in dirs):
            continue  # só cursor: vai para a lista de cursores
        nomes.append((nome, nome))
    return nomes


def temas_cursor():
    return _temas(_pastas("icons"), ["cursors"])


def temas_com(subpasta):
    """Temas que têm a subpasta (ex.: openbox-3, metacity-1)."""
    return _temas(_pastas("themes"), [subpasta])


def papeis():
    lista = []
    for caminho in sorted(glob.glob(os.path.join(PAPEL_PASTA, "**", "*"), recursive=True)):
        if caminho.lower().endswith(PAPEL_EXT) and os.path.isfile(caminho):
            lista.append((caminho, os.path.relpath(caminho, PAPEL_PASTA)))
    return lista


# ---------------------------------------------------------------------------
#   aparência pelos arquivos do GTK (sabores sem ambiente próprio)
# ---------------------------------------------------------------------------

def gtk_ler(v):
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        cp.read(os.path.join(CONFIG, "gtk-3.0", "settings.ini"), encoding="utf-8")
    except configparser.Error:
        return
    if not cp.has_section("Settings"):
        return
    s = cp["Settings"]
    for chave, campo in (("gtk-theme-name", "gtk_tema"), ("gtk-icon-theme-name", "icones"),
                         ("gtk-cursor-theme-name", "cursor"), ("gtk-font-name", "fonte")):
        if s.get(chave):
            v[campo] = s[chave].strip().strip('"')
    try:
        v["cursor_tamanho"] = int(s.get("gtk-cursor-theme-size", v["cursor_tamanho"]))
    except (TypeError, ValueError):
        pass


def gtk_gravar(v):
    for versao in ("gtk-3.0", "gtk-4.0"):
        caminho = os.path.join(CONFIG, versao, "settings.ini")
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        cp.optionxform = str
        try:
            cp.read(caminho, encoding="utf-8")
        except configparser.Error:
            cp = configparser.ConfigParser(interpolation=None)
            cp.optionxform = str
        if not cp.has_section("Settings"):
            cp.add_section("Settings")
        cp["Settings"]["gtk-theme-name"] = v["gtk_tema"]
        cp["Settings"]["gtk-icon-theme-name"] = v["icones"]
        cp["Settings"]["gtk-cursor-theme-name"] = v["cursor"]
        cp["Settings"]["gtk-cursor-theme-size"] = str(int(v["cursor_tamanho"]))
        cp["Settings"]["gtk-font-name"] = v["fonte"]
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            cp.write(f, space_around_delimiters=False)
    # GTK 2
    gtk2 = os.path.join(HOME, ".gtkrc-2.0")
    txt = ler(gtk2) or ""
    for chave, valor in (("gtk-theme-name", f'"{v["gtk_tema"]}"'),
                         ("gtk-icon-theme-name", f'"{v["icones"]}"'),
                         ("gtk-cursor-theme-name", f'"{v["cursor"]}"'),
                         ("gtk-cursor-theme-size", str(int(v["cursor_tamanho"]))),
                         ("gtk-font-name", f'"{v["fonte"]}"')):
        txt = trocar_chave(txt, rf"^[ \t]*{chave}\s*=.*$", f"{chave}={valor}")
    gravar(gtk2, txt)
    # cursor do X (janelas sem GTK e o fundo da tela)
    gravar(os.path.join(HOME, ".icons", "default", "index.theme"),
           f"[Icon Theme]\nName=Default\nComment=Cursor (VoidBR Tweaks)\nInherits={v['cursor']}\n")
    xres = os.path.join(HOME, ".Xresources")
    txt = ler(xres) or ""
    txt = trocar_chave(txt, r"^[ \t]*Xcursor\.theme\s*:.*$", f"Xcursor.theme: {v['cursor']}")
    txt = trocar_chave(txt, r"^[ \t]*Xcursor\.size\s*:.*$", f"Xcursor.size: {int(v['cursor_tamanho'])}")
    gravar(xres, txt)
    if tem_x():
        rodar(["xrdb", "-merge", xres])
    # xsettingsd: os apps GTK abertos mudam na hora
    xs = os.path.join(CONFIG, "xsettingsd", "xsettingsd.conf")
    txt = ler(xs) or ""
    for chave, valor in (("Net/ThemeName", f'"{v["gtk_tema"]}"'),
                         ("Net/IconThemeName", f'"{v["icones"]}"'),
                         ("Gtk/CursorThemeName", f'"{v["cursor"]}"'),
                         ("Gtk/CursorThemeSize", str(int(v["cursor_tamanho"]))),
                         ("Gtk/FontName", f'"{v["fonte"]}"')):
        txt = trocar_chave(txt, rf"^[ \t]*{re.escape(chave)}\s+.*$", f"{chave} {valor}")
    gravar(xs, txt)
    if rodando("xsettingsd"):
        rodar(["pkill", "-HUP", "-u", str(os.getuid()), "-x", "xsettingsd"])
    # apps GNOME/libadwaita leem o gsettings
    if shutil.which("gsettings"):
        base = ["gsettings", "set", "org.gnome.desktop.interface"]
        for chave, val in (("gtk-theme", v["gtk_tema"]), ("icon-theme", v["icones"]),
                           ("cursor-theme", v["cursor"]),
                           ("cursor-size", str(int(v["cursor_tamanho"]))),
                           ("font-name", v["fonte"])):
            rodar(base + [chave, val])


# ---------------------------------------------------------------------------
#   papel de parede e teclado pelo voidbr-x11-apply (feh e xset)
# ---------------------------------------------------------------------------

def papel_ler(v):
    c = conf_ler()
    v["papel"] = c.get("VOIDBR_WALL", v["papel"])
    v["papel_modo"] = c.get("VOIDBR_WALL_MODE", v["papel_modo"])
    v["papel_trocar"] = c.get("VOIDBR_WALL_SLIDESHOW", "1" if v["papel_trocar"] else "0") == "1"


def papel_gravar(v):
    conf_gravar(VOIDBR_WALL=v["papel"], VOIDBR_WALL_MODE=v["papel_modo"],
                VOIDBR_WALL_SLIDESHOW="1" if v["papel_trocar"] else "0")
    if tem_x():
        rodar([APPLY, "papel"])


def teclado_ler(v):
    c = conf_ler()
    for chave, campo in (("VOIDBR_REPEAT_DELAY", "repeticao_atraso"),
                         ("VOIDBR_REPEAT_RATE", "repeticao_taxa")):
        try:
            v[campo] = int(c.get(chave, v[campo]))
        except (TypeError, ValueError):
            pass


def teclado_gravar(v):
    conf_gravar(VOIDBR_REPEAT_DELAY=int(v["repeticao_atraso"]),
                VOIDBR_REPEAT_RATE=int(v["repeticao_taxa"]))
    if tem_x():
        rodar([APPLY, "teclado"])


# ---------------------------------------------------------------------------
#   mouse e touchpad: /etc/X11/xorg.conf.d (pkexec voidbr-x11-input)
# ---------------------------------------------------------------------------

def entrada_ler(v):
    txt = ler(ARQ_INPUT)
    if not txt:
        return
    m = re.search(r'Identifier\s+"voidbr-touchpad".*?EndSection', txt, flags=re.S)
    if m:
        bloco = m.group(0)
        v["toque"] = bool(re.search(r'Option\s+"Tapping"\s+"(on|true|1)"', bloco, re.I))
        v["rolagem_natural"] = bool(re.search(r'Option\s+"NaturalScrolling"\s+"(on|true|1)"',
                                              bloco, re.I))
    m = re.search(r'Identifier\s+"voidbr-pointer".*?Option\s+"AccelSpeed"\s+"(-?[\d.]+)"', txt,
                  flags=re.S)
    if m:
        try:
            v["velocidade"] = int(round(float(m.group(1)) * 100))
        except ValueError:
            pass


def _xinput_props(v):
    """Aplica na sessão aberta (o arquivo do sistema vale no próximo login)."""
    if not (tem_x() and shutil.which("xinput")):
        return
    lista = saida(["xinput", "list", "--id-only"]) or ""
    for ident in lista.split():
        props = saida(["xinput", "list-props", ident]) or ""
        if "libinput Tapping Enabled (" in props:
            rodar(["xinput", "set-prop", ident, "libinput Tapping Enabled",
                   "1" if v["toque"] else "0"])
        if "libinput Natural Scrolling Enabled (" in props and "libinput Tapping Enabled (" in props:
            rodar(["xinput", "set-prop", ident, "libinput Natural Scrolling Enabled",
                   "1" if v["rolagem_natural"] else "0"])
        if "libinput Accel Speed (" in props:
            rodar(["xinput", "set-prop", ident, "libinput Accel Speed",
                   f"{int(v['velocidade']) / 100:.2f}"])


def entrada_gravar(v):
    args = [INPUT, "--toque", "on" if v["toque"] else "off",
            "--rolagem-natural", "on" if v["rolagem_natural"] else "off",
            "--velocidade", f"{int(v['velocidade']) / 100:.2f}"]
    if os.geteuid() == 0:
        cmd = args
    elif shutil.which("pkexec"):
        cmd = ["pkexec"] + args
    else:
        raise RuntimeError(_("pkexec não encontrado (pacote polkit)."))
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as erro:
        raise RuntimeError(_("não foi possível gravar o mouse e touchpad: %s") % erro)
    if r.returncode != 0:
        msg = (r.stderr or "").strip().splitlines()
        raise RuntimeError(_("mouse e touchpad não gravados (senha cancelada ou erro): %s")
                           % (msg[-1] if msg else r.returncode))
    _xinput_props(v)


# ---------------------------------------------------------------------------
#   gsettings (MATE e Cinnamon)
# ---------------------------------------------------------------------------

def gs_ler(esquema, chave, caminho=None):
    alvo = f"{esquema}:{caminho}" if caminho else esquema
    val = saida(["gsettings", "get", alvo, chave])
    if val is None:
        return None
    val = re.sub(r"^(uint32|int32|@as|@s)\s+", "", val)
    if val.startswith(("'", '"')) and val.endswith(("'", '"')):
        return val[1:-1]
    return val


def gs_gravar(esquema, chave, valor, caminho=None):
    alvo = f"{esquema}:{caminho}" if caminho else esquema
    if isinstance(valor, bool):
        valor = "true" if valor else "false"
    r = rodar(["gsettings", "set", alvo, chave, str(valor)])
    if r is None or r.returncode != 0:
        raise RuntimeError(_("gsettings não conseguiu gravar %s %s") % (alvo, chave))


def dconf_do_skel(prefixo):
    """O trecho do dconf do /etc/skel (ex.: /org/mate/) em formato do dconf dump."""
    db = os.path.join(SKEL, ".config", "dconf", "user")
    if not os.path.isfile(db) or not shutil.which("dconf"):
        return None
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "dconf"))
        shutil.copy2(db, os.path.join(tmp, "dconf", "user"))
        env = dict(os.environ, XDG_CONFIG_HOME=tmp)
        try:
            r = subprocess.run(["dconf", "dump", prefixo], capture_output=True, text=True,
                               env=env, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return r.stdout if r.returncode == 0 else None


def dconf_carregar(prefixo, texto):
    try:
        r = subprocess.run(["dconf", "load", prefixo], input=texto, text=True,
                           capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as erro:
        raise RuntimeError(str(erro))
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or _("dconf load falhou"))


def dconf_zerar(prefixo):
    r = rodar(["dconf", "reset", "-f", prefixo])
    if r is None or r.returncode != 0:
        raise RuntimeError(_("dconf reset falhou em %s") % prefixo)


# ---------------------------------------------------------------------------
#   o sabor (cada voidbr-<sabor>-tweaks preenche)
# ---------------------------------------------------------------------------

class Sabor:
    nome = "X11"                  # nome do sabor na tela ("Fluxbox")
    chave = "x11"                 # voidbr-<chave>-tweaks
    app_id = "org.voidbr.X11Tweaks"
    dominio = None                # gettext do app do sabor (textos próprios)
    subtitulo = ""
    rotulo_barra = None           # "🧱 Barra" ou "📊 Painel"
    campos = set()                # campos que o sabor deixa mudar (ver GRUPOS)
    PADRAO = {}                   # valores do padrão VoidBR
    arquivos_skel = []            # o que o Padrão VoidBR volta do /etc/skel (relativo ao HOME)
    arquivos_backup = []          # só vão para o backup (ex.: o banco do dconf)
    editar = []                   # [(rótulo do menu, arquivo)]
    dica_padrao_sabor = ""        # texto do diálogo do 🔵 Padrão <sabor>
    dica_padrao_voidbr = ""
    tooltip_sabor = ""
    tooltip_voidbr = ""
    nota_barra = None             # aviso no fim da aba da barra
    nota_aparencia = None         # aviso no fim da aba da aparência
    rotulo_trocar = None          # texto da troca automática do papel de parede
    nota_janelas = None
    opcoes_barra_altura = (20, 60, 2)

    # aparência: arquivos do GTK por padrão (MATE, Cinnamon e LXDE trocam)
    def ler_aparencia(self, v):
        gtk_ler(v)

    def gravar_aparencia(self, v):
        gtk_gravar(v)

    def ler_papel(self, v):
        papel_ler(v)

    def gravar_papel(self, v):
        papel_gravar(v)

    def ler_teclado(self, v):
        teclado_ler(v)

    def gravar_teclado(self, v):
        teclado_gravar(v)

    def ler_entrada(self, v):
        entrada_ler(v)

    def gravar_entrada(self, v):
        entrada_gravar(v)

    # o que cada sabor implementa (só os grupos que estão em campos)
    def ler_janelas(self, v):
        pass

    def gravar_janelas(self, v):
        pass

    def ler_barra(self, v):
        pass

    def gravar_barra(self, v):
        pass

    def ler_areas(self, v):
        pass

    def gravar_areas(self, v):
        pass

    def temas_janela(self):
        return []

    def rodando(self):
        return False

    def recarregar(self, grupos):
        """O sabor recarrega o que precisa depois de gravar (só se estiver rodando)."""

    def atalhos(self):
        return None               # [(teclas, ação)] ou None (sem a lista)

    def pos_padrao_voidbr(self):
        """Depois de copiar o skel (ex.: carregar o dconf). Devolve True se já valeu."""
        return False

    def padrao_sabor(self):
        """Volta o padrão de fábrica do sabor (o backup já foi feito). True se já valeu."""
        return False

    # usados pela janela
    def tem(self, campo):
        return campo in self.campos

    def tem_grupo(self, grupo):
        return any(c in self.campos for c in GRUPOS[grupo])


# ---------------------------------------------------------------------------
#   valores, aplicar e restaurar
# ---------------------------------------------------------------------------

def prefs_arquivo(sabor):
    return os.path.join(CONFIG, "voidbr", f"{sabor.chave}-tweaks.json")


def ler_prefs_app(sabor):
    try:
        with open(prefs_arquivo(sabor), encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_prefs_app(sabor, **valores):
    dados = ler_prefs_app(sabor)
    dados.update(valores)
    caminho = prefs_arquivo(sabor)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)
        f.write("\n")


def valores_atuais(sabor):
    v = json.loads(json.dumps(sabor.PADRAO))
    for grupo in GRUPOS:
        if not sabor.tem_grupo(grupo):
            continue
        try:
            getattr(sabor, f"ler_{grupo}")(v)
        except Exception as erro:  # noqa: BLE001 - um arquivo estranho não derruba o app
            print(_("não consegui ler %s: %s") % (NOMES_GRUPO[grupo], erro), file=sys.stderr)
    return v


def aplicar(sabor, v, antes, progresso=lambda _t: None):
    mudou = [g for g, chaves in GRUPOS.items()
             if sabor.tem_grupo(g) and any(c in sabor.campos and v.get(c) != antes.get(c)
                                           for c in chaves)]
    if not mudou:
        return []
    feito, erros = [], []
    for grupo in mudou:
        progresso(_("⏳ Aplicando: %s…") % NOMES_GRUPO[grupo])
        try:
            getattr(sabor, f"gravar_{grupo}")(v)
            feito.append(grupo)
        except Exception as erro:  # noqa: BLE001 - segue com os outros grupos
            erros.append(f"{NOMES_GRUPO[grupo]}: {erro}")
    gravar_prefs_app(sabor, valores={k: v[k] for k in v if k in sabor.campos})
    if feito and sabor.rodando():
        try:
            sabor.recarregar(set(feito))
        except Exception as erro:  # noqa: BLE001
            erros.append(str(erro))
    if erros:
        raise RuntimeError("; ".join(erros) + (" — " + _("Aplicado: %s.") %
                                               ", ".join(NOMES_GRUPO[g] for g in feito)
                                               if feito else ""))
    return [NOMES_GRUPO[g] for g in feito]


def _copiar(origem, destino):
    if os.path.isdir(origem) and not os.path.islink(origem):
        if os.path.lexists(destino):
            if os.path.isdir(destino) and not os.path.islink(destino):
                shutil.rmtree(destino)
            else:
                os.remove(destino)
        shutil.copytree(origem, destino, symlinks=True)
    else:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        if os.path.isdir(destino) and not os.path.islink(destino):
            shutil.rmtree(destino)
        shutil.copy2(origem, destino, follow_symlinks=False)


def fazer_backup(sabor, progresso=lambda _t: None):
    agora = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    pasta = os.path.join(HOME, f".voidbr-skel-backup-{agora}")
    n = 1
    while os.path.exists(pasta):
        pasta = os.path.join(HOME, f".voidbr-skel-backup-{agora}-{n}")
        n += 1
    progresso(_("⏳ Guardando os arquivos atuais em %s…") % pasta)
    for rel in (list(sabor.arquivos_skel) + list(sabor.arquivos_backup)
                + [os.path.relpath(CONF_X11, HOME), os.path.relpath(prefs_arquivo(sabor), HOME)]):
        origem = os.path.join(HOME, rel)
        if os.path.lexists(origem):
            _copiar(origem, os.path.join(pasta, rel))
    return pasta


def _limpar_xcursor():
    """Tira do ~/.Xresources as linhas do cursor gravadas pelo Tweaks (se o skel não o tiver)."""
    xres = os.path.join(HOME, ".Xresources")
    if os.path.lexists(os.path.join(SKEL, ".Xresources")):
        return
    txt = ler(xres)
    if txt and re.search(r"^[ \t]*Xcursor\.(theme|size)\s*:", txt, flags=re.M):
        gravar(xres, re.sub(r"^[ \t]*Xcursor\.(theme|size)\s*:.*\n?", "", txt, flags=re.M))


# arquivos que a aparência pelo GTK grava (entram no Padrão VoidBR de cada sabor)
ARQ_GTK = [".config/gtk-3.0/settings.ini", ".config/gtk-4.0/settings.ini", ".gtkrc-2.0",
           ".icons/default/index.theme", ".config/xsettingsd/xsettingsd.conf"]


def restaurar(sabor, base, progresso=lambda _t: None):
    """base: "voidbr" (o /etc/skel do VoidBR) ou "sabor" (o padrão de fábrica)."""
    pasta = fazer_backup(sabor, progresso)
    for arq in (CONF_X11, prefs_arquivo(sabor)):
        if os.path.isfile(arq):
            os.remove(arq)
    if base == "voidbr":
        progresso(_("⏳ Voltando as configurações do VoidBR…"))
        for rel in sabor.arquivos_skel:
            origem = os.path.join(SKEL, rel)
            destino = os.path.join(HOME, rel)
            if os.path.lexists(origem):
                _copiar(origem, destino)
            elif os.path.lexists(destino):
                # criado pelo Tweaks e não existe no skel: sai (está no backup)
                if os.path.isdir(destino) and not os.path.islink(destino):
                    shutil.rmtree(destino)
                else:
                    os.remove(destino)
        _limpar_xcursor()
        agora = sabor.pos_padrao_voidbr()
    else:
        progresso(_("⏳ Voltando o padrão original do %s…") % sabor.nome)
        agora = sabor.padrao_sabor()
    if tem_x():
        # papel de parede e teclado do voidbr-x11-apply: a troca automática antiga para
        rodar(["pkill", "-u", str(os.getuid()), "-f", "voidbr-change-wallpaper"])
        if base == "voidbr" and os.path.isfile(CONF_X11):
            rodar([APPLY, "tudo"])
    if base == "voidbr" and sabor.rodando() and not agora:
        try:
            sabor.recarregar(set(GRUPOS))
            agora = True
        except Exception:  # noqa: BLE001 - vale no próximo login
            agora = False
    return pasta, agora


# ---------------------------------------------------------------------------
#   interface
# ---------------------------------------------------------------------------

def _escolha(dd, opcoes, valor):
    for i, (v, _r) in enumerate(opcoes):
        if v == valor:
            dd.set_selected(i)
            return
    if valor not in (None, ""):
        # valor que não está na lista (ex.: tema removido): mostra mesmo assim
        opcoes.append((valor, _("%s (atual)") % valor))
        dd.get_model().append(_("%s (atual)") % valor)
        dd.set_selected(len(opcoes) - 1)


class JanelaTweaks(Gtk.ApplicationWindow):
    def __init__(self, app, sabor, aba_inicial=None):
        self.sabor = sabor
        self.titulo = f"VoidBR {sabor.nome} Tweaks"
        super().__init__(application=app, title=self.titulo)
        self.set_default_size(740, 700)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(self.get_display(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.css_fonte = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(self.get_display(), self.css_fonte,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        try:
            self.escala_fonte = min(ESCALA_MAX, max(ESCALA_MIN, float(
                ler_prefs_app(sabor).get("font_scale", 1.0))))
        except (TypeError, ValueError):
            self.escala_fonte = 1.0

        # --- cabeçalho: fonte à esquerda, menu à direita ---
        cab = Gtk.HeaderBar()
        cab.add_css_class("cabecalho-app")
        self.set_titlebar(cab)
        fonte = Gtk.Box()
        fonte.add_css_class("linked")
        self.b_menor = Gtk.Button(label="A−", tooltip_text=_("Diminuir a fonte (Ctrl -)"))
        self.b_escala = Gtk.Button(label="100%", tooltip_text=_("Tamanho normal (Ctrl 0)"))
        self.b_maior = Gtk.Button(label="A+", tooltip_text=_("Aumentar a fonte (Ctrl +)"))
        for b, passo in ((self.b_menor, -1), (self.b_escala, 0), (self.b_maior, 1)):
            b.add_css_class("botao-fonte")
            b.connect("clicked", lambda _b, p=passo: self.mudar_fonte(p))
            fonte.append(b)
        cab.pack_start(fonte)

        menu = Gio.Menu()
        for i, (rotulo, _arq) in enumerate(sabor.editar):
            menu.append(rotulo, f"win.editar{i}")
            acao = Gio.SimpleAction.new(f"editar{i}", None)
            acao.connect("activate", lambda *_a, n=i: self.ao_editar(n))
            self.add_action(acao)
        menu.append(_("ℹ️ Sobre / Créditos"), "win.sobre")
        bmenu = Gtk.MenuButton(icon_name="open-menu-symbolic")
        bmenu.set_menu_model(menu)
        cab.pack_end(bmenu)
        for nome, cb in (("sobre", self.ao_clicar_sobre),
                         ("fonte_mais", lambda *_a: self.mudar_fonte(1)),
                         ("fonte_menos", lambda *_a: self.mudar_fonte(-1)),
                         ("fonte_normal", lambda *_a: self.mudar_fonte(0))):
            acao = Gio.SimpleAction.new(nome, None)
            acao.connect("activate", cb)
            self.add_action(acao)
        app.set_accels_for_action("win.fonte_mais", ["<Control>plus", "<Control>equal",
                                                     "<Control>KP_Add"])
        app.set_accels_for_action("win.fonte_menos", ["<Control>minus", "<Control>KP_Subtract"])
        app.set_accels_for_action("win.fonte_normal", ["<Control>0", "<Control>KP_0"])
        self.aplicar_fonte()

        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        caixa.add_css_class("conteudo")
        for lado in ("top", "bottom", "start", "end"):
            getattr(caixa, f"set_margin_{lado}")(16)
        self.set_child(caixa)

        titulo = Gtk.Label(label=f"🛠️ {self.titulo}", xalign=0)
        titulo.add_css_class("titulo-app")
        caixa.append(titulo)
        sub = Gtk.Label(label=sabor.subtitulo, xalign=0, wrap=True)
        sub.add_css_class("subtitulo")
        caixa.append(sub)

        self.w = {}
        self.abas = Gtk.Notebook()
        self.abas.set_vexpand(True)
        self.abas.set_scrollable(True)
        self.indice_aba = {}
        for chave, rotulo, grupos, fabrica in (
                ("aparencia", _("🎨 Aparência"), ["aparencia"], self._aba_aparencia),
                ("janelas", _("🪟 Janelas"), ["janelas"], self._aba_janelas),
                ("barra", sabor.rotulo_barra or _("🧱 Barra"), ["barra"], self._aba_barra),
                ("papel", _("🖼️ Papel de parede"), ["papel"], self._aba_papel),
                ("areas", _("🗂️ Áreas de trabalho"), ["areas"], self._aba_areas),
                ("teclado", _("⌨️ Teclado, mouse e touchpad"), ["teclado", "entrada"],
                 self._aba_teclado)):
            if not any(sabor.tem_grupo(g) for g in grupos):
                continue
            rolagem = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            rolagem.set_child(fabrica())
            self.indice_aba[chave] = self.abas.append_page(rolagem, Gtk.Label(label=rotulo))
        sys.path.insert(0, "/usr/lib/voidbr")
        # modo de configuração (VoidBR / Padrão / Usuário) e perfis: voidbr-utils
        try:
            import voidbr_modo_ui
            self.modo_ui = voidbr_modo_ui
        except ImportError:
            self.modo_ui = None
        self.modo_regiao = None
        # aba "Idioma e região" (voidbr-utils): cada parte tem o próprio botão
        try:
            import voidbr_regiao_aba
            self.modo_regiao = voidbr_regiao_aba
            rolagem = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            rolagem.set_child(voidbr_regiao_aba.criar_aba(self))
            self.indice_aba["regiao"] = self.abas.append_page(
                rolagem, Gtk.Label(label=_("🌐 Idioma e região")))
        except ImportError:
            pass
        except Exception as erro:  # noqa: BLE001 - erro na aba não derruba o app
            print(_("aba Idioma e região desligada: %s") % erro, file=sys.stderr)
        # aba "Tela de login" (voidbr-sddm-themes)
        self.aba_login = None
        try:
            import voidbr_sddm_aba
            rolagem = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            try:
                self.aba_login = voidbr_sddm_aba.criar_aba(self, com_botao=False)
            except TypeError:  # voidbr-sddm-themes antigo: a aba vem com o botão próprio
                self.aba_login = voidbr_sddm_aba.criar_aba(self)
            rolagem.set_child(self.aba_login)
            self.indice_aba["login"] = self.abas.append_page(
                rolagem, Gtk.Label(label=_("🔐 Tela de login")))
        except ImportError:
            pass
        except Exception as erro:  # noqa: BLE001
            self.aba_login = None
            print(_("aba Tela de login desligada: %s") % erro, file=sys.stderr)
        caixa.append(self.abas)

        st = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        st.add_css_class("caixa-status")
        self.label_status = Gtk.Label(label="", xalign=0, wrap=True)
        st.append(self.label_status)
        caixa.append(st)

        linha = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        b_sabor = Gtk.Button(label=_("🔵 Padrão %s") % sabor.nome,
                             tooltip_text=sabor.tooltip_sabor or None)
        b_sabor.add_css_class("botao-azul")
        b_sabor.connect("clicked", lambda *_a: self.confirmar_restaurar("sabor"))
        b_voidbr = Gtk.Button(label=_("↩️ Padrão VoidBR"),
                              tooltip_text=sabor.tooltip_voidbr or None)
        b_voidbr.add_css_class("botao-laranja")
        b_voidbr.connect("clicked", lambda *_a: self.confirmar_restaurar("voidbr"))
        self.b_restaurar = (b_sabor, b_voidbr)
        self.b_aplicar = Gtk.Button(label=_("✅ Aplicar"))
        self.b_aplicar.add_css_class("botao-verde")
        self.b_aplicar.connect("clicked", self.ao_clicar_aplicar)
        if self.modo_ui:
            linha.append(self.modo_ui.criar_botao_usuario(self, sabor.nome, self.ao_mudar_modo))
            if hasattr(self.modo_ui, "criar_botao_perfis"):
                linha.append(self.modo_ui.criar_botao_perfis(self, self.ao_mudar_modo))
        for b in (b_sabor, b_voidbr, self.b_aplicar):
            linha.append(b)
        caixa.append(linha)
        if self.modo_regiao:
            try:
                self.modo_regiao.esconder_na_aba(self.abas, self.indice_aba.get("regiao"), linha)
            except AttributeError:
                pass

        self.recarregar()
        if aba_inicial in self.indice_aba:
            self.abas.set_current_page(self.indice_aba[aba_inicial])

    # ----- blocos de interface -----

    def _grade(self, titulo=None):
        g = Gtk.Grid(column_spacing=14, row_spacing=10)
        for lado in ("top", "bottom", "start", "end"):
            getattr(g, f"set_margin_{lado}")(14)
        g._linha = 0
        if titulo:
            self._secao(g, titulo)
        return g

    def _secao(self, g, texto):
        s = Gtk.Label(label=texto, xalign=0)
        s.add_css_class("secao")
        g.attach(s, 0, g._linha, 3, 1)
        g._linha += 1

    def _rotulo(self, g, texto, dica=None):
        r = Gtk.Label(label=texto, xalign=0, hexpand=True)
        r.add_css_class("rotulo-campo")
        g.attach(r, 0, g._linha, 1, 1)
        if dica:
            d = Gtk.Label(label=dica, xalign=0, wrap=True)
            d.add_css_class("dica")
            g.attach(d, 0, g._linha + 1, 3, 1)

    def _avanca(self, g, dica):
        g._linha += 2 if dica else 1

    def _chave(self, g, campo, texto, dica=None):
        if not self.sabor.tem(campo):
            return
        self._rotulo(g, texto, dica)
        sw = Gtk.Switch(halign=Gtk.Align.END, valign=Gtk.Align.CENTER)
        g.attach(sw, 1, g._linha, 2, 1)
        self._avanca(g, dica)
        self.w[campo] = ("chave", sw)

    def _lista(self, g, campo, texto, opcoes, dica=None):
        if not self.sabor.tem(campo):
            return
        self._rotulo(g, texto, dica)
        opcoes = list(opcoes)
        dd = Gtk.DropDown.new_from_strings([r for _v, r in opcoes])
        dd._opcoes = opcoes
        g.attach(dd, 1, g._linha, 2, 1)
        self._avanca(g, dica)
        self.w[campo] = ("lista", dd)

    def _escala(self, g, campo, texto, minimo, maximo, passo=1, sufixo="", dica=None):
        if not self.sabor.tem(campo):
            return
        self._rotulo(g, texto, dica)
        esc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimo, maximo, passo)
        esc.set_size_request(220, -1)
        esc.set_draw_value(False)
        val = Gtk.Label(xalign=1, width_chars=7)
        esc.connect("value-changed", lambda e: val.set_text(f"{int(e.get_value())}{sufixo}"))
        g.attach(esc, 1, g._linha, 1, 1)
        g.attach(val, 2, g._linha, 1, 1)
        self._avanca(g, dica)
        self.w[campo] = ("escala", esc)

    def _fonte(self, g, campo, texto, dica=None):
        if not self.sabor.tem(campo):
            return
        self._rotulo(g, texto, dica)
        bt = Gtk.FontDialogButton(dialog=Gtk.FontDialog(title=texto))
        bt.set_use_font(True)
        g.attach(bt, 1, g._linha, 2, 1)
        self._avanca(g, dica)
        self.w[campo] = ("fonte", bt)

    def _aviso(self, g, texto):
        a = Gtk.Label(label=texto, xalign=0, wrap=True)
        a.add_css_class("aviso")
        g.attach(a, 0, g._linha, 3, 1)
        g._linha += 1

    # ----- abas -----

    def _aba_aparencia(self):
        g = self._grade(_("Tema"))
        self._lista(g, "gtk_tema", _("Tema GTK"), temas_gtk(),
                    _("Visual dos apps GTK (Firefox, gerenciador de arquivos, este app…)."))
        self._lista(g, "icones", _("Ícones"), temas_icones())
        self._lista(g, "cursor", _("Cursor"), temas_cursor())
        self._escala(g, "cursor_tamanho", _("Tamanho do cursor"), 16, 48, 4, " px")
        self._fonte(g, "fonte", _("Fonte dos apps"))
        self._aviso(g, self.sabor.nota_aparencia or
                    _("Apps que já estavam abertos podem precisar ser abertos de novo."))
        return g

    def _aba_janelas(self):
        s = self.sabor
        g = self._grade(_("Janelas"))
        self._lista(g, "tema_janela", _("Tema das bordas e títulos"), s.temas_janela())
        self._lista(g, "destaque", _("Cor de destaque"), getattr(s, "destaques", DESTAQUES),
                    _("Borda da janela em foco."))
        self._escala(g, "borda", _("Largura da borda"), 0, 10, 1, " px")
        self._escala(g, "espaco", _("Espaço entre as janelas"), 0, 30, 2, " px")
        self._lista(g, "foco", _("Foco"), FOCOS)
        self._lista(g, "botoes", _("Botões da barra de título"), BOTOES)
        if s.nota_janelas:
            self._aviso(g, s.nota_janelas)
        return g

    def _aba_barra(self):
        s = self.sabor
        g = self._grade(s.rotulo_barra.split(" ", 1)[-1] if s.rotulo_barra else _("Barra"))
        self._lista(g, "barra_posicao", _("Posição na tela"), POSICOES)
        mn, mx, passo = s.opcoes_barra_altura
        self._escala(g, "barra_altura", _("Altura"), mn, mx, passo, " px")
        self._chave(g, "barra_esconder", _("Esconder sozinha"),
                    _("Aparece quando o mouse encosta na borda da tela."))
        if s.nota_barra:
            self._aviso(g, s.nota_barra)
        return g

    def _aba_papel(self):
        g = self._grade(_("Papel de parede"))
        self.op_papel = papeis()
        self._lista(g, "papel", _("Imagem"), self.op_papel,
                    _("Imagens de %s (voidbr-wallpapers).") % PAPEL_PASTA)
        if self.sabor.tem("papel"):
            botao = Gtk.Button(label=_("📂 Escolher outra imagem…"), halign=Gtk.Align.START)
            botao.connect("clicked", self.ao_escolher_imagem)
            g.attach(botao, 0, g._linha, 3, 1)
            g._linha += 1
        self._lista(g, "papel_modo", _("Modo"), MODOS_PAPEL)
        self._chave(g, "papel_trocar", self.sabor.rotulo_trocar or _("Trocar sozinho (a cada 1 minuto)"),
                    _("Sorteia uma das imagens do VoidBR; começa pela escolhida acima."))
        return g

    def _aba_areas(self):
        g = self._grade(_("Áreas de trabalho"))
        self._escala(g, "areas", _("Quantidade"), 1, 12, 1, "",
                     _("Telas virtuais para separar as janelas."))
        return g

    def _aba_teclado(self):
        g = self._grade(_("Teclado"))
        self._aviso(g, _("ℹ️ O layout do teclado é o do sistema, o mesmo do terminal e da tela "
                       "de login: troque na aba 🌐 Idioma e região."))
        self._escala(g, "repeticao_atraso", _("Atraso para repetir a tecla"), 150, 1000, 50, " ms")
        self._escala(g, "repeticao_taxa", _("Velocidade da repetição"), 10, 80, 5, "/s")
        if self.sabor.tem_grupo("entrada"):
            self._secao(g, _("Mouse e touchpad"))
            self._chave(g, "toque", _("Tocar para clicar"), _("Só para touchpads."))
            self._chave(g, "rolagem_natural", _("Rolagem natural"),
                        _("Rolagem invertida, como no celular."))
            self._escala(g, "velocidade", _("Velocidade do ponteiro"), -100, 100, 10, "",
                         _("0 é o normal."))
            if not self.sabor.tem("entrada_sessao"):
                self._aviso(g, _("🔑 Vale para todos os usuários: pede a senha de administrador. "
                               "Muda na hora e fica gravado para os próximos logins."))
        self.g_atalhos = None
        if self.sabor.atalhos() is not None:
            self._secao(g, _("Atalhos"))
            self.g_atalhos = g
            self.l_atalhos = []
        return g

    def _mostrar_atalhos(self):
        if self.g_atalhos is None:
            return
        g = self.g_atalhos
        for w in self.l_atalhos:
            g.remove(w)
        self.l_atalhos = []
        linha = g._linha
        for tecla, descr in self.sabor.atalhos() or []:
            t = Gtk.Label(label=tecla, xalign=0)
            t.add_css_class("atalho")
            d = Gtk.Label(label=descr, xalign=0, hexpand=True, wrap=True)
            g.attach(t, 0, linha, 1, 1)
            g.attach(d, 1, linha, 2, 1)
            self.l_atalhos += [t, d]
            linha += 1
        if self.sabor.editar:
            nota = Gtk.Label(label=_("Para mudar os atalhos: menu ☰ → %s.")
                             % self.sabor.editar[0][0], xalign=0, wrap=True)
            nota.add_css_class("dica")
            g.attach(nota, 0, linha, 3, 1)
            self.l_atalhos.append(nota)

    # ----- valores <-> interface -----

    def mostrar(self, v):
        for campo, (tipo, w) in self.w.items():
            val = v.get(campo)
            if tipo == "chave":
                w.set_active(bool(val))
            elif tipo == "lista":
                _escolha(w, w._opcoes, val)
            elif tipo == "escala":
                try:
                    w.set_value(float(val))
                except (TypeError, ValueError):
                    pass
            elif tipo == "fonte" and val:
                from gi.repository import Pango
                w.set_font_desc(Pango.FontDescription.from_string(str(val)))
        self._mostrar_atalhos()

    def coletar(self):
        v = dict(self.antes)
        for campo, (tipo, w) in self.w.items():
            if tipo == "chave":
                v[campo] = w.get_active()
            elif tipo == "lista":
                i = w.get_selected()
                if 0 <= i < len(w._opcoes):
                    v[campo] = w._opcoes[i][0]
            elif tipo == "escala":
                v[campo] = int(w.get_value())
            elif tipo == "fonte":
                desc = w.get_font_desc()
                if desc is not None:
                    v[campo] = desc.to_string()
        return v

    def recarregar(self):
        self.modo_pendente = None
        self.antes = valores_atuais(self.sabor)
        self.mostrar(self.antes)
        self.status(_("✔ Pronto.") if self.sabor.rodando() else
                    _("✔ Pronto — o %s não está rodando: as mudanças valem no próximo login.")
                    % self.sabor.nome)

    def ao_mudar_modo(self, texto):
        # botões "👤 Usuário" e "🗂️ Perfis": a configuração pode ter mudado
        self.recarregar()
        self.status(texto)

    def status(self, texto):
        if self.modo_ui:
            texto = "%s\n%s" % (texto, self.modo_ui.texto_status(self.sabor.nome))
        self.label_status.set_text(texto)
        return False

    # ----- botões -----

    def ao_clicar_aplicar(self, *_args):
        pendente = getattr(self.aba_login, "pendente", None)
        if pendente is not None and pendente():
            self.aba_login.aplicar()
        v = self.coletar()
        self.b_aplicar.set_sensitive(False)

        def tarefa():
            try:
                feito = aplicar(self.sabor, v, self.antes, lambda t: GLib.idle_add(self.status, t))
                GLib.idle_add(self._fim, feito, v, None)
            except Exception as erro:  # noqa: BLE001 - mostra qualquer falha ao usuário
                GLib.idle_add(self._fim, None, v, str(erro))
        threading.Thread(target=tarefa, daemon=True).start()

    def _fim(self, feito, v, erro):
        self.b_aplicar.set_sensitive(True)
        if erro:
            self.antes = valores_atuais(self.sabor)
            self.status(f"⚠️ {erro}")
        elif not feito:
            if not getattr(self.aba_login, "ocupado", False):
                self.status(_("ℹ️ Nada mudou."))
        else:
            self.antes = v
            if self.sabor.rodando():
                self.status(_("✅ Aplicado: %s.") % ", ".join(feito))
            else:
                self.status(_("✅ Aplicado: %s. Vale no próximo login.") % ", ".join(feito))
        return False

    def confirmar_restaurar(self, base):
        s = self.sabor
        if base == "voidbr":
            msg = _("Restaurar o padrão VoidBR?")
            detalhe = s.dica_padrao_voidbr or _(
                "A configuração do %s volta ao padrão do VoidBR. Os arquivos atuais ficam "
                "guardados em ~/.voidbr-skel-backup-<data>.") % s.nome
        else:
            msg = _("Voltar ao %s original?") % s.nome
            detalhe = s.dica_padrao_sabor or _(
                "O %s volta à configuração de fábrica, sem nada do VoidBR. Os arquivos atuais "
                "ficam guardados em ~/.voidbr-skel-backup-<data>.") % s.nome
        dlg = Gtk.AlertDialog(message=msg, detail=detalhe, buttons=[_("Cancelar"), _("Restaurar")],
                              cancel_button=0, default_button=1)
        dlg.choose(self, None, self._resposta_restaurar, base)

    def _resposta_restaurar(self, dlg, res, base):
        try:
            if dlg.choose_finish(res) != 1:
                return
        except GLib.Error:
            return
        # marca o modo ANTES de restaurar (ao sair do modo Usuário, o voidbr-modo
        # guarda a configuração dele, que ainda está intacta)
        if self.modo_ui:
            ok, msg = self.modo_ui.marcar("voidbr" if base == "voidbr" else "padrao")
            if not ok:
                self.status("⚠️ " + msg)
                return
        for b in (self.b_aplicar, *self.b_restaurar):
            b.set_sensitive(False)

        def tarefa():
            try:
                pasta, agora = restaurar(self.sabor, base, lambda t: GLib.idle_add(self.status, t))
                GLib.idle_add(self._fim_restaurar, base, pasta, agora, None)
            except Exception as erro:  # noqa: BLE001
                GLib.idle_add(self._fim_restaurar, base, None, False, str(erro))
        threading.Thread(target=tarefa, daemon=True).start()

    def _fim_restaurar(self, base, pasta, agora, erro):
        for b in (self.b_aplicar, *self.b_restaurar):
            b.set_sensitive(True)
        if erro:
            self.status(f"⚠️ {erro}")
            return False
        nome = "VoidBR" if base == "voidbr" else self.sabor.nome
        self.recarregar()
        if agora:
            self.status(_("✅ Padrão %s restaurado e aplicado. Backup em %s.") % (nome, pasta))
        else:
            self.status(_("✅ Padrão %s restaurado; vale no próximo login. Backup em %s.")
                        % (nome, pasta))
        return False

    def ao_escolher_imagem(self, *_args):
        dlg = Gtk.FileDialog(title=_("Imagem do papel de parede"), modal=True)
        filtro = Gtk.FileFilter()
        filtro.set_name(_("Imagens"))
        for ext in PAPEL_EXT:
            filtro.add_pattern("*" + ext)
            filtro.add_pattern("*" + ext.upper())
        filtros = Gio.ListStore.new(Gtk.FileFilter)
        filtros.append(filtro)
        dlg.set_filters(filtros)
        if os.path.isdir(PAPEL_PASTA):
            dlg.set_initial_folder(Gio.File.new_for_path(PAPEL_PASTA))

        def fim(d, res):
            try:
                arq = d.open_finish(res)
            except GLib.Error:
                return
            caminho = arq.get_path()
            if caminho and "papel" in self.w:
                dd = self.w["papel"][1]
                _escolha(dd, dd._opcoes, caminho)
        dlg.open(self, None, fim)

    def ao_editar(self, n):
        rotulo, arq = self.sabor.editar[n]
        if not os.path.exists(arq):
            self.status(_("⚠️ %s não existe.") % arq)
            return
        try:
            Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(arq).get_uri(), None)
            self.status(_("ℹ️ %s aberto no editor. Vale depois de salvar e recarregar o %s.")
                        % (arq, self.sabor.nome))
        except GLib.Error as erro:
            self.status(_("⚠️ Não consegui abrir o editor: %s") % erro.message)

    # ----- fonte do app -----

    def aplicar_fonte(self):
        nome = Gtk.Settings.get_default().props.gtk_font_name or ""
        m = re.search(r"(\d+(?:\.\d+)?)\s*$", nome)
        base = float(m.group(1)) if m else 11.0
        s = self.escala_fonte
        self.css_fonte.load_from_data((
            f"window, window * {{ font-size: {base * s:.1f}pt; }}\n"
            f".titulo-app {{ font-size: {20 * s:.0f}px; }}\n"
            f".subtitulo {{ font-size: {12 * s:.0f}px; }}\n"
            f".dica {{ font-size: {11 * s:.0f}px; }}\n").encode("utf-8"))
        for w in Gtk.Window.list_toplevels():
            w.queue_resize()
        self.b_escala.set_label(f"{round(s * 100)}%")
        self.b_menor.set_sensitive(s > ESCALA_MIN + 0.001)
        self.b_maior.set_sensitive(s < ESCALA_MAX - 0.001)

    def mudar_fonte(self, passo):
        nova = 1.0 if passo == 0 else round(self.escala_fonte + 0.1 * passo, 2)
        nova = min(ESCALA_MAX, max(ESCALA_MIN, nova))
        if nova == self.escala_fonte and passo:
            return
        self.escala_fonte = nova
        self.aplicar_fonte()
        try:
            gravar_prefs_app(self.sabor, font_scale=nova)
        except OSError:
            pass

    def ao_clicar_sobre(self, *_args):
        sobre = Gtk.AboutDialog(transient_for=self, modal=True)
        sobre.set_program_name(self.titulo)
        sobre.set_version(getattr(self.sabor, "versao", VERSAO))
        sobre.set_comments(self.sabor.subtitulo)
        sobre.set_authors(["Vilmar Catafesta <vcatafesta@gmail.com>"])
        sobre.set_copyright("© 2026 Vilmar Catafesta")
        sobre.set_website("https://voidbr.org")
        sobre.set_website_label("voidbr.org")
        sobre.set_license_type(Gtk.License.BSD)
        sobre.set_logo_icon_name(self.sabor.app_id)
        sobre.present()


class AppTweaks(Gtk.Application):
    def __init__(self, sabor, aba=None):
        super().__init__(application_id=sabor.app_id,
                         flags=getattr(Gio.ApplicationFlags, "DEFAULT_FLAGS",
                                       Gio.ApplicationFlags.FLAGS_NONE))
        self.sabor = sabor
        self.aba = aba

    def do_activate(self):
        janela = self.props.active_window or JanelaTweaks(self, self.sabor, self.aba)
        janela.present()


def main(sabor):
    args = sys.argv[1:]
    nome_app = f"voidbr-{sabor.chave}-tweaks"
    if "--version" in args:
        print(f"{nome_app} {getattr(sabor, 'versao', VERSAO)}")
        return 0
    if "--help" in args or "-h" in args:
        print(_("Uso: %s [--aba aparencia|janelas|barra|papel|areas|teclado|regiao|login]\n"
                "       %s --padrao-voidbr | --padrao-%s") % (nome_app, nome_app, sabor.chave))
        return 0
    if "--padrao-voidbr" in args or f"--padrao-{sabor.chave}" in args:
        base = "voidbr" if "--padrao-voidbr" in args else "sabor"
        # marca o modo antes (ao sair do modo Usuário, a configuração dele é guardada)
        rodar(["voidbr-modo", "--quiet", "--marcar", "voidbr" if base == "voidbr" else "padrao"])
        pasta, agora = restaurar(sabor, base, print)
        nome = "VoidBR" if base == "voidbr" else sabor.nome
        if agora:
            print(_("Padrão %s restaurado. Backup em %s") % (nome, pasta))
        else:
            print(_("Padrão %s restaurado. Backup em %s (vale no próximo login)") % (nome, pasta))
        return 0
    aba = None
    if "--aba" in args:
        i = args.index("--aba")
        aba = args[i + 1] if i + 1 < len(args) else None
    return AppTweaks(sabor, aba).run([sys.argv[0]])
