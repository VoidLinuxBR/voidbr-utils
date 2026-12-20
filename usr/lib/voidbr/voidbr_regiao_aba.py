# -*- coding: utf-8 -*-
#
#   voidbr_regiao_aba.py
#   Created: qui 10 dez 2026 23:55:00 -04
#   Updated: dom 20 dez 2026 06:51:45 -04
#
#   Copyright (c) 2026, Vilmar Catafesta <vcatafesta@gmail.com>
#   Copyright (c) 2026, VoidLinuxBR Team
#   Assembled By Vilmar Catafesta for the VoidBR project.
#   All rights reserved.
#
#   ChangeLog:
#   - v1.0 (2026-12-10): Versão inicial — aba "Idioma e região" compartilhada
#     pelos voidbr-*-tweaks: três partes separadas (Idioma, Teclado e Fuso
#     horário), cada uma com o próprio botão Aplicar. Usa os comandos do
#     voidbr-utils pelo pkexec: voidbr-language --no-keyboard, voidbr-keyboard
#     e voidbr-timezone. Textos traduzidos (gettext, domínio voidbr_regiao_aba).
#   - v1.1 (2026-12-12): Depois de aplicar, um aviso pergunta se quer sair da
#     sessão agora ("Depois" ou "Sair agora"); a frase do topo diz que idioma e
#     teclado valem depois de sair e entrar. Nova esconder_na_aba(): o app some
#     com a barra de botões dele (Aplicar, Padrão...) enquanto esta aba está
#     aberta, para não haver dois "Aplicar". Botão de aplicar desativado (o
#     escolhido já é o que está em uso) agora aparece cinza: antes o verde dos
#     apps escondia que ele estava desligado.
#   - v1.2 (2026-12-20): "Sair agora" não saía do Hyprland: o "hyprctl dispatch
#     exit" não funciona mais com a config em Lua. Agora usa o mesmo do Super+M e
#     do menu de energia do voidbr-hyprland-config: hyprshutdown ou, sem ele,
#     "hyprctl dispatch hl.dsp.exit()". Vale também para a "Tela de login"
#     (voidbr-sddm-themes), que usa o sair_da_sessao() daqui.
#   - v1.3 (2026-12-20): esconder_na_aba() aceita uma lista de abas: a barra do
#     app some também na "Tela de login", que agora tem Testar e Aplicar próprios.
#
#   Licença BSD (a mesma dos voidbr-*-tweaks).
##############################################################################
"""
Aba "Idioma e região" dos VoidBR Tweaks.

Uso no app (GTK4):
    sys.path.insert(0, "/usr/lib/voidbr")
    import voidbr_regiao_aba
    aba = voidbr_regiao_aba.criar_aba(janela)   # Gtk.Widget

Cada parte tem o próprio botão e muda só ela:
    Idioma        pkexec voidbr-language --no-keyboard <IDIOMA>  (/etc/locale.conf)
    Teclado       pkexec voidbr-keyboard <KEYMAP>                (/etc/rc.conf)
    Fuso horário  pkexec voidbr-timezone <FUSO>                  (/etc/rc.conf e /etc/localtime)

São configurações do sistema (todos os usuários), por isso pedem a senha de
administrador. O botão Aplicar geral do app não mexe nesta aba; para não
confundir, o app esconde a barra de botões dele enquanto esta aba está aberta:
    voidbr_regiao_aba.esconder_na_aba(notebook, indice_da_aba, barra_de_botoes)
"""

import gettext
import os
import re
import shutil
import subprocess
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk, GLib  # noqa: E402

VERSAO = "1.3"
DOMINIO = "voidbr_regiao_aba"
_ = gettext.translation(DOMINIO, "/usr/share/locale", fallback=True).gettext

LOCALE_CONF = "/etc/locale.conf"
RC_CONF = "/etc/rc.conf"
LOCALTIME = "/etc/localtime"
MAPA_TECLADO = "/usr/share/voidbr-keyboard/kbd-model-map"
ZONE_TAB = "/usr/share/zoneinfo/zone1970.tab"

