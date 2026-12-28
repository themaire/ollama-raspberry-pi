#!/usr/bin/env python3
"""Banc d'essai d'un modèle Ollama sur une petite machine (bibliothèque standard seule).

Usage, sur la machine qui héberge Ollama, ou depuis une autre par SSH :
    python3 banc.py <modele> [--contexte N] [--tokens N] [--sans-cache]
    ssh <hote> 'python3 - <modele> --tokens 2000' < banc.py

Mesure : chargement, mémoire, vitesses de lecture et d'écriture, appels d'outils en
français, puis effet du cache de lecture sur un 2e message.
Lancer UN modèle à la fois : deux en parallèle faussent les mesures.
Sans --contexte, le contexte du modèle est gardé (ne recharge pas un modèle en service).
"""
import argparse
import json
import os
import time
import urllib.request

URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")


def appel(chemin, corps=None, delai=900):
    donnees = None if corps is None else json.dumps(corps).encode()
    req = urllib.request.Request(URL + chemin, donnees, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=delai) as r:
        return json.load(r)


def outil(nom, description, champs):
    return {"type": "function", "function": {
        "name": nom, "description": description,
        "parameters": {"type": "object", "required": list(champs),
                       "properties": {c: {"type": "string", "description": d} for c, d in champs.items()}}}}


OUTILS = [
    outil("meteo", "Donne la météo d'une ville", {"ville": "nom de la ville"}),
    outil("allumer_lampe", "Allume ou éteint une lampe de la maison", {"piece": "pièce", "etat": "on ou off"}),
    outil("creer_rappel", "Crée un rappel", {"texte": "contenu", "heure": "heure HH:MM"}),
    outil("etat_conteneur", "Donne l'état d'un conteneur Docker", {"nom": "nom du conteneur"}),
]
# question, outil attendu (None = aucun), morceaux attendus dans les arguments
CAS = [
    ("Quel temps fait-il à Lyon ?", "meteo", {"ville": "lyon"}),
    ("Éteins la lampe du salon s'il te plaît.", "allumer_lampe", {"piece": "salon", "etat": "off"}),
    ("Rappelle-moi de sortir les poubelles à 19h30.", "creer_rappel", {"heure": "19:30", "texte": "poubelle"}),
    ("Est-ce que le conteneur jellyfin tourne ?", "etat_conteneur", {"nom": "jellyfin"}),
    ("Merci, bonne soirée !", None, {}),
]


def vitesse(r, quoi):
    duree = r.get(quoi + "_duration", 0) / 1e9
    return (r.get(quoi + "_count", 0) / duree) if duree else 0.0


def main():
    p = argparse.ArgumentParser(description="Banc d'essai d'un modèle Ollama")
    p.add_argument("modele")
    p.add_argument("--contexte", type=int, help="num_ctx à imposer (sinon celui du modèle)")
    p.add_argument("--tokens", type=int, default=2000, help="longueur approximative du texte de lecture")
    p.add_argument("--sans-cache", action="store_true", help="sauter la mesure du cache")
    a = p.parse_args()

    options = {"temperature": 0.2, "seed": 7}
    if a.contexte:
        options["num_ctx"] = a.contexte
    deja_charge = a.modele in [m["name"] for m in appel("/api/ps")["models"]]

    def chat(messages, n=60, outils=None):
        corps = {"model": a.modele, "messages": messages, "think": False, "stream": False,
                 "options": {**options, "num_predict": n}}
        if outils:
            corps["tools"] = outils
        return appel("/api/chat", corps)

    try:
        r = chat([{"role": "user", "content": "Explique en trois phrases ce qu'est un Raspberry Pi."}], 120)
        print(f"chargement     : {r.get('load_duration', 0) / 1e9:.1f} s"
              + (" (déjà chargé)" if deja_charge else ""))
        print(f"écriture       : {vitesse(r, 'eval'):.1f} tokens/s")
        for m in appel("/api/ps")["models"]:
            print(f"mémoire        : {m['size'] / 1e9:.2f} Go annoncés, contexte {m.get('context_length')} ({m['name']})")

        reussis = 0
        for question, attendu, morceaux in CAS:
            message = chat([{"role": "user", "content": question}], 160, OUTILS)["message"]
            appels = message.get("tool_calls") or []
            if attendu is None:
                ok = not appels
            else:
                ok = len(appels) == 1 and appels[0]["function"]["name"] == attendu and all(
                    v in str(appels[0]["function"]["arguments"].get(c, "")).lower() for c, v in morceaux.items())
            reussis += ok
            if not ok:
                print(f"  outil raté   : {question} -> "
                      f"{[x['function'] for x in appels] or message.get('content', '')[:100]}")
        print(f"outils         : {reussis}/{len(CAS)}")

        # ~21 tokens par ligne ; l'horodatage en tête garantit une première lecture sans cache
        regles = "\n".join(f"Règle {i} : le service numéro {i * 7} doit répondre en moins de {i * 13 % 97} ms."
                           for i in range(1, max(2, a.tokens // 21)))
        fil = [{"role": "system", "content": f"Essai {time.time()}.\n{regles}"},
               {"role": "user", "content": "Raconte une longue histoire de chat."}]
        # Réponse de 330 tokens : trop courte, les modèles hybrides ne peuvent pas reprendre le cache
        r = chat(fil, 20 if a.sans_cache else 330)
        print(f"lecture        : {r['prompt_eval_count']} tokens en {r['prompt_eval_duration'] / 1e9:.1f} s "
              f"({vitesse(r, 'prompt_eval'):.1f} tokens/s)")
        if not a.sans_cache:
            fil += [{"role": "assistant", "content": r["message"]["content"]},
                    {"role": "user", "content": "Merci, dis au revoir."}]
            r = chat(fil, 15)
            print(f"2e message     : {r['prompt_eval_duration'] / 1e9:.1f} s de lecture, "
                  f"{r.get('prompt_eval_cached_count', '?')} tokens repris du cache sur {r['prompt_eval_count']}")
    finally:
        if not deja_charge:
            appel("/api/generate", {"model": a.modele, "keep_alive": 0})


if __name__ == "__main__":
    main()
