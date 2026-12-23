# beautify-tmux

Config de tmux que pinta cada painel conforme o que o Claude Code dentro dele está fazendo.

🟡 trabalhando &nbsp; 🟢 terminou &nbsp; 🔴 esperando você

![Quatro sessões do Claude Code no tmux, cada borda com a cor do estado do agente](docs/demo.gif)

[English](README.md) · [Français](README.fr.md)

**O que é.** Um `tmux.conf` e um script de hook. Cada painel ganha um sinal na barra de título e a borda fica da mesma cor.

**Por que.** Eu deixo quatro, cinco agentes do Claude Code abertos no tmux pelo SSH. Um termina, outro para pedindo permissão, e eu só via minutos depois, quando batia o olho naquele painel.

**Pra que.** Olha a tela, vai no painel vermelho, responde. Os verdes estão livres pra próxima tarefa.

**Como.** O Claude Code roda hooks nos eventos dele. O `install.sh --claude` registra três. Cada um chama o `hooks/tmux-light.sh`, que grava uma opção do painel chamada `@light`, e a cor da borda no `tmux.conf` lê essa opção. Esc e tarefas em segundo plano não disparam hook, então o `hooks/tmux-light-sync.sh` também lê a cada 10 segundos o estado que o Claude Code grava em `~/.claude/sessions/` e corrige a luz que ficou presa.

A config também põe uma barra de título com a pasta e o título da sessão, borda de linha dupla e Alt + setas pra trocar de painel.
Os painéis em que você não está ficam apagados (modo foco), e um painel que você só quer mandar trabalhar e esquecer pode ser escondido enquanto roda. Cada painel, inclusive o ativo, tem um fundo levemente tingido de uma cor diferente (o ativo não fica preto, só ganha letra branca forte), para dois painéis lado a lado nunca virarem um bloco só (`set -g @tint 0` desliga).

## Instalar

Precisa do tmux 3.2 ou mais novo (`tmux -V`).

```sh
git clone https://github.com/felpk/beautify-tmux ~/.beautify-tmux
~/.beautify-tmux/install.sh
```

O instalador coloca uma linha `source-file` no seu `~/.tmux.conf` e guarda um backup do arquivo antigo. Rodar duas vezes não muda nada na segunda.

### Com o Claude Code

```sh
~/.beautify-tmux/install.sh --claude
```

Também registra três hooks no `~/.claude/settings.json` (precisa do `jq` e faz backup do arquivo antes):

| Evento do Claude Code | Sinal |
|---|---|
| Você manda um prompt | 🟡 |
| O Claude termina a vez dele | 🟢, ou 🔴 se a última linha da resposta for uma pergunta ou a resposta tiver um ❓ |
| O Claude pede permissão ou uma resposta | 🔴 |

Os hooks que você já tinha continuam lá.