# a mesma tabela do voidbr-language (nome de cada idioma escrito nele mesmo)
IDIOMAS = [
    ("pt_BR", "Português (Brasil)"),
    ("en_US", "English (US)"),
    ("es_ES", "Español"),
    ("it_IT", "Italiano"),
    ("de_DE", "Deutsch"),
    ("fr_FR", "Français"),
    ("ru_RU", "Русский"),
    ("zh_CN", "简体中文"),
    ("zh_TW", "繁體中文"),
    ("ja_JP", "日本語"),
    ("ko_KR", "한국어"),
]


def comando(nome):
    """Caminho completo do comando (o pkexec exige caminho completo)."""
    for c in (shutil.which(nome), f"/usr/local/bin/{nome}", f"/usr/bin/{nome}"):
        if c and os.access(c, os.X_OK):
            return c
    return None


def _ler_variavel(arquivo, nome):
    """Último NOME=valor do arquivo (sem aspas), ou ""."""
    valor = ""
    try:
        with open(arquivo, encoding="utf-8") as f:
            for linha in f:
                m = re.match(rf"\s*{nome}=(.*)$", linha)
                if m:
                    valor = m.group(1).split("#")[0].strip().strip("\"'")
    except OSError:
        pass
    return valor


def idioma_atual():
    lang = _ler_variavel(LOCALE_CONF, "LANG")
    return re.sub(r"\.(utf-?8|UTF-?8)$", "", lang)


def teclado_atual():
    return _ler_variavel(RC_CONF, "KEYMAP")


def fuso_atual():
    try:
        alvo = os.readlink(LOCALTIME)
        if "zoneinfo/" in alvo:
            return alvo.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return _ler_variavel(RC_CONF, "TIMEZONE")


def teclados():
    """[(keymap, rótulo)] da tabela do voidbr-keyboard (kbd-model-map)."""
    lista = {}
    try:
        with open(MAPA_TECLADO, encoding="utf-8") as f:
            for linha in f:
                partes = linha.split()
                if len(partes) < 4 or linha.lstrip().startswith("#"):
                    continue
                keymap, layout, variante = partes[0], partes[1], partes[3]
                extra = layout if variante == "-" else f"{layout} {variante}"
                lista.setdefault(keymap, f"{keymap}   ({extra})")
    except OSError:
        pass
    return sorted(lista.items())


def fusos():
    """Lista dos fusos: do voidbr-timezone --list, ou do zone1970.tab."""
    cmd = comando("voidbr-timezone")
    if cmd:
        try:
            r = subprocess.run([cmd, "--list"], capture_output=True, text=True, timeout=10)
            lista = [z.strip() for z in r.stdout.splitlines() if "/" in z or z.strip() == "UTC"]
            if r.returncode == 0 and lista:
                return lista
        except (OSError, subprocess.TimeoutExpired):
            pass
    lista = {"UTC"}
    try:
        with open(ZONE_TAB, encoding="utf-8") as f:
            for linha in f:
                partes = linha.split("\t")
                if len(partes) >= 3 and not linha.startswith("#"):
                    lista.add(partes[2].strip())
    except OSError:
        pass
    return sorted(lista)


def _lista_com_busca(rotulos):
    dd = Gtk.DropDown.new_from_strings(rotulos)
    dd.set_hexpand(True)
    dd.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
    dd.set_enable_search(True)
    if hasattr(dd, "set_search_match_mode"):  # GTK 4.12+: acha "porto" em "America/Porto Velho"
        dd.set_search_match_mode(Gtk.StringFilterMatchMode.SUBSTRING)
    return dd


