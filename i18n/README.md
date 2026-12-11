# Traduções do VoidBR (i18n)

Esta pasta guarda as traduções revisadas à mão de todos os sabores do VoidBR e a
ferramenta que gera os `.po`/`.mo` de cada repositório. **Não vai para o pacote**
(o PKGFILE só copia `usr/`, `etc/` e `opt/`).

| Arquivo | Para que serve |
|---|---|
| `idiomas` | Lista dos idiomas (além do pt_BR, que é o original). Um por linha. |
| `glossario.tsv` | Termos fixos: a palavra escolhida em cada idioma. Uma coluna por idioma. |
| `dicionarios/<idioma>.po` | Todas as frases já traduzidas: frase em pt_BR → tradução. |
| `acrescentar.py` | Põe frases novas (ou corrigidas) nos dicionários, a partir de um lote. |
| `gerar_po.py` | Gera `pot/`, `.po` e `.mo` de um repositório a partir dos dicionários. |
| `gerar_qm.py` | Gera `.ts` e `.qm` (traduções Qt) de temas SDDM e programas QML a partir dos dicionários. |

## Regras

1. **Antes de traduzir**, dar `git pull` aqui e ler o `glossario.tsv`.
2. Usar **exatamente** as palavras do glossário. Termo novo que se repete em mais de
   um lugar entra no glossário no mesmo commit.
3. Mudou um termo no glossário? Trocar também nos dicionários e regerar todos os
   repositórios que usam a palavra antiga.
4. Traduções escritas à mão e revisadas, nunca tradução automática.
5. O texto original é sempre em pt_BR; o `%s` e as quebras de linha têm que bater
   com o original (o `gerar_po.py` para com erro se não baterem).
6. Mesma frase com sentido diferente num programa (ex.: "Imagens" = pasta do usuário
   no voidbr-screenshot, mas "arquivos de imagem" nos outros): a tradução especial vai
   no dicionário com `msgctxt "<nome-do-programa>"`.

## Traduzir um repositório

1. Nos programas, marcar os textos:
   - Python: `_("texto")`, com `%s` no lugar de f-string.
   - Shell: `$(gettext 'texto')`, com `TEXTDOMAIN` = nome do script.
2. Acrescentar as frases novas nos dicionários de **todos** os idiomas da lista: direto
   em `dicionarios/<idioma>.po` (pode usar o Poedit) ou com um lote:

   ```python
   # lote.py — uma chamada por frase, cada idioma pelo nome
   t("Fechar janela", en="Close window", es="Cerrar ventana", de="Fenster schließen", ...)
   ```

   ```sh
   voidbr-utils/i18n/acrescentar.py lote.py
   ```
3. Gerar:

   ```sh
   voidbr-utils/i18n/gerar_po.py <repositório> <programa> [<programa>...] [--pot pronto.pot]
   ```

   O domínio é o nome do programa sem extensão. Saem `pot/<domínio>.pot`,
   `pot/<domínio>-<idioma>.po` e `usr/share/locale/<idioma>/LC_MESSAGES/<domínio>.mo`.
   No fim ele lista o que **falta traduzir** em cada idioma (fica em pt_BR até traduzir).

   Temas SDDM e programas em QML usam o sistema de tradução do Qt, não o gettext:
   os textos vão em `qsTr("texto em pt_BR")` (ou `QT_TR_NOOP` para textos vindos
   de configuração) e o tema declara `TranslationsDirectory=translations` no
   `metadata.desktop`. Para gerar:

   ```sh
   voidbr-utils/i18n/gerar_qm.py <pasta-do-tema> --ts <repositório>/ts/<tema>
   ```

   Saem `ts/<tema>/<idioma>.ts` (fonte, fica no repositório) e
   `<pasta-do-tema>/translations/<idioma>.qm` (vai no pacote). Precisa do
   `lupdate`/`lrelease` (pacote `qt6-tools`).

## Idioma novo

1. Acrescentar o código em `idiomas` (ex.: `pl`).
2. Acrescentar a coluna dele no `glossario.tsv`.
3. Criar `dicionarios/pl.po` (pode começar vazio: tudo aparece em pt_BR).
4. Regerar os repositórios com o `gerar_po.py` (e os temas SDDM com o `gerar_qm.py`).
5. Nos `.desktop`, acrescentar `Name[pl]=`, `Comment[pl]=` e `Keywords[pl]=`.

Nada no código presume quantos idiomas existem.

## Regras de todo sabor

1. Arquivos de configuração (Waybar, compositor, menus) sem frases fixas: o texto vem
   de programas traduzidos.
2. Data e hora no formato do idioma; nenhum fuso fixo (usa o do sistema).
3. Pastas do usuário pelo `xdg-user-dir` (nada de `~/Imagens` fixo); no login,
   `xdg-user-dirs-update` e depois `xdg-user-dirs-gtk-update`.
4. Idioma, teclado e fuso vêm do sistema (`/etc/locale.conf`, `/etc/rc.conf`).
5. Arquivos `.desktop` com Name, Comment e Keywords em todos os idiomas da lista.
6. Cada sabor traduz as próprias coisas no próprio repositório; só aplicativos comuns
   de sistema (voidbr-language, voidbr-keyboard, voidbr-timezone, voidbr-session-keyboard,
   aba "Idioma e região") ficam no voidbr-utils.
