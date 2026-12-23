# beautify-tmux

Config tmux qui colore chaque panneau selon ce que fait la session Claude Code qui tourne dedans.

🟡 en cours &nbsp; 🟢 terminé &nbsp; 🔴 vous attend

![Quatre sessions Claude Code dans tmux, chaque bordure colorée selon l'état de l'agent](docs/demo.gif)

[English](README.md) · [Português](README.pt-BR.md)

**Quoi.** Un `tmux.conf` et un script de hook. Chaque panneau reçoit un voyant dans sa barre de titre, et sa bordure prend la même couleur.

**Pourquoi.** Je garde quatre ou cinq agents Claude Code ouverts dans tmux, en SSH. L'un termine, un autre s'arrête pour demander une permission, et je ne m'en rendais compte que des minutes plus tard, en regardant ce panneau par hasard.

**Pour quoi faire.** Un coup d'œil à l'écran, on va au panneau rouge et on répond. Les panneaux verts sont libres pour la tâche suivante.

**Comment.** Claude Code lance des hooks sur ses propres événements. `install.sh --claude` en enregistre trois. Chacun appelle `hooks/tmux-light.sh`, qui définit une option de panneau appelée `@light`, et la couleur de bordure du `tmux.conf` lit cette option. Échap et les réveils en arrière-plan ne lancent aucun hook, donc `hooks/tmux-light-sync.sh` lit aussi toutes les 10 secondes l'état que Claude Code écrit dans `~/.claude/sessions/` et corrige un voyant resté bloqué.

