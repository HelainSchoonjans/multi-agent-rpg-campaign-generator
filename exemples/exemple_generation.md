# Exemple — Génération d'une campagne complète

Ce document montre comment lancer le script 1 pour générer une campagne, avec
un exemple concret prêt à copier-coller.

## Paramètres de l'exemple

| Paramètre | Valeur | Description |
|---|---|---|
| `--dossier` | `./campagnes/pierrenoire` | Dossier de sortie (créé automatiquement) |
| `--univers` | `"Cité portuaire corrompue et ses bas-fonds"` | Setting de la campagne |
| `--systeme` | `"D&D 5.0"` | Système de jeu (défaut) |
| `--niveau-min` | `3` | Niveau de départ des personnages |
| `--niveau-max` | `6` | Niveau maximum prévu |
| `--joueurs` | `4` | Nombre de joueurs |
| `--sessions` | `6` | Nombre de sessions prévues |
| `--ton` | ``"sombre, intrigues politiques"` | Ton narratif souhaité |

## Commande

```bash
python main.py \
  --dossier ./campagnes/pierrenoire \
  --univers "Cité portuaire corrompue et ses bas-fonds" \
  --niveau-min 3 --niveau-max 6 \
  --joueurs 4 --sessions 6 \
  --ton "sombre, intrigues politiques"
```

Sur Windows (CMD) :

```bat
python main.py ^
  --dossier ./campagnes/pierrenoire ^
  --univers "Cité portuaire corrompue et ses bas-fonds" ^
  --niveau-min 3 --niveau-max 6 ^
  --joueurs 4 --sessions 6 ^
  --ton "sombre, intrigues politiques"
```

## Ce qui est généré

Après exécution, le dossier `./campagnes/pierrenoire/` contiendra :

```
pierrenoire/
├── campagne_config.json        # paramètres validés
├── checkpoints.sqlite          # état LangGraph (pour la reprise)
├── arcs/                       # arcs narratifs découpés par le planificateur
├── sessions/                   # scénarios et défis par session
├── npcs/                       # PNJ générés avec statistiques
├── lieux/                      # descriptions de lieux
├── rencontres/                 # rencontres équilibrées avec budget XP
├── recompenses/                # objets magiques et récompenses
└── latex/
    └── campagne.tex            # document complet (+ campagne.pdf si latexmk installé)
```

## Reprendre après interruption

Si la génération est interrompue, relancer **exactement la même commande**
reprend au dernier nœud complété grâce au checkpoint SQLite :

```bash
python main.py \
  --dossier ./campagnes/pierrenoire \
  --univers "Cité portuaire corrompue et ses bas-fonds" \
  --niveau-min 3 --niveau-max 6 \
  --joueurs 4 --sessions 6 \
  --ton "sombre, intrigues politiques"
```

Seul `--dossier` est obligatoire lors d'une reprise — les autres arguments
sont récupérés depuis `campagne_config.json`.

## Étape suivante — Adaptation aux joueurs

Une fois la campagne générée, copie des biographies de PJ et des comptes-rendus
de sessions dans le dossier, puis lance le script 2 :

```bash
# Copier les exemples fournis pour tester
cp -r exemples/campagne_demo/personnages ./campagnes/pierrenoire/
cp -r exemples/campagne_demo/sessions_jouees ./campagnes/pierrenoire/

# Tissage narratif général
python -m adaptation.main --dossier-campagne ./campagnes/pierrenoire

# Avec analyse des choix d'une session précise
python -m adaptation.main \
  --dossier-campagne ./campagnes/pierrenoire \
  --scenario-cible session_02_le_marche_noir.md
```

## Modèles Ollama utilisés

| Rôle | Modèle | Raison |
|---|---|---|
| Planificateur, vérificateur | `qwen2.5:7b` | Raisonnement structuré, sortie JSON fiable |
| Génération de contenu | `llama3.2:3b` | Rapide pour les tâches narratives |
| Embeddings (variété) | `nomic-embed-text` | Similarité sémantique — fallback lexical si absent |

Pour utiliser d'autres modèles, modifie `agents/base.py`.
