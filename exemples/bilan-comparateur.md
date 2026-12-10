# LexDiff : comparaison historique et simulation

## Deux dates, deux codes

Comparer le **1ᵉʳ janvier 2025** au **31 octobre 2026** sur les exports épinglés décrits dans [la validation multi-code](validation-multicode.md). Ces chiffres décrivent le contenu des exports, pas un décompte officiel des dispositions.

| Corpus principal | Articles applicables, avant → après | Texte ou section modifiés | Apparitions | Disparitions | Appariements incertains |
|---|---:|---:|---:|---:|---:|
| Énergie | 3 184 → 3 226 | 266 | 232 | 190 | 2 |
| Civil, avec Énergie indexé | 2 890 → 2 899 | 17 | 11 | 2 | 0 |

- **Énergie :** dans l’export, [D. 321-30](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048427556) est présent aux deux dates et cite le [L. 143-6-1](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047922096). Le renvoi passe de « résolu » à « abrogé » selon le statut de la version cible en fin de validité.
- **Civil :** une source inchangée renvoie à [une version antérieure](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000006432731), puis à [une nouvelle version](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053775765). LexDiff présente les deux liens même si le renvoi reste résolu.

La comparaison ne suit pas les renumérotations et ne prétend pas attribuer une cause juridique à chaque changement. Le contrôle des renvois dans les tests couvre les cibles résolues, ambiguës, abrogées ou hors corpus, et les homonymes dans des codes différents.

## Simuler la retouche de D. 142-10

Avec [la proposition JSON d’exemple](revue-D142-10.json), la simulation affiche le retrait du renvoi au L. 631-2, sans nouveau renvoi. Elle vérifie que le fragment d’origine est unique et que la version est applicable à la date choisie. Le test vérifie aussi que le fichier de données ne change pas.

## Reproduire

Les commandes Énergie se trouvent dans [le README](../README.md#comparer-deux-dates-et-simuler-une-modification). Pour le Code civil, télécharger [le Parquet épinglé](https://huggingface.co/datasets/AgentPublic/legi/resolve/459f3ac771d168feb48ef6a3e329fb284475d147/data/legi-latest/legi_code_civil/legi_code_civil_part_0.parquet), le normaliser, puis comparer :

```bash
python corpus.py legi_code_civil_part_0.parquet civil.jsonl.gz \
  --code LEGITEXT000006070721 --titre "Code civil" --instantane 2026-10-31 \
  --source https://huggingface.co/datasets/AgentPublic/legi/resolve/459f3ac771d168feb48ef6a3e329fb284475d147/data/legi-latest/legi_code_civil/legi_code_civil_part_0.parquet \
  --sha256 eb5bf675ec36ec4d70d87a81959651b3c0ab38758ab4b33e41c55ed4dc9b8eb0
python lexdiff.py comparer civil.jsonl.gz --avant 2025-01-01 --apres 2026-10-31 \
  --index-corpus donnees/energie-2026-10-31.jsonl.gz \
  --json civil-comparaison.json --rapport civil-comparaison.md --html civil-comparaison.html
```

La normalisation Parquet utilise DuckDB et NumPy. Le comparateur et le simulateur n’ont pas de dépendance tierce.
