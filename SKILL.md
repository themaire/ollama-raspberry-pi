---
name: optimiser-ollama-pi
description: Choisir, régler et mesurer un modèle Ollama sur un Raspberry Pi ou une petite machine sans carte graphique (peu de RAM, processeur ARM) — choix du modèle, contexte (num_ctx, 64k), mémoire, service systemd (OLLAMA_KEEP_ALIVE, KV cache, LLAMA_ARG_CACHE_RAM), lenteur, chauffe, prompt trop gros d'un agent comme Hermes. À utiliser quand l'utilisateur dit « Ollama est lent », « quel modèle pour mon Pi », « augmenter le contexte », « garder le modèle en mémoire », « le Pi va encaisser ? », « ça souffle fort », ou veut brancher un agent sur un modèle local.
---

# Optimiser Ollama sur un Raspberry Pi

Réponds en français. Les chiffres cités ici ont été mesurés le 2026-12-27 sur un Pi 5 de
8 Go : ils donnent un ordre de grandeur, **remesurer** sur la machine visée. Ce qui est
propre à une machine (hôte, chemins, modèle en service) ne va pas dans ce dépôt.

## Règles

1. **Mesurer avant de conseiller**, et ne présenter une estimation que comme une estimation.
2. **Remplacer avant de supprimer** : tester le nouveau modèle, le brancher partout, vérifier,
   puis seulement `ollama rm`. Chercher d'abord qui utilise l'ancien (étape 1).
3. **Un seul modèle testé à la fois.** Prévenir : le processeur est à 100 % et le Pi chauffe
   (77 °C relevés). Arrêter les gros services n'est utile que si la mémoire manque vraiment.
4. **Sauvegarder** tout fichier modifié (`sed -i.avant-<sujet>`), et tester le `sed` sur une copie.
5. Demander l'accord avant de supprimer un modèle ou de redémarrer le service.

## 1. État des lieux

```bash
systemctl is-active ollama; docker ps -a | grep -i ollama   # service, conteneur, ou les DEUX ?
systemctl cat ollama; ollama list; ollama ps; free -h
sudo journalctl -u ollama -S "-7 days" | grep -E "POST|truncating|KV buffer|size limit" | tail -30
```

- **Piège : deux Ollama.** Un conteneur (Open WebUI) peut être vide pendant que le vrai est le
  service systemd. Se fier à celui qui tient le port : `curl <hôte>:11434/api/tags`.
- `truncating input prompt` : le contexte est trop petit, le DÉBUT du texte (les consignes) est
  coupé. Le client peut croire à 64k alors qu'Ollama n'en ouvre que 8k.
- Qui utilise quel modèle : `grep` du nom dans les scripts, les configs d'agents et les crons,
  et adresses des clients dans les lignes `[GIN]` du journal.

## 2. Choisir le modèle

