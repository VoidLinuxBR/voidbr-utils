# -*- coding: utf-8 -*-
#
#   voidbr_modo_ui.py
#   Created: ter 15 dez 2026 11:59:30 -04
#   Updated: ter 15 dez 2026 12:54:18 -04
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
#   - v1.1 (2026-12-15): botão "🗂️ Perfis" e janela Perfis e backups (voidbr-modo
#     perfil/backup): salvar, carregar e apagar perfis da ~/.config; restaurar e
#     apagar os ~/.voidbr-skel-backup-*. Carregar/restaurar encerra a sessão na
#     hora, para o ambiente não gravar por cima. modo_atual() lê o arquivo direto.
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
    perfis = voidbr_modo_ui.criar_botao_perfis(janela, depois)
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
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk, GLib  # noqa: E402

VERSAO = "1.1"
DOMINIO = "voidbr_modo_ui"
_ = gettext.translation(DOMINIO, "/usr/share/locale", fallback=True).gettext

VOIDBR_MODO = os.environ.get("VOIDBR_MODO", "/usr/local/bin/voidbr-modo")

CSS = b"""
button.botao-usuario { background: linear-gradient(180deg, #a78bfa, #7c3aed); color: white;
    font-weight: bold; border: none; padding: 6px 14px; }
button.botao-usuario:hover { background: #a78bfa; }
button.botao-perfis { background: linear-gradient(180deg, #2dd4bf, #0d9488); color: white;
    font-weight: bold; border: none; padding: 6px 14px; }
button.botao-perfis:hover { background: #2dd4bf; }
button.perfis-azul { background: linear-gradient(180deg, #60a5fa, #2563eb); color: white;
    font-weight: bold; border: none; padding: 6px 14px; }
button.perfis-azul:hover { background: #60a5fa; }
button.perfis-vermelho { background: linear-gradient(180deg, #f87171, #dc2626); color: white;
    font-weight: bold; border: none; padding: 6px 14px; }
button.perfis-vermelho:hover { background: #f87171; }
button.perfis-azul:disabled, button.perfis-vermelho:disabled, button.botao-perfis:disabled {
    opacity: 0.5; }
list.perfis-lista, list.perfis-lista row { background-color: alpha(currentColor, 0.05); color: inherit; }
list.perfis-lista row:selected { background-color: alpha(#2dd4bf, 0.35); }
list.perfis-lista row:hover { background-color: alpha(currentColor, 0.10); }
.perfis-nome { font-weight: bold; }
.perfis-detalhe { opacity: 0.7; font-size: smaller; }
.perfis-info { opacity: 0.85; }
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


ARQ_MODO = os.path.join(os.path.expanduser("~"), ".config", "voidbr", "modo")


def modo_atual():
    """O mesmo que o voidbr-modo mostra (sem marca = voidbr), lido direto do arquivo."""
    try:
        with open(ARQ_MODO, encoding="utf-8") as f:
            m = f.readline().strip()
    except OSError:
        m = ""
    return m if m in ("voidbr", "padrao", "usuario") else "voidbr"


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


# ---------------------------------------------------------------------------
# Perfis e backups (voidbr-modo perfil / backup)
# ---------------------------------------------------------------------------
def _listar(tipo):
    """[(nome, data, tamanho)] dos perfis ou dos backups."""
    cod, saida, _erro = _rodar(tipo, "listar")
    if cod != 0:
        return []
    itens = []
    for linha in saida.splitlines():
        partes = (linha.split("\t") + ["", "", ""])[:3]
        if partes[0]:
            itens.append(tuple(partes))
    return itens


class _JanelaPerfis(Gtk.Window):
    def __init__(self, pai, depois):
        super().__init__(title=_("Perfis e backups"), transient_for=pai, modal=True,
                         default_width=600, default_height=540)
        _aplicar_css()
        self.depois = depois
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for lado in ("top", "bottom", "start", "end"):
            getattr(caixa, f"set_margin_{lado}")(16)
        self.set_child(caixa)

        abas = Gtk.Notebook(vexpand=True)
        caixa.append(abas)

        # --- perfis ---
        pg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for lado in ("top", "bottom", "start", "end"):
            getattr(pg, f"set_margin_{lado}")(10)
        info = Gtk.Label(label=_("Um perfil é uma cópia da sua configuração (~/.config, sem "
                                 "navegadores e caches). Carregar um perfil passa para o modo "
                                 "Usuário."), xalign=0, wrap=True)
        info.add_css_class("perfis-info")
        pg.append(info)
        self.lista_perfis = self._lista(pg)
        linha = Gtk.Box(spacing=8)
        self.nome = Gtk.Entry(hexpand=True, placeholder_text=_("Nome do novo perfil"))
        self.nome.connect("activate", self.ao_salvar)
        b = Gtk.Button(label=_("💾 Salvar a configuração atual"))
        b.add_css_class("botao-perfis")
        b.connect("clicked", self.ao_salvar)
        linha.append(self.nome)
        linha.append(b)
        pg.append(linha)
        linha = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        b = Gtk.Button(label=_("🗑️ Apagar"))
        b.add_css_class("perfis-vermelho")
        b.connect("clicked", lambda *_a: self.ao_apagar("perfil", self.lista_perfis))
        linha.append(b)
        b = Gtk.Button(label=_("📂 Carregar"))
        b.add_css_class("perfis-azul")
        b.connect("clicked", self.ao_carregar)
        linha.append(b)
        pg.append(linha)
        abas.append_page(pg, Gtk.Label(label=_("🗂️ Perfis")))

        # --- backups ---
        pg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for lado in ("top", "bottom", "start", "end"):
            getattr(pg, f"set_margin_{lado}")(10)
        info = Gtk.Label(label=_("Cópias dos arquivos que o padrão VoidBR substituiu (nas "
                                 "atualizações ou nos botões de padrão). Restaurar passa para "
                                 "o modo Usuário."), xalign=0, wrap=True)
        info.add_css_class("perfis-info")
        pg.append(info)
        self.lista_backups = self._lista(pg)
        linha = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        b = Gtk.Button(label=_("🗑️ Apagar"))
        b.add_css_class("perfis-vermelho")
        b.connect("clicked", lambda *_a: self.ao_apagar("backup", self.lista_backups))
        linha.append(b)
        b = Gtk.Button(label=_("↩️ Restaurar"))
        b.add_css_class("perfis-azul")
        b.connect("clicked", self.ao_restaurar)
        linha.append(b)
        pg.append(linha)
        abas.append_page(pg, Gtk.Label(label=_("🗄️ Backups")))

        self.status = Gtk.Label(label="", xalign=0, wrap=True)
        caixa.append(self.status)
        self.ocupado = False
        self.recarregar()

    # ----- lista -----
    def _lista(self, pagina):
        rolagem = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        rolagem.add_css_class("frame")
        lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        lista.add_css_class("perfis-lista")
        rolagem.set_child(lista)
        pagina.append(rolagem)
        return lista

    def _encher(self, lista, itens, vazio):
        while (filho := lista.get_first_child()) is not None:
            lista.remove(filho)
        if not itens:
            r = Gtk.ListBoxRow(selectable=False, activatable=False)
            r.nome = None
            r.set_child(Gtk.Label(label=vazio, margin_top=12, margin_bottom=12))
            lista.append(r)
            return
        for nome, data, tam in itens:
            r = Gtk.ListBoxRow()
            r.nome = nome
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2,
                        margin_top=6, margin_bottom=6, margin_start=10, margin_end=10)
            n = Gtk.Label(label=nome, xalign=0)
            n.add_css_class("perfis-nome")
            d = Gtk.Label(label="%s  ·  %s" % (data, tam), xalign=0)
            d.add_css_class("perfis-detalhe")
            c.append(n)
            c.append(d)
            r.set_child(c)
            lista.append(r)

    def recarregar(self):
        self.perfis = _listar("perfil")
        self._encher(self.lista_perfis, self.perfis, _("Nenhum perfil salvo."))
        self._encher(self.lista_backups, _listar("backup"), _("Nenhum backup."))

    def _escolhido(self, lista):
        r = lista.get_selected_row()
        nome = getattr(r, "nome", None) if r else None
        if not nome:
            self.status.set_text(_("ℹ️ Escolha um item da lista."))
        return nome

    # ----- tarefas (em segundo plano: a cópia pode demorar) -----
    def _rodar_fundo(self, args, fim):
        if self.ocupado:
            return
        self.ocupado = True
        self.set_sensitive(False)
        self.status.set_text(_("⏳ Aguarde…"))

        def tarefa():
            res = _rodar(*args)
            GLib.idle_add(self._fim_fundo, res, fim)
        threading.Thread(target=tarefa, daemon=True).start()

    def _fim_fundo(self, res, fim):
        self.ocupado = False
        self.set_sensitive(True)
        cod, saida, erro = res
        self.recarregar()
        if cod != 0:
            self.status.set_text("⚠️ " + (erro or _("não foi possível concluir")))
        else:
            fim(saida)
        return False

    def _perguntar(self, mensagem, detalhe, botao, acao):
        dlg = Gtk.AlertDialog(message=mensagem, detail=detalhe)
        dlg.set_buttons([_("Cancelar"), botao])
        dlg.set_cancel_button(0)
        dlg.set_default_button(1)

        def resposta(d, res):
            try:
                if d.choose_finish(res) == 1:
                    acao()
            except GLib.Error:
                pass
        dlg.choose(self, None, resposta)

    # ----- botões -----
    def ao_salvar(self, *_args):
        nome = self.nome.get_text().strip()
        if not nome or nome.startswith(".") or "/" in nome:
            self.status.set_text(_("ℹ️ Escreva um nome para o perfil (sem / e sem começar com ponto)."))
            return

        def salvar(substituir=False):
            args = ["perfil", "salvar", nome] + (["--substituir"] if substituir else [])
            self._rodar_fundo(args, lambda _s: (
                self.nome.set_text(""),
                self.status.set_text(_("✅ Perfil %s salvo.") % nome)))
        if any(p[0] == nome for p in self.perfis):
            self._perguntar(_("Substituir o perfil %s?") % nome,
                            _("O perfil salvo antes com esse nome é trocado pela configuração "
                              "atual."), _("Substituir"), lambda: salvar(True))
        else:
            salvar()

    def _sair_depois(self, ok_texto):
        # se a sessão não foi encerrada (sem loginctl/XDG_SESSION_ID), avisa e recarrega o app
        self.status.set_text(ok_texto)
        if self.depois:
            self.depois(ok_texto)

    def ao_carregar(self, *_args):
        nome = self._escolhido(self.lista_perfis)
        if not nome:
            return
        self._perguntar(
            _("Carregar o perfil %s?") % nome,
            _("Feche os seus programas antes: para o ambiente não gravar por cima, a sessão é "
              "encerrada na hora, sem salvar. Depois é só entrar de novo.\n\nA configuração "
              "atual fica guardada num perfil automatico-<data>, e você passa para o modo "
              "Usuário."),
            _("Carregar e sair"),
            lambda: self._rodar_fundo(["perfil", "carregar", nome, "--sair"], lambda _s: self._sair_depois(
                _("👤 Perfil %s carregado. Saia da sessão agora (sem salvar) e entre de novo.") % nome)))

    def ao_restaurar(self, *_args):
        nome = self._escolhido(self.lista_backups)
        if not nome:
            return
        self._perguntar(
            _("Restaurar o backup %s?") % nome,
            _("Feche os seus programas antes: para o ambiente não gravar por cima, a sessão é "
              "encerrada na hora, sem salvar. Depois é só entrar de novo.\n\nOs arquivos atuais "
              "que forem substituídos vão para outro backup, e você passa para o modo Usuário."),
            _("Restaurar e sair"),
            lambda: self._rodar_fundo(["backup", "restaurar", nome, "--sair"], lambda _s: self._sair_depois(
                _("👤 Backup %s restaurado. Saia da sessão agora (sem salvar) e entre de novo.") % nome)))

    def ao_apagar(self, tipo, lista):
        nome = self._escolhido(lista)
        if not nome:
            return
        msg = (_("Apagar o perfil %s?") if tipo == "perfil" else _("Apagar o backup %s?")) % nome
        self._perguntar(msg, _("Não tem como desfazer."), _("Apagar"),
                        lambda: self._rodar_fundo([tipo, "apagar", nome], lambda _s: self.status.set_text(
                            _("🗑️ %s apagado.") % nome)))


def criar_botao_perfis(janela, depois=None):
    """Botão "🗂️ Perfis": abre a janela Perfis e backups."""
    _aplicar_css()
    botao = Gtk.Button(label=_("🗂️ Perfis"))
    botao.add_css_class("botao-perfis")
    botao.set_tooltip_text(_("Salvar e carregar perfis da sua configuração e restaurar backups"))
    botao.set_sensitive(disponivel())
    botao.connect("clicked", lambda *_a: _JanelaPerfis(janela, depois).present())
    return botao
