# Journal

La plus récente en haut. Git garde le *quoi*, ce journal garde le *pourquoi*.

## 28 décembre 2026 : publication

- **Pourquoi** : ce travail est né dans un dépôt privé de skills ; il peut servir à d'autres.
- **Question du jour** : utiliser Ministral 3B avec 64k de contexte. Estimé à 6 ou 7 Go, donc trop pour
  un Pi 5 de 8 Go déjà chargé, mais possible sur un 16 Go. Plus de RAM donne de la place, pas de la
  vitesse.
- **Appris** : les appels d'outils ne suffisent pas à juger la fiabilité d'un petit modèle. Il faut de
  vraies tâches dont on connaît la réponse, plusieurs fois chacune.

## 27 décembre 2026 : une soirée de mesures

- **Pourquoi** : un agent IA branché sur un modèle local mettait plus de 9 minutes à dire bonjour.
- **Appris** : l'attente vient de la lecture du prompt ; elle ralentit avec la longueur ; un cache de
  8 Go par défaut ne va pas avec un modèle gardé en mémoire sur 8 Go de RAM.
- **Erreurs à ne pas refaire** : avoir regardé un conteneur Ollama vide au lieu du vrai service, estimé
  la lecture depuis un essai trop court, et conclu trop vite que le cache ne marchait pas, sur des
  réponses de 15 tokens.
- **Vérifié en vrai** : remettre un seul groupe d'outils entre deux messages a fait relire 3 300 tokens
  sur 5 600.

## Leçons apprises

- Mesurer avant de croire, et remesurer avec un cas réaliste.
- Alléger ce qu'on envoie au modèle avant de régler le moteur.
