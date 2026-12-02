#!/usr/bin/env bash
set -euo pipefail

# Consomme stdin sans appeler le MCP (le hook reste purement local).
cat >/dev/null || true

cat <<'EOF'
{
  "injectSteps": [
    {
      "systemMessage": {
        "systemMessage": "Second cerveau (Zeph) : n'appelle le MCP second-cerveau que lorsqu'une demande le justifie. Au premier usage, appelle contexte() puis suis le skill .agents/skills/second-cerveau/SKILL.md. Déclencheurs : « fais mon briefing » -> briefing, « fais mon bilan » -> bilan, « fais ma revue » -> revue, « je fais quoi maintenant ? » -> prochaine_action, avancement réel -> noter_avancement (avec cle_idempotence). En cas d'écriture incertaine, vérifie l'état avant toute relance."
      }
    }
  ]
}
EOF