Também adiciona o `hooks/claude-mermaid.py`: quando a resposta tem um bloco ```` ```mermaid ````, o diagrama aparece desenhado com caracteres de caixa, legível em qualquer terminal. No tmux ele abre num painel estreito ao lado do Claude e atualiza a cada resposta (aparece até no modo foco e fecha junto com o painel do Claude); fora do tmux aparece logo abaixo da resposta. Só aparece na sua tela, então não gasta token. Precisa do [mermaid-ascii](https://github.com/AlexanderGrooff/mermaid-ascii/releases) no `PATH`.

E o `hooks/claude-clear-summary.js`: depois do `/clear`, uma nota `🧹 Previous session:` mostra de 1 a 3 linhas da conversa que você acabou de limpar, para lembrar onde estava. Ele pega o bloco `📌 Summary:` (ou `📌 Resumo:`) no fim da última resposta do Claude, ou o seu primeiro pedido se não houver, e guarda por painel do tmux. Só aparece na sua tela, então não gasta token. Precisa do `node`.

### Com qualquer outra coisa

O sinal é só uma opção de painel chamada `@light`, então qualquer script pode mexer nela. O script do hook funciona sozinho:

```sh
~/.beautify-tmux/hooks/tmux-light.sh busy
make deploy && ~/.beautify-tmux/hooks/tmux-light.sh done || ~/.beautify-tmux/hooks/tmux-light.sh ask
```

Ou direto pelo tmux:

```sh
tmux set -p @light 🟢
tmux set -p -u @light   # apaga
```

Para ouvir também (1 bip 🟡, 2 🟢, 3 🔴), coloque `set -g @light-bell on` no seu `~/.tmux.conf`. O Antigravity (`agy`) não bipa no 🟡.

## Borda dividida (opcional)

No tmux normal, a borda entre dois painéis fica com uma cor só (a do painel ativo), então o sinal do vizinho some dali. A barra de título de cada painel sempre mostra a cor dele, mas se quiser as duas cores na borda:

```sh
~/.beautify-tmux/scripts/build-tmux.sh --install
```

Compila o tmux 3.4 com um patch pequeno (`patches/`) num container Docker descartável e instala em `/usr/local/bin/tmux`. A borda compartilhada fica meio a meio: o painel selecionado por último fica com a metade de cima (borda vertical) ou da direita (borda horizontal). Sessões que já estão abertas continuam com o tmux antigo; vale a partir do próximo servidor (`tmux kill-server` fecha tudo). Pra voltar: `rm /usr/local/bin/tmux`.

## Teclas

| Tecla | Ação |
|---|---|
| `Alt + ←` `→` `↑` `↓` | Vai pro painel naquela direção |
| `Prefixo` e depois `T` | Dá nome ao painel (vazio volta pro título do programa) |
| `Prefixo` e depois `R` | Deixa um lembrete no painel ("ver o vídeo"). Ele aparece como 📌 no título, e a cada troca de painel, janela ou sessão a barra de baixo fica rosa por alguns segundos com todos os lembretes que faltam, sem travar o teclado (a capa de painel escondido também mostra o dela). `R` de novo marca como feito |
| `Prefixo` e depois `H` | Esconde o painel: ele continua rodando sem você ver, e uma capa fica no lugar com o título e a luz. `H` de novo mostra ele, `Prefixo` e depois `x` fecha |
| `Prefixo` e depois `w` | Lista todos os painéis pelo título, luz e pasta, agrupados por sessão, sem números. `Enter` vai até ele (`Prefixo` e depois `W` mantém a árvore numerada) |
| `Prefixo` e depois `F` | Liga/desliga o foco: os outros painéis apagam e ficam só com o título (ligado por padrão) |
| `Prefixo` e depois `a` | Suas últimas 15 perguntas ao Claude Code e o que ele respondeu, da mais nova para a mais antiga, agrupadas por conversa (`scripts/claude-recent.py`). Usa o bloco `📌 Resumo:` de cada resposta, ou o primeiro parágrafo. Lê os históricos na sua máquina, não gasta tokens e esconde o que parece senha, token ou e-mail. Precisa de `python3` e `less`; `q` fecha |

O resto é o tmux de fábrica.

## Personalizar

Abra o `tmux.conf`. As cores são números de cor do tmux: `colour46` verde, `colour196` vermelho, `colour220` amarelo, `colour245` cinza, `colour239` a faixa atrás da borda. Depois de editar, rode `tmux source-file ~/.tmux.conf`.

Todo título (painel, janela, sessão) aparece em maiúsculas. Para manter como veio, apague `${UP_O}` e `${UP_C}` em volta dos títulos no `tmux.conf`.

Se preferir borda simples, troque `double` por `single` ou `heavy`.

## Desinstalar

```sh
~/.beautify-tmux/uninstall.sh
rm -rf ~/.beautify-tmux
```

Remove a linha `source-file` e os hooks do Claude Code que ele colocou. O resto da sua config fica como está.

## Como o GIF foi feito

O `scripts/demo.sh` roda este `tmux.conf` num servidor tmux descartável e chama o `hooks/tmux-light.sh` do mesmo jeito que o Claude Code chama, com o mesmo JSON na entrada. O texto dos agentes nos painéis é roteirizado. O Playwright e o ffmpeg transformam as capturas no GIF.

## Licença

MIT
