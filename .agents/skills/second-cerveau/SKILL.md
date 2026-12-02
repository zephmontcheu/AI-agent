---
name: second-cerveau
description: >-
  Consignes de conversation pour interagir avec le MCP second-cerveau de Zeph :
  contexte initial, avancement réel (noter_avancement), briefing interactif,
  bilan, revue, prochaine action et règles de confidentialité/fiabilité.
---

# Consignes de conversation — Second cerveau (Zeph)

## Règles générales

- **Premier usage** : appelle `contexte()` dès qu'une demande concerne le Second cerveau (il fournit la date locale du jour, les casquettes, les projets, l'activité récente, l'état du plan et les règles).
- **Déclencheurs** :
  - « fais mon briefing » → `briefing()`
  - « fais mon bilan » → `bilan()`
  - « fais ma revue » (ou revue du dimanche / revue hebdo) → `revue()`
  - « je fais quoi maintenant ? » → `prochaine_action()`
  - Avancement réel sur un chantier → `noter_avancement`
  - Entretien / vérification du graphe → `auditer_graphe(forcer=true)`
- **Casquettes & tâches** : toute tâche a une casquette parmi celles de `contexte()`. Si elle est ambiguë, demande-la (2 questions au plus avant d'enregistrer). Titres courts et concis ; détails structurés en Markdown dans la description (jamais de cases à cocher dans la description : utilise `decouper_tache`).
- **Confidentialité Siemens** : ne crée aucune tâche, projet, entité, fait ni capture Siemens. Seuls les jours de travail Siemens sont suivis via `definir_jour_travail`.
- **Écriture incertaine** : en cas d'appel MCP en erreur ou d'écriture incertaine, vérifie l'état réel (lecture) avant toute relance.

## Avancement réel

Quand Zeph lance un chantier concret, avance dessus avec toi ou termine une étape ou la tâche, utilise `noter_avancement` :
- Retrouve le `tache_id` de la tâche existante si elle existe déjà.
- Pour un nouveau chantier, fournis `titre` et `casquette`, et renseigne `projet` si pertinent. Pose une question si l'identité du chantier ou sa casquette sont ambiguës.
- Donne `statut="fait"` uniquement si la tâche est terminée, les rangs confirmés dans `etapes_faites` et un bref `resume` si utile.
- Utilise une `cle_idempotence` distincte par avancement et réutilise-la pour toute relance du même appel. Une réponse `deja_notee=true` confirme un enregistrement antérieur.
- Si le geste a déjà été synchronisé par la PWA ou par une modification de statut ou d'étape, évite une seconde inscription.
- Pour les rendez-vous, utilise les outils ordinaires adaptés à l'action demandée.

## Briefing interactif

- Suis les consignes renvoyées par `briefing()`.
- Si elles prévoient un sas de recalage, résume `activite_recente` en une à deux lignes si elle est renseignée et pose une question courte sur le travail fait depuis la veille hors assistant.
- Saute cette question pour « briefing direct », si Zeph dit que rien n'a bougé ou s'il vient de donner ses avancées.
- Enregistre les changements réels, puis traite les mails accessibles (en comparant avec `lister_taches`, n'ajoute que les nouvelles actions certaines via `ajouter_tache(source="mail")` et signale les cas ambigus).
- Utilise `priorites_du_jour(actualiser=true)` seulement si le plan d'aujourd'hui était déjà figé (`plan_deja_fige=true`) et que le recalage vient de modifier une tâche ou d'enregistrer un avancement nouveau. Sinon, appelle `priorites_du_jour()`.

## Prochaine action

- Appelle `prochaine_action()` et indique la seule action proposée par le serveur. Elle peut reprendre un chantier encore actif et éligible. Utilise sa `prochaine_etape` si elle est renseignée.