class AbaRegiao(Gtk.Box):
    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add_css_class("aba-regiao")
        self.janela = janela
        self.ocupado = False
        for lado in ("top", "bottom", "start", "end"):
            getattr(self, f"set_margin_{lado}")(14)

        dica = Gtk.Label(label=_("Valem para todos os usuários e pedem a senha de administrador. "
                                 "Cada parte muda só quando você clica no botão dela. "
                                 "Idioma e teclado valem depois de sair da sessão e entrar "
                                 "de novo."),
                         xalign=0, wrap=True)
        dica.add_css_class("dica")
        self.append(dica)

        # ----- idioma -----
        self.idiomas = list(IDIOMAS)
        self.dd_idioma, self.l_idioma, self.b_idioma = self._bloco(
            _("Idioma"),
            _("Idioma dos menus e programas. O teclado e o fuso horário não mudam junto."),
            [f"{nome}   ({cod})" for cod, nome in self.idiomas],
            _("🌐 Aplicar idioma"), self._aplicar_idioma)

        # ----- teclado -----
        self.teclados = teclados()
        self.dd_teclado, self.l_teclado, self.b_teclado = self._bloco(
            _("Teclado"),
            _("Disposição das teclas, no terminal e na sessão gráfica. Digite para procurar."),
            [r for _k, r in self.teclados],
            _("⌨️ Aplicar teclado"), self._aplicar_teclado)

        # ----- fuso horário -----
        self.fusos = fusos()
        self.dd_fuso, self.l_fuso, self.b_fuso = self._bloco(
            _("Fuso horário"),
            _("Acerta a hora do relógio. Digite parte do nome da cidade para procurar."),
            [z.replace("_", " ") for z in self.fusos],
            _("🕒 Aplicar fuso horário"), self._aplicar_fuso)

        self.st = Gtk.Label(xalign=0, wrap=True)
        self.caixa_st = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, visible=False)
        self.caixa_st.add_css_class("caixa-status")
        self.caixa_st.append(self.st)
        self.append(self.caixa_st)

        self.recarregar()

    def _bloco(self, titulo, texto, rotulos, rotulo_botao, ao_clicar):
        secao = Gtk.Label(label=titulo, xalign=0)
        secao.add_css_class("secao")
        self.append(secao)
        dica = Gtk.Label(label=texto, xalign=0, wrap=True)
        dica.add_css_class("dica")
        self.append(dica)
        atual = Gtk.Label(xalign=0, wrap=True)
        atual.add_css_class("rotulo-campo")
        self.append(atual)
        linha = Gtk.Box(spacing=10)
        dd = _lista_com_busca(rotulos)
        botao = Gtk.Button(label=rotulo_botao)
        botao.add_css_class("botao-verde")
        botao.connect("clicked", lambda *_a: ao_clicar())
        dd.connect("notify::selected", lambda *_a: self._atualizar_botoes())
        linha.append(dd)
        linha.append(botao)
        self.append(linha)
        return dd, atual, botao

    # ----- valores atuais -----

    @staticmethod
    def _selecionar(dd, indice):
        if indice is not None and indice >= 0:
            dd.set_selected(indice)

    def recarregar(self, partes=("idioma", "teclado", "fuso")):
        """Relê o valor em uso; só as partes pedidas voltam a lista para ele, para não
        perder o que foi escolhido nas outras e ainda não aplicado."""
        self.idioma = idioma_atual()
        self.teclado = teclado_atual()
        self.fuso = fuso_atual()
        if "idioma" in partes:
            self._recarregar_idioma()
        if "teclado" in partes:
            self._recarregar_teclado()
        if "fuso" in partes:
            self._recarregar_fuso()
        self._atualizar_botoes()

    def _recarregar_idioma(self):
        codigos = [c for c, _n in self.idiomas]
        if self.idioma and self.idioma not in codigos:  # idioma fora da tabela: entra na lista
            self.idiomas.append((self.idioma, self.idioma))
            self.dd_idioma.get_model().append(self.idioma)
            codigos.append(self.idioma)
        nome = dict(self.idiomas).get(self.idioma, "")
        self.l_idioma.set_text(_("Em uso: %s") % (f"{nome} ({self.idioma})" if self.idioma
                                                 else _("não definido")))
        self._selecionar(self.dd_idioma, codigos.index(self.idioma) if self.idioma in codigos
                         else None)

    def _recarregar_teclado(self):
        mapas = [k for k, _r in self.teclados]
        if self.teclado and self.teclado not in mapas:
            self.teclados.append((self.teclado, self.teclado))
            self.dd_teclado.get_model().append(self.teclado)
            mapas.append(self.teclado)
        self.l_teclado.set_text(_("Em uso: %s") % (self.teclado or _("não definido")))
        self._selecionar(self.dd_teclado, mapas.index(self.teclado) if self.teclado in mapas
                         else None)

    def _recarregar_fuso(self):
        if self.fuso and self.fuso not in self.fusos:
            self.fusos.append(self.fuso)
            self.dd_fuso.get_model().append(self.fuso.replace("_", " "))
        self.l_fuso.set_text(_("Em uso: %s") % (self.fuso.replace("_", " ") if self.fuso
                                               else _("não definido")))
        self._selecionar(self.dd_fuso, self.fusos.index(self.fuso) if self.fuso in self.fusos
                         else None)

    def _escolhido(self, dd, lista):
        i = dd.get_selected()
        return lista[i] if 0 <= i < len(lista) else None

    def idioma_escolhido(self):
        par = self._escolhido(self.dd_idioma, self.idiomas)
        return par[0] if par else None

    def teclado_escolhido(self):
        par = self._escolhido(self.dd_teclado, self.teclados)
        return par[0] if par else None

    def fuso_escolhido(self):
        return self._escolhido(self.dd_fuso, self.fusos)

    def _atualizar_botoes(self):
        livre = not self.ocupado
        self.b_idioma.set_sensitive(livre and bool(comando("voidbr-language"))
                                    and self.idioma_escolhido() not in (None, self.idioma))
        self.b_teclado.set_sensitive(livre and bool(comando("voidbr-keyboard"))
                                     and self.teclado_escolhido() not in (None, self.teclado))
        self.b_fuso.set_sensitive(livre and bool(comando("voidbr-timezone"))
                                  and self.fuso_escolhido() not in (None, self.fuso))

    # ----- aplicar -----

    def status(self, texto):
        self.st.set_text(texto)
        self.caixa_st.set_visible(bool(texto))
        return False

    def _aplicar_idioma(self):
        cod = self.idioma_escolhido()
        nome = dict(self.idiomas).get(cod, cod)
        self._rodar("idioma", "voidbr-language", ["--no-keyboard", "-q", cod],
                    (_("✅ Idioma alterado"),
                     _("Idioma: %s.\nPara ver tudo no idioma novo, saia da sessão e entre "
                       "de novo.") % nome),
                    _("⚠️ O idioma não mudou: %s"))

    def _aplicar_teclado(self):
        keymap = self.teclado_escolhido()
        self._rodar("teclado", "voidbr-keyboard", ["-q", keymap],
                    (_("✅ Teclado alterado"),
                     _("Teclado: %s.\nEle passa a valer quando você sair da sessão e entrar "
                       "de novo.") % keymap),
                    _("⚠️ O teclado não mudou: %s"))

    def _aplicar_fuso(self):
        fuso = self.fuso_escolhido()
        self._rodar("fuso", "voidbr-timezone", ["-q", fuso],
                    (_("✅ Fuso horário alterado"),
                     _("Fuso horário: %s.\nSe o relógio da barra ou algum programa aberto "
                       "mostrar a hora antiga, saia da sessão e entre de novo.")
                     % fuso.replace("_", " ")),
                    _("⚠️ O fuso horário não mudou: %s"))

    def _rodar(self, parte, nome, args, msg_ok, msg_erro):
        cmd = comando(nome)
        if not cmd:
            self.status(_("⚠️ %s não encontrado (pacote voidbr-utils).") % nome)
            return
        if not shutil.which("pkexec"):
            self.status(_("⚠️ pkexec não encontrado (pacote polkit)."))
            return
        self.ocupado = True
        self._atualizar_botoes()
        self.status(_("🔐 Esperando a senha de administrador…"))

        def tarefa():
            try:
                r = subprocess.run(["pkexec", cmd, *args], capture_output=True, text=True)
                ok, msg = r.returncode == 0, (r.stderr or r.stdout).strip()
                if r.returncode in (126, 127) and not msg:
                    msg = _("senha não confirmada")
            except OSError as erro:
                ok, msg = False, str(erro)
            GLib.idle_add(self._fim, parte, ok, msg_ok, msg_erro, msg)
        threading.Thread(target=tarefa, daemon=True).start()

    def _fim(self, parte, ok, msg_ok, msg_erro, msg):
        self.ocupado = False
        self.recarregar((parte,))
        if ok:
            titulo, texto = msg_ok
            self.status(f"{titulo}\n{texto}")
            self._perguntar_sair(titulo, texto)
        else:
            limpo = re.sub(r"\x1b\[[0-9;]*m", "", msg) or _("erro desconhecido")
            self.status(msg_erro % limpo)
        return False


    def _perguntar_sair(self, titulo, texto):
        """Aviso depois de aplicar: "Depois" fecha; "Sair agora" encerra a sessão."""
        raiz = self.get_root()
        if hasattr(Gtk, "AlertDialog"):  # GTK 4.10+
            dlg = Gtk.AlertDialog(message=titulo, detail=texto, modal=True,
                                  buttons=[_("Depois"), _("Sair agora")],
                                  cancel_button=0, default_button=1)

            def fim(d, res):
                try:
                    escolha = d.choose_finish(res)
                except GLib.Error:
                    return
                if escolha == 1:
                    self._sair()
            dlg.choose(raiz, None, fim)
            return
        dlg = Gtk.MessageDialog(transient_for=raiz, modal=True,
                                message_type=Gtk.MessageType.INFO, text=titulo,
                                secondary_text=texto)
        dlg.add_button(_("Depois"), Gtk.ResponseType.CANCEL)
        dlg.add_button(_("Sair agora"), Gtk.ResponseType.ACCEPT)

        def resposta(d, r):
            d.destroy()
            if r == Gtk.ResponseType.ACCEPT:
                self._sair()
        dlg.connect("response", resposta)
        dlg.present()

    def _sair(self):
        if not sair_da_sessao():
            self.status(_("⚠️ Não consegui sair da sessão sozinho. Saia pelo menu do sistema "
                          "e entre de novo."))


