# Ollama sur Raspberry Pi : mesurer, puis optimiser

[![CI](https://github.com/themaire/ollama-raspberry-pi/actions/workflows/ci.yml/badge.svg)](https://github.com/themaire/ollama-raspberry-pi/actions/workflows/ci.yml)

Faire tourner un modèle de langage sur un Raspberry Pi 5, c'est facile. Le rendre **utilisable par un
agent IA**, c'est autre chose : mon premier « bonjour » a mis **9 min 30** à recevoir une réponse.

Ce dépôt contient la méthode qui a ramené cette attente à **1 min 30** : un banc d'essai, les réglages
du service, et les explications. Il s'installe aussi comme *skill* pour
[Claude Code](https://claude.com/claude-code), qui peut alors dérouler la méthode en SSH.

## Ce que j'ai mesuré

Raspberry Pi 5 de 8 Go, processeur seul.

### Le vrai coupable : la taille du prompt

| Premier message à l'agent | Tokens à lire | Attente |
|---|---|---|
| Tous les outils actifs | 13 300 | 9 min 30 |
| Outils réduits au terminal et aux fichiers | 4 400 | **1 min 30** |

Presque toute l'attente est de la **lecture**, pas de l'écriture. Alléger l'agent rapporte donc plus
que n'importe quel réglage d'Ollama.

### Quatre petits modèles avec 64k de contexte

| Modèle | Mémoire | Lecture (~3 000 tokens) | Écriture | Appels d'outils réussis |
|---|---|---|---|---|
| **lfm3 1.7B** | 1,7 Go | **65 t/s** | 8 t/s | 5/5 |
| qwen3.5 2B | 3,7 Go | 35 t/s | 4 t/s | 5/5 |
| bonsai-2 2B | **1,5 Go** | 20 t/s | **9 t/s** | 2/5 |
| bonsai-2 4B | 2,9 Go | délai de 280 s dépassé | 4 t/s | 5/5 |

### L'effet du cache de lecture

| Prompt de 9 500 tokens | Temps de lecture |
|---|---|
| Première fois | 4 min 55 |
| Message suivant | **1 min 40** |

### Les limites de ces mesures

- Une seule machine et peu de passages : ce sont des **ordres de grandeur**, à remesurer chez soi.
- La comparaison 9 min 30 / 1 min 30 vient de deux profils du même logiciel d'agent, une mesure chacun.
- Réussir les appels d'outils ne prouve pas qu'un modèle est fiable : lfm3 fait 5/5, mais m'a annoncé
  une distance hyperfocale de 250 m au lieu de 10,5 m, sans l'ombre d'un doute.

## Ce que j'en ai retenu

1. **Mesurer avant de régler.** J'avais estimé 3 minutes d'après un essai trop court. C'était plus de 9.
2. **La lecture ralentit avec la longueur** : 65 t/s à 3 000 tokens, 25 t/s à 13 000.
3. **Le stable au début, le variable à la fin** du prompt, sinon le cache ne sert à rien.
4. **Garder le modèle en mémoire** garde aussi son cache, mais il faut alors limiter la réserve d'anciens
   prompts, de 8 Go par défaut : trop pour une machine de 8 Go.
5. **Laisser les faits et les calculs aux scripts**, et au petit modèle ce qu'il sait faire : résumer,
   trier, appeler un outil.

La méthode complète, avec les commandes et les réglages systemd, est dans [`SKILL.md`](SKILL.md).

## Lancer le banc d'essai

Python 3 seul, rien à installer. Le Pi doit être au repos, et un seul modèle testé à la fois :

```bash
git clone https://github.com/themaire/ollama-raspberry-pi.git
cd ollama-raspberry-pi
python3 banc.py <modele> --contexte 65536 --tokens 2000

# ou depuis une autre machine
ssh <hôte> 'python3 - <modele> --contexte 65536 --tokens 2000' < banc.py
```

Il mesure le chargement, la mémoire, les vitesses de lecture et d'écriture, cinq cas d'appels d'outils
en français et l'effet du cache. Un modèle qui n'était pas chargé est déchargé à la fin.

## L'installer dans Claude Code

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/themaire/ollama-raspberry-pi.git ~/.claude/skills/optimiser-ollama-pi
```

Puis demander, par exemple : « Ollama est lent sur mon Pi, trouve pourquoi ».

## La suite

- [ ] Comparer des modèles plus gros sur un Pi 5 de 16 Go, en notant aussi la fiabilité.

Le chemin parcouru, erreurs comprises, est dans [`journal.md`](journal.md). Projet mené avec l'aide de
Claude Code.

## Licence

[MIT](LICENSE)