Chercher les modèles du moment (<https://ollama.com/search>), ne pas répondre de mémoire.
Regarder : taille en Q4 (`q4_0` ou `q4_K_M`), langues, outils (`tools`), architecture. Les
hybrides (convolutions ou état récurrent, attention à fenêtre glissante) coûtent bien moins de
mémoire à grand contexte.

```bash
ssh <hôte> 'python3 - <modele> --contexte 65536 --tokens 2000' < banc.py
```

Vérifier avec `top` que le Pi est au repos (un téléchargement en cours de réparation a divisé
l'écriture par cinq) et qu'aucune autre demande n'arrive. Un modèle à la fois, avec le modèle
actuel comme repère. Ajouter **un vrai cas de
l'utilisateur** (son prompt de script), plusieurs fois : un petit modèle peut réussir les
outils et désobéir à une consigne.

| Pi 5 8 Go, contexte 64k | Mémoire | Lecture (~3 000 tokens) | Écriture | Outils |
|---|---|---|---|---|
| lfm3 1.7B `qad-q4_0` | 1,7 Go | 65 t/s | 8 t/s | 5/5 |
| qwen3.5 2B `q8_0` | 3,7 Go | 35 t/s | 4 t/s | 5/5 |
| bonsai-2 2B | 1,5 Go | 20 t/s | 9 t/s | 2/5 |
| bonsai-2 4B | 2,9 Go | délai de 280 s dépassé | 4 t/s | 5/5 |

La lecture **ralentit avec la longueur** : 65 t/s à 3 000 tokens, 32 t/s en moyenne à 9 500,
25 t/s à 13 000. Ne pas extrapoler depuis un petit essai.

## 3. Régler le contexte

Cibler le modèle plutôt que tout Ollama (`num_ctx` du modèle l'emporte sur
`OLLAMA_CONTEXT_LENGTH`) :

```bash
printf 'FROM <modele>\nPARAMETER num_ctx 65536\nPARAMETER temperature 0.2\n' > /tmp/Modelfile
ollama create <nom>:64k -f /tmp/Modelfile     # partage les poids, ne prend pas de place
ollama run <nom>:64k "dis bonjour" --verbose; ollama ps    # colonne CONTEXT
```

Mémoire du contexte = « KV buffer size » du journal, proportionnelle à `num_ctx` : à 8k,
multiplier par 8 pour 64k. Exemple : granite4.1 3B passe de 340 Mo à 2,7 Go, trop pour 8 Go.

## 4. Régler le service

Dans `/etc/systemd/system/ollama.service.d/override.conf`, section `[Service]` :

| Réglage | Pourquoi |
|---|---|
| `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0` | contexte environ deux fois moins gourmand qu'en f16 |
| `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_NUM_PARALLEL=1` | un modèle, une demande : mémoire prévisible |
| `OLLAMA_KEEP_ALIVE=-1` | garde le modèle ET son cache de lecture |
| `LLAMA_ARG_CACHE_RAM=512` | **avec `KEEP_ALIVE=-1`** : la réserve d'anciens prompts est de 8 Go par défaut |
| `CPUWeight=50` | les autres services passent avant quand le Pi est chargé |

```bash
F=/etc/systemd/system/ollama.service.d/override.conf
sudo cp -n $F $F.avant-optimisation
sudo sed -i -e '/OLLAMA_KEEP_ALIVE\|LLAMA_ARG_CACHE_RAM/d' \
  -e 's/^\[Service\]$/&\nEnvironment="OLLAMA_KEEP_ALIVE=-1"\nEnvironment="LLAMA_ARG_CACHE_RAM=512"/' $F
sudo systemctl daemon-reload && sudo systemctl restart ollama
ollama run <modele> "dis bonjour"; ollama ps                       # UNTIL = Forever
sudo journalctl -u ollama -S "-2 min" | grep "size limit"          # 512 MiB
```

Un `keep_alive` envoyé par un client l'emporte sur le service : un script avec
`"keep_alive": 0` décharge le modèle. Le chercher dans les scripts.

## 5. Comprendre la lenteur

Le temps d'attente vient surtout de la **lecture** du prompt, pas de l'écriture. « dis bonjour »
prend 2 s dans le terminal et 9 min 30 dans un agent qui envoie 13 000 tokens.

- **Cache** : Ollama ne relit qu'à partir du premier mot différent. Mettre le stable (consignes,
  outils) au début, le variable (date, question) à la fin. 9 500 tokens : 4 min 55 la première
  fois, 1 min 40 ensuite.
- **Modèles hybrides** (lfm3, qwen3.5) : reprise seulement à des points de repère. Après une
  réponse très courte, tout est relu (`forcing full prompt re-processing` dans le journal).
- **Alléger l'agent** est le gain le plus fort. Pour Hermes : `hermes -p <profil> prompt-size`,
  puis `hermes -p <profil> tools disable …` (le réglage vaut par plateforme, `cli` par défaut).
  Exemple : 47 Ko avec 19 outils, 16 Ko en gardant `terminal` et `file`.
  En vrai, pour un premier « coucou » : 13 300 tokens et 9 min 30 avec tous les outils, 4 400 tokens
  et 1 min 30 allégé.
- **Changer les outils ou les consignes d'un agent invalide le cache** : la conversation suivante
  relit tout ce qui vient après la modification. Faire les réglages d'abord, discuter ensuite.
- `--think=false` (ou `"think": false`) évite une réflexion inutile sur une question simple.
- Un modèle local convient aux petites tâches (diagnostic, tri, un appel d'outil). Pour
  discuter avec un agent complet, conseiller un modèle en ligne.

## 6. Poser une question avec un system prompt

`ollama run` n'a pas d'option pour ça. Trois façons :

- ponctuel, dans la session interactive : `/set system "Tu es…"` ;
- permanent : une ligne `SYSTEM """Tu es…"""` dans un Modelfile, puis `ollama create` ;
- en ligne de commande, par l'API (fonction à mettre dans `~/.zshrc` ou `~/.bashrc`) :

```bash
demande() {  # demande "system prompt" "question"
  python3 -c 'import json,sys; print(json.dumps({"model":"<modele>","system":sys.argv[1],"prompt":sys.argv[2],"think":False,"stream":False}))' "$1" "$2" |
    curl -s http://127.0.0.1:11434/api/generate -d @- |
    python3 -c 'import json,sys; r=json.load(sys.stdin); print(r.get("response") or r)'
}
```

## 7. « Ça souffle fort »

```bash
top -b -n1 | head -12; cat /sys/class/thermal/thermal_zone0/temp
sudo journalctl -u ollama -S "-10 min" | grep -E "progress|POST"   # qui demande, où il en est
```

Vérifier d'abord que ce n'est pas notre propre mesure. L'adresse dans la ligne `[GIN]` désigne le
client. Un agent en conteneur ne voit pas les disques de l'hôte : il peut chercher en boucle un
dossier qui n'existe pas chez lui. Pour tout couper : `sudo systemctl restart ollama`.