# como sair de cada sessão (XDG_CURRENT_DESKTOP), do jeito dela; o que não estiver
# aqui sai pelo loginctl (elogind)
SAIR = {
    "gnome": ["gnome-session-quit", "--logout", "--no-prompt"],
    "xfce": ["xfce4-session-logout", "--logout"],
    "mate": ["mate-session-save", "--logout"],
    "x-cinnamon": ["cinnamon-session-quit", "--logout", "--no-prompt"],
    "sway": ["swaymsg", "exit"],
    # igual ao Super+M e ao menu de energia do voidbr-hyprland-config: o hyprshutdown
    # (fecha os apps antes) ou o exit do Hyprland com config em Lua; o antigo
    # "hyprctl dispatch exit" não funciona mais
    "hyprland": [["hyprshutdown"], ["hyprctl", "dispatch", "hl.dsp.exit()"]],
    "river": ["riverctl", "exit"],
    "labwc": ["labwc", "--exit"],
}


def sair_da_sessao():
    """Encerra a sessão gráfica atual. Devolve False se não achou como."""
    desktops = [d.strip().lower() for d in
                os.environ.get("XDG_CURRENT_DESKTOP", "").split(":") if d.strip()]
    tentativas = []
    for d in desktops:
        cmds = SAIR.get(d)
        if cmds:  # um comando, ou uma lista deles em ordem de preferência
            tentativas += cmds if isinstance(cmds[0], list) else [cmds]
    sessao = os.environ.get("XDG_SESSION_ID")
    if sessao:
        tentativas.append(["loginctl", "terminate-session", sessao])
    for cmd in tentativas:
        if not shutil.which(cmd[0]):
            continue
        try:
            subprocess.Popen(cmd, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            continue
    return False


def esconder_na_aba(abas, pagina, *widgets):
    """Esconde os widgets (a barra de botões do app) enquanto a aba de índice
    `pagina` do Gtk.Notebook `abas` estiver aberta. `pagina` pode ser uma lista
    de índices (ex.: Idioma e região e Tela de login); None na lista é ignorado."""
    paginas = set(pagina) if isinstance(pagina, (list, tuple, set)) else {pagina}
    paginas.discard(None)
    if not paginas:
        return

    def trocar(_nb, _w, n):
        for w in widgets:
            w.set_visible(n not in paginas)
    abas.connect("switch-page", trocar)
    trocar(abas, None, abas.get_current_page())


# botão desligado em cinza, por cima do verde do CSS de cada app
CSS = b"""
.aba-regiao button.botao-verde:disabled { background: #2a2b3a; box-shadow: none; }
.aba-regiao button.botao-verde:disabled label { color: #6b7280; }
"""
_css_ok = False


def _instalar_css():
    global _css_ok
    tela = Gdk.Display.get_default()
    if _css_ok or tela is None:
        return
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(
        tela, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    _css_ok = True


def criar_aba(janela):
    _instalar_css()
    return AbaRegiao(janela)