La config ajoute aussi une barre de titre avec le dossier et le titre de la session, des bordures à double trait, et Alt + flèches pour passer d'un panneau à l'autre.
Les panneaux où vous n'êtes pas s'estompent (mode focus), et un panneau qu'on lance pour l'oublier peut être caché pendant qu'il travaille. Chaque panneau, l'actif compris, garde sa propre teinte de fond, légère (l'actif ne devient pas noir, il passe en texte blanc vif), pour que deux panneaux côte à côte ne se confondent jamais (`set -g @tint 0` la désactive).

## Installer

Il faut tmux 3.2 ou plus récent (`tmux -V`).

```sh
git clone https://github.com/felpk/beautify-tmux ~/.beautify-tmux
~/.beautify-tmux/install.sh
```

L'installeur ajoute une ligne `source-file` à votre `~/.tmux.conf` et garde une sauvegarde de l'ancien fichier. Si vous le lancez deux fois, la seconde ne change rien.

### Avec Claude Code

```sh
~/.beautify-tmux/install.sh --claude
```

Cela enregistre aussi trois hooks dans `~/.claude/settings.json` (il faut `jq`, et le fichier est sauvegardé avant) :

| Événement Claude Code | Voyant |
|---|---|
| Vous envoyez un prompt | 🟡 |
| Claude termine son tour | 🟢, ou 🔴 si la dernière ligne de la réponse est une question ou si la réponse contient un ❓ |
| Claude demande une permission ou une réponse | 🔴 |

Vos hooks existants restent en place.

Il ajoute aussi `hooks/claude-mermaid.py` : quand une réponse contient un bloc ```` ```mermaid ````, le diagramme est dessiné avec des caractères de boîte, lisible dans n'importe quel terminal. Dans tmux, il s'ouvre dans un panneau étroit à côté de celui de Claude et se met à jour à chaque réponse (il reste visible en vue focus et se ferme avec le panneau de Claude) ; hors de tmux, il s'affiche sous la réponse. Il ne s'affiche que chez vous, donc il ne coûte aucun token. Il faut [mermaid-ascii](https://github.com/AlexanderGrooff/mermaid-ascii/releases) dans le `PATH`.

Et `hooks/claude-clear-summary.js` : après `/clear`, une note `🧹 Previous session:` affiche 1 à 3 lignes sur la conversation que vous venez d'effacer, pour vous rappeler où vous en étiez. Il prend le bloc `📌 Summary:` (ou `📌 Resumo:`) à la fin de la dernière réponse de Claude, ou votre premier message s'il n'y en a pas, et le garde par panneau tmux. Il ne s'affiche que chez vous, donc il ne coûte aucun token. Il faut `node`.

### Avec autre chose

Le voyant n'est qu'une option de panneau appelée `@light`, donc n'importe quel script peut la définir. Le script de hook fonctionne tout seul :

```sh
~/.beautify-tmux/hooks/tmux-light.sh busy
make deploy && ~/.beautify-tmux/hooks/tmux-light.sh done || ~/.beautify-tmux/hooks/tmux-light.sh ask
```

Ou directement depuis tmux :

```sh
tmux set -p @light 🟢
tmux set -p -u @light   # l'éteindre
```

Pour l'entendre aussi (1 bip 🟡, 2 🟢, 3 🔴), ajoutez `set -g @light-bell on` dans votre `~/.tmux.conf`. Antigravity (`agy`) ne bipe pas sur 🟡.

## Bordures partagées (optionnel)

Dans tmux d'origine, la bordure entre deux panneaux n'a qu'une seule couleur (celle du panneau actif), donc le voyant du voisin y disparaît. La barre de titre de chaque panneau montre toujours sa propre couleur, mais si vous voulez les deux couleurs sur la bordure :

```sh
~/.beautify-tmux/scripts/build-tmux.sh --install
```

Le script compile tmux 3.4 avec un petit patch (`patches/`) dans un conteneur Docker jetable et l'installe dans `/usr/local/bin/tmux`. Une bordure partagée est coupée en deux : le panneau sélectionné en dernier prend la moitié haute (bordure verticale) ou la moitié droite (bordure horizontale). Les sessions déjà ouvertes gardent l'ancien tmux, et le changement s'applique au prochain serveur (`tmux kill-server` ferme tout). Pour revenir en arrière : `rm /usr/local/bin/tmux`.

## Touches

| Touche | Action |
|---|---|
| `Alt + ←` `→` `↑` `↓` | Aller au panneau dans cette direction |
| `Prefix` puis `T` | Nommer le panneau (vide = revenir au titre du programme) |
| `Prefix` puis `R` | Laisser un rappel sur le panneau (« regarder la vidéo »). Il s'affiche en 📌 dans sa barre de titre, et à chaque changement de panneau, de fenêtre ou de session la barre d'état passe en rose quelques secondes et liste tous les rappels restants, sans vous empêcher de taper (le cache d'un panneau caché montre aussi le sien). `R` à nouveau le marque comme fait |
| `Prefix` puis `H` | Cacher le panneau : il continue de tourner hors de vue, un cache garde son titre et sa lumière. `H` à nouveau le fait revenir, `Prefix` puis `x` le ferme |
| `Prefix` puis `w` | Lister tous les panneaux par titre, lumière et dossier, groupés par session, sans numéros. `Entrée` y va (`Prefix` puis `W` garde l'arbre numéroté) |
| `Prefix` puis `F` | Activer/désactiver le focus : les autres panneaux s'estompent et ne gardent que leur barre de titre (activé par défaut) |
| `Prefix` puis `a` | Vos 15 dernières questions à Claude Code et ses réponses, de la plus récente à la plus ancienne, groupées par conversation (`scripts/claude-recent.py`). Il prend le bloc `📌 Summary:` de chaque réponse, ou son premier paragraphe. Il lit les historiques sur votre machine, ne consomme aucun token et masque ce qui ressemble à un mot de passe, un token ou un e-mail. Il faut `python3` et `less` ; `q` ferme |

Tout le reste est le tmux d'origine.

## Personnaliser

Ouvrez `tmux.conf`. Les couleurs sont des numéros de couleur tmux : `colour46` vert, `colour196` rouge, `colour220` jaune, `colour245` gris, `colour239` la bande derrière la bordure. Lancez `tmux source-file ~/.tmux.conf` après modification.

Tous les titres (volet, fenêtre, session) s'affichent en majuscules. Pour garder la casse d'origine, supprimez `${UP_O}` et `${UP_C}` autour des titres dans `tmux.conf`.

Si vous préférez des bordures à trait simple, remplacez `double` par `single` ou `heavy`.

## Désinstaller

```sh
~/.beautify-tmux/uninstall.sh
rm -rf ~/.beautify-tmux
```

Cela retire la ligne `source-file` et les hooks Claude Code ajoutés. Le reste de votre config n'est pas touché.

## Comment la démo a été faite

`scripts/demo.sh` lance ce `tmux.conf` dans un serveur tmux jetable et appelle `hooks/tmux-light.sh` comme le fait Claude Code, avec le même JSON sur stdin. Le texte des agents dans les panneaux est scripté. Playwright et ffmpeg transforment les écrans capturés en GIF.

## Licence

MIT
