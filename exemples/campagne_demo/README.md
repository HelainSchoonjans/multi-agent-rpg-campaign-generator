# Exemple de personnages et sessions jouées

Ce dossier illustre le format attendu par le **script 2** (adaptation
personnalisée) : `personnages/*.md` et `sessions_jouees/*.md`, en texte
libre — aucun format strict n'est imposé, les agents d'extraction
(`ProfilAgent`, `ChoixExtractionAgent`) sont conçus pour tolérer des
biographies et comptes-rendus rédigés librement.

## Ce que ces fichiers démontrent

- **`aldric.md`** et **`seraphine.md`** contiennent chacun une section
  "Fils non résolus" explicite — ce n'est pas obligatoire (le LLM peut les
  déduire d'une biographie en prose), mais les nommer clairement aide le
  `HookWeaverAgent` à cibler des propositions pertinentes.
- **`session_02_le_marche_noir.md`** contient un choix marquant clairement
  identifiable (voler le fragment de grimoire plutôt que de livrer la
  cargaison intacte) avec sa conséquence immédiate — c'est ce type de
  passage que le `ChoixExtractionAgent` est censé repérer.

## Utilisation

Copie ce dossier dans une campagne déjà générée par le script 1 :

```bash
cp -r exemples/campagne_demo/personnages ./campagnes/tombeau_oublie/
cp -r exemples/campagne_demo/sessions_jouees ./campagnes/tombeau_oublie/

python -m adaptation.main --dossier-campagne ./campagnes/tombeau_oublie \
  --scenario-cible session_02_le_marche_noir.md
```

Remplace ensuite ces fichiers par les biographies et comptes-rendus réels de
ta table — ils ne servent que de gabarit de démonstration et sont aussi
utilisés par la suite de tests (`tests/adaptation/`).
