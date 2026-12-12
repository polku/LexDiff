# Même chiffre, deux fonctions juridiques

**40 % en 2030** ne suffit pas pour rapprocher deux règles :

| Passage | Ce que le chiffre mesure | Rôle du passage |
|---|---|---|
| Code de l’énergie, [L. 100-4 I, 4°](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047717642/2026-01-01) | Part des renouvelables dans la production électrique | Cible de politique énergétique, qualifiée de programmatique dans [la décision du Conseil d’État 471039, points 11–12](https://www.conseil-etat.fr/fr/arianeweb/CE/decision/2024-11-06/471039). |
| Code de la construction et de l’habitation, [L. 174-1 I, 1°](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043977483) | Baisse de la consommation finale des bâtiments tertiaires concernés par rapport à une référence non antérieure à 2010 | Une des voies de conformité, avec une voie en valeur absolue et des modulations. Ce n’est ni le même indicateur ni le même périmètre. |

Dans L. 100-4, le I bis porte sur certaines décisions d’arrêt et le II prévoit un rapport au Parlement. La qualification du **4°** n’est pas appliquée au reste de l’article. Dans le code de la construction, [R. 185-2](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043819587) décrit une procédure de contrôle : manquer le chiffre ne déclenche pas automatiquement une amende.

## Vérification par LexDiff

Sur les exports au 31 octobre 2026, les six annotations d’exemple se rattachent à une version et à un passage uniques. Avec le seul corpus Énergie, les deux annotations Construction restent « non vérifiées : code non chargé ».

Le fichier [d’annotations](annotations-clauses.json) contient la lecture humaine et ses sources. Le programme contrôle le code, la version, son applicabilité à la date d’analyse et l’unicité de l’extrait (espaces normalisés) dans les fragments conservés. Le résultat JSON indique le fragment et les positions dans le texte normalisé, indexés à partir de zéro. Un extrait absent, ambigu ou attaché à une autre version ne reçoit aucune qualification. Ce contrôle ne valide pas en lui-même l’interprétation du droit. Les sorties de l’audit et du tri ne changent pas.

## Reproduire sur les deux codes

Télécharger [l’export Construction épinglé](https://huggingface.co/datasets/AgentPublic/legi/resolve/459f3ac771d168feb48ef6a3e329fb284475d147/data/legi-latest/legi_code_de_la_construction_et_de_l_habitation/legi_code_de_la_construction_et_de_l_habitation_part_0.parquet) et le normaliser, comme dans [l’exemple Code civil](bilan-comparateur.md#reproduire), avec le code `LEGITEXT000006074096`, le titre `Code de la construction et de l’habitation`, la date `2026-10-31`, l’URL épinglée ci-dessus et le SHA-256 `d8c4c734e8d75173e7335f0f34531d0a7d293e09d5dfa889170d2ff96a010d58`. Nommer le résultat `cch.jsonl.gz`.

```bash
python lexdiff.py documenter donnees/energie-2026-10-31.jsonl.gz cch.jsonl.gz \
  --date 2026-10-31 --annotations exemples/annotations-clauses.json \
  --json clauses.json --rapport clauses.md
```
