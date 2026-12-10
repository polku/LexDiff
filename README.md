# Linter juridique — Code de l’énergie

Le projet livre trois fonctions : **auditer les renvois**, **repérer des articles à comparer**, **préparer et contrôler une proposition de modification**. Les conclusions juridiques restent à relire avant toute utilisation. Voir `exemples/bilan-audit.md` pour les cas vérifiés.

## Lancer l'audit sur le code entier (instantané fourni)

Python 3.11 ou plus récent. La commande principale fonctionne sans installer de dépendances :

```bash
python analyse_code.py donnees/energie-2026-10-31.jsonl.gz \
  --cache donnees/candidats-2026-10-31.json --top 200 \
  --json audit.json --rapport audit.md
python -m unittest discover -s tests -v
```

Le corpus est une transformation de l'export DILA traité par AgentPublic, épinglé au 31 octobre 2026 avec SHA-256. Les articles et dates sont conservés par identifiant de version. Les fragments sont gardés séparément ; leurs chevauchements peuvent répéter des occurrences. Ne pas traiter les comptes d'occurrences comme des nombres de problèmes indépendants. L'audit refuse une date postérieure à la source. Il ne couvre pas les autres codes dans cet instantané. Le ZIP embarque le graphe et les constats compressés (`exemples/audit-complet.json.gz`), le rapport complet Markdown et le cache des 200 candidats sémantiques et 20 pistes de placement.

### Recalcul des proximités

Les rapprochements utilisent les embeddings BGE-M3 d'AgentPublic, moyennés par version et comparés par cosinus. Les écarts de seuils et délais sont des indices à vérifier, pas des contradictions établies. La piste « placement » compare un article aux autres articles de sa section, et peut remonter un sujet rare mais légitime.

```bash
python -m pip install duckdb numpy
# Télécharger le fichier Parquet depuis l'URL épinglée de corpus.py.
python corpus.py legi_code_de_l_energie_part_0.parquet energie.jsonl.gz --vectors vecteurs.npz
python analyse_code.py energie.jsonl.gz --vectors vecteurs.npz --top 200 \
  --json audit.json --rapport audit.md
```

### Revue et diff

```bash
python revue.py donnees/energie-2026-10-31.jsonl.gz --valider exemples/revue-D142-10.json
python revue.py donnees/energie-2026-10-31.jsonl.gz --prompt LEGIARTI000031747799 LEGIARTI000023987314
```

Le prompt peut être copié dans un modèle de votre choix. Avec **LM Studio** et son serveur local démarré :

```bash
python revue.py donnees/energie-2026-10-31.jsonl.gz --lm-studio \
  LEGIARTI000031747799 LEGIARTI000023987314 --model <identifiant-du-modele> > revue.json
python revue.py donnees/energie-2026-10-31.jsonl.gz --valider revue.json
```

L’appel LM Studio n'utilise que `127.0.0.1` et doit être lancé volontairement. Le client HTTP et le contrôle de réponse ont des tests simulés ; aucun modèle LM Studio réel n'a été exécuté lors de cette livraison. Le validateur refuse les références hors corpus, versions non applicables, extraits non uniques, articles fragmentés et suppressions implicites. Il ne peut pas vérifier l'équivalence juridique. Aucun changement de texte n'est appliqué automatiquement.

## Lancer le pilote

Python 3.11 ou plus récent. Depuis la racine du dossier :

```bash
python linter.py exemples/legi-pilote.tar.gz --date 2026-12-10 \
  --notice "Échantillon de sept textes DILA via Jurisfac ; voir exemples/sources-pilote.json." \
  -o rapport.md
python -m unittest discover -s tests -v
```

Le rapport livré est `exemples/rapport-pilote.md`. Six articles sont audités, de R. 241-25 à R. 241-29-1. La septième entrée permet de résoudre le renvoi vers l’article 131-13 du Code pénal. R. 241-28 **et** R. 241-29 mentionnent le comité consultatif de l’utilisation de l’énergie : ce sont des mentions à vérifier, pas des constats d’abrogation.

Deux jeux sont livrés, volontairement distincts :

- `exemples/legi-pilote.tar.gz` : sept textes publiés, issus de la DILA et récupérés auprès de Jurisfac, recoupés sur Légifrance pour les références du pilote puis reconditionnés en XML compatible LEGI. Ce n’est ni le XML original, ni un historique complet. Le manifeste détaille la provenance de chaque article.
- `exemples/legi-delta-natif-extrait.tar.gz` : 28 fichiers XML natifs issus du [différentiel DILA du 8 novembre 2026](https://echanges.dila.gouv.fr/OPENDATA/LEGI/LEGI_20261108-210452.tar.gz), vérifiés via un test dédié. Ce n’est pas un code complet et il ne contient pas la section chauffage.

## Utiliser le stock LEGI officiel

La CLI accepte un répertoire d’articles XML, une archive tar.gz ou une liste de sources. Avec le [stock officiel de la DILA](https://echanges.dila.gouv.fr/OPENDATA/LEGI/), donner le stock global puis **tous** ses différentiels utiles dans l’ordre chronologique ; omettre un différentiel peut fausser les résultats. Le traitement ne décompresse pas les archives sur disque. Il prend en compte les suppressions déclarées et la dernière version de chaque fichier. Ce chemin est vérifié sur des archives de test et un extrait XML natif, pas encore sur un stock intégral.

```bash
# Exécuter avec les chemins correspondant à votre stock et à vos différentiels.
python linter.py /donnees/Freemium_legi_global_*.tar.gz /donnees/LEGI_*.tar.gz \
  --date 2026-12-10 --format json -o audit.json

# Pour ne pas relire le stock global à chaque exécution, fabriquer un extrait.
python preparer_extrait.py /donnees/Freemium_legi_global_*.tar.gz /donnees/LEGI_*.tar.gz \
  -o energie-et-penal.tar.gz
```

Par défaut, Code de l’énergie : `LEGITEXT000023983208` ; sous-section : `LEGISCTA000031748163`. `--section ''` audite tout le code chargé ; `--index-code CID` ajoute un code à l’index. Reconnaissance explicite des intitulés du Code de l’énergie et du Code pénal pour ce pilote. Toute autre citation externe reste hors corpus plutôt que d’être rattachée par erreur à un numéro homonyme.

## Interpréter le rapport

- **Résolu** : une seule version applicable à la date d’analyse.
- **Abrogé** : dernière version échue explicitement marquée `ABROGE`, sans version active trouvée dans le corpus. Une simple fin de version ne suffit pas.
- **Hors corpus** : destination non établie dans les données chargées.
- **Ambigu** : plusieurs versions applicables trouvées.
- **Mention à vérifier** : règle pilote pour le comité ; ce n’est pas une analyse générale des organismes.

Les renvois textuels courants, listes et bornes de plages sont reconnus. Une plage ne vaut pas contrôle de chacun des articles intermédiaires. Le prototype ne suit pas encore tous les renvois implicites ou ambigus, les règles transitoires, la jurisprudence, les chaînes d’arrêts et décrets ni les droits européens. Le bilan contient une revue ciblée ; elle ne permet pas de mesurer la précision sur l’ensemble du code.

Données : Direction de l’information légale et administrative (DILA), Licence Ouverte / Etalab 2.0. Les liens officiels permettent de vérifier chaque référence.
