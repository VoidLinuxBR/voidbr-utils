# -*- coding: utf-8 -*-
#
#   voidbr_modo_ui.py
#   Created: ter 15 dez 2026 12:00:00 -04
#   Updated: ter 15 dez 2026 11:59:30 -04
#
#   Copyright (c) 2026, Vilmar Catafesta <vcatafesta@gmail.com>
#   Copyright (c) 2026, VoidLinuxBR Team
#   Assembled By Vilmar Catafesta for the VoidBR project.
#   All rights reserved.
#
#   ChangeLog:
#   - v1.0 (2026-12-15): Versão inicial — modo de configuração do usuário nos
#     voidbr-*-tweaks (VoidBR, Padrão do ambiente ou Usuário), pelo voidbr-modo:
#     botão "👤 Usuário" (com a opção de restaurar a configuração guardada),
#     texto do modo para a barra de status e marcar() para os botões de padrão.
#     Textos traduzidos (gettext, domínio voidbr_modo_ui).
#
#   Licença BSD (a mesma dos voidbr-*-tweaks).
##############################################################################
"""
Modo de configuração do usuário nos VoidBR Tweaks.

    voidbr       padrão VoidBR (sem marca também é este)
    padrao       padrão do ambiente (botão "🔵 Padrão <ambiente>")
    usuario      configuração própria: os pacotes não mexem na pasta dele

Uso no app (GTK4):
    sys.path.insert(0, "/usr/lib/voidbr")
    import voidbr_modo_ui
    botao = voidbr_modo_ui.criar_botao_usuario(janela, "Plasma", depois)
    janela.status(voidbr_modo_ui.texto_status("Plasma"))
    # no Aplicar, ANTES de gravar os valores dos botões de padrão:
    ok, msg = voidbr_modo_ui.marcar("voidbr")     # ou "padrao"

marcar() guarda a configuração do usuário em ~/.config/voidbr/usuario/ quando
ele sai do modo Usuário; o botão "👤 Usuário" oferece restaurá-la.
depois(texto) é chamado depois de trocar de modo (o app recarrega e mostra).
"""

import gettext
import os
import subprocess

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk, GLib  # noqa: E402

VERSAO = "1.0"
DOMINIO = "voidbr_modo_ui"
_ = gettext.translation(DOMINIO, "/usr/share/locale", fallback=True).gettext

VOIDBR_MODO = os.environ.get("VOIDBR_MODO", "/usr/local/bin/voidbr-modo")

CSS = b"""
button.botao-usuario { background: linear-gradient(180deg, #a78bfa, #7c3aed); color: white;
    font-weight: bold; border: none; padding: 6px 14px; }
button.botao-usuario:hover { background: #a78bfa; }
"""
_css_ok = False


def _rodar(*args):
    """Roda o voidbr-modo. Devolve (código, saída, erro)."""
    try:
        p = subprocess.run([VOIDBR_MODO, *args], capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)


def disponivel():
    return os.access(VOIDBR_MODO, os.X_OK)


def modo_atual():
    if not disponivel():
        return "voidbr"
    cod, saida, _erro = _rodar()
    return saida if cod == 0 and saida in ("voidbr", "padrao", "usuario") else "voidbr"


def guardada():
    """Data da configuração guardada do usuário, ou None."""
    if not disponivel():
        return None
    cod, saida, _erro = _rodar("--guardada")
    return (saida or None) if cod == 0 else None


def nome(modo, ambiente):
    return {"voidbr": _("VoidBR"),
            "padrao": _("Padrão %s") % ambiente,
            "usuario": _("Usuário")}.get(modo, _("VoidBR"))


def texto_status(ambiente):
    return _("Modo de configuração: %s") % nome(modo_atual(), ambiente)


def marcar(modo):
    """Troca a marca do modo (sem copiar o /etc/skel). Devolve (ok, mensagem)."""
    if not disponivel():
        return True, ""
    if modo_atual() == modo:
        return True, ""
    cod, saida, erro = _rodar("--quiet", "--marcar", modo)
    return cod == 0, (erro or saida)


def _aplicar_css():
    global _css_ok
    if _css_ok:
        return
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    _css_ok = True


def criar_botao_usuario(janela, ambiente, depois=None):
    """Botão "👤 Usuário". depois(texto) é chamado com o resultado."""
    _aplicar_css()
    botao = Gtk.Button(label=_("👤 Usuário"))
    botao.add_css_class("botao-usuario")
    botao.set_tooltip_text(_("Usar a sua própria configuração: as atualizações dos "
                             "pacotes não mexem mais na sua pasta"))
    botao.set_sensitive(disponivel())

    def avisar(texto):
        if depois:
            depois(texto)

    def trocar(restaurar):
        args = ["--quiet", "usuario"] + (["--restaurar"] if restaurar else [])
        cod, _saida, erro = _rodar(*args)
        if cod != 0:
            avisar("⚠️ " + (erro or _("não foi possível trocar o modo")))
        elif restaurar:
            avisar(_("👤 Modo Usuário: a sua configuração foi restaurada. Saia e entre "
                     "na sessão para ver tudo como era."))
        else:
            avisar(_("👤 Modo Usuário: as atualizações dos pacotes não mexem mais "
                     "na sua pasta."))

    def ao_clicar(*_args):
        if modo_atual() == "usuario":
            avisar(_("👤 Você já está no modo Usuário."))
            return
        data = guardada()
        if data:
            dlg = Gtk.AlertDialog(
                message=_("Voltar para o modo Usuário?"),
                detail=_("Há uma configuração sua guardada em %s, de quando você saiu "
                         "do modo Usuário.\n\nRestaurar: volta essa configuração (o que "
                         "está agora vai para um backup).\nManter como está: fica a "
                         "configuração atual, e daqui em diante ela é sua.") % data)
            dlg.set_buttons([_("Cancelar"), _("Manter como está"), _("Restaurar")])
            dlg.set_default_button(2)
        else:
            dlg = Gtk.AlertDialog(
                message=_("Usar o modo Usuário?"),
                detail=_("A configuração atual passa a ser sua: as atualizações dos "
                         "pacotes não mexem mais na sua pasta.\n\nPara voltar ao padrão "
                         "depois, use ↩️ Padrão VoidBR ou 🔵 Padrão %s.") % ambiente)
            dlg.set_buttons([_("Cancelar"), _("Usar modo Usuário")])
            dlg.set_default_button(1)
        dlg.set_cancel_button(0)

        def resposta(d, res):
            try:
                escolha = d.choose_finish(res)
            except GLib.Error:
                return
            if escolha == 0:
                return
            trocar(restaurar=bool(data) and escolha == 2)
        dlg.choose(janela, None, resposta)

    botao.connect("clicked", ao_clicar)
    return botao
