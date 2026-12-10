# Validation multi-code

Le moteur utilise l’identifiant du code et celui de la version de chaque article. Un renvoi non résolu reste une piste, pas une erreur déclarée.

## Exécutions sur des données réelles

Quatre instantanés au **31 octobre 2026** ont été traités avec le même moteur. Les volumes comptent les versions applicables présentes dans chaque export, pas un décompte officiel à la date de lecture.

| Code audité | Articles applicables | Codes indexés en plus |
|---|---:|---|
| Code de l’énergie | 3 226 | Environnement et Civil |
| Code de l’environnement | 7 276 | Énergie |
| Code civil | 2 899 | Environnement |
| Code de la route | 1 174 | Civil |

Le Code de l’énergie renvoie, entre autres, du [D. 111-55](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047365015) au [L. 222-1 du Code de l’environnement](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047303223). Le moteur résout la version du **code cible**, au lieu de prendre un numéro équivalent par hasard dans le code analysé. Les tests couvrent les numéros homonymes, « du présent code », « du même code », les variantes 1er et L. 100-1 A, les données manquantes et l’ambiguïté d’un intitulé.

Sources : export [AgentPublic/legi, révision épinglée](https://huggingface.co/datasets/AgentPublic/legi/tree/459f3ac771d168feb48ef6a3e329fb284475d147/data/legi-latest), transformation des données DILA. Pour reproduire la normalisation, sélectionner le Parquet et son SHA-256 dans les métadonnées du fichier ; fournir les paramètres décrits dans le README. Les instantanés ne constituent pas une copie à jour du code au moment de la lecture.

## XML natif

Avec le [différentiel DILA du 8 novembre](https://echanges.dila.gouv.fr/OPENDATA/LEGI/LEGI_20261108-210452.tar.gz), le catalogue a reconnu 19 codes et l’audit d’exemple a parcouru 9 articles du Code de l’environnement applicables compris dans ce fichier. Ce différentiel n’est pas le stock global ; le test vérifie l’import et la sélection, pas la couverture de tout le code :

```bash
python catalogue.py LEGI_20261108-210452.tar.gz --date 2026-11-08 -o catalogue.json
python lexdiff.py audit LEGI_20261108-210452.tar.gz --catalogue catalogue.json --code "Code de l’environnement" --indexer "Code de l’énergie" --instantane 2026-11-08 --json audit.json --rapport audit.md
```

Les embeddings locaux peuvent être générés pour n’importe lequel de ces corpus. L’intégration LM Studio a été testée avec des réponses simulées, pas avec un serveur LM Studio réel. Les scores de similarité et les propositions générées ne valent pas une validation juridique.

