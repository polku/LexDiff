# LexDiff · Linter juridique multi-code

Le projet livre trois fonctions : **auditer les renvois**, **repérer des articles à comparer**, **préparer et contrôler une proposition de modification**. Les conclusions juridiques restent à relire avant toute utilisation. Voir `exemples/bilan-audit.md` pour les cas vérifiés.

## Auditer un autre code français

LexDiff choisit le **titre officiel ou l’identifiant LEGITEXT**, sans liste de codes codée en dur. Le catalogue est construit sur les notices du [stock LEGI de la DILA](https://www.data.gouv.fr/datasets/legi-codes-lois-et-reglements-consolides). Fournir le stock puis ses différentiels dans l’ordre chronologique. `--instantane` indique la date de couverture que vous avez vérifiée.

```bash
python catalogue.py /donnees/Freemium_legi_global_*.tar.gz /donnees/LEGI_*.tar.gz --date 2026-11-08 -o catalogue.json
python lexdiff.py audit /donnees/Freemium_legi_global_*.tar.gz /donnees/LEGI_*.tar.gz --catalogue catalogue.json --code "Code de l’environnement" --indexer "Code de l’énergie" --instantane 2026-11-08 --json audit.json --rapport audit.md
```

`--indexer` est répétable. Il ajoute des cibles sans étendre le périmètre audité. Les renvois résolus vers un autre code sont dans `graphe.aretes_intercodes`. Un intitulé ambigu ou externe non reconnu n’est pas arbitrairement rattaché à un article homonyme. Pour auditer une section native, ajouter `--section LEGISCTA…`. Pour signaler un intitulé précis, utiliser `--mention "Nom de l’organisme"`. Le moteur ne déduit pas le statut juridique d’une mention.

### Recherche sémantique sur le code choisi

Pour travailler localement sans sauvegarder les gros Parquets, normaliser le code voulu puis générer ses embeddings avec un **modèle d’embeddings** chargé dans LM Studio (NumPy nécessaire). Un modèle de chat, distinct, peut relire les candidats avec `revue.py`.

```bash
python lexdiff.py normaliser /donnees/Freemium_legi_global_*.tar.gz /donnees/LEGI_*.tar.gz --catalogue catalogue.json --code "Code civil" --instantane 2026-11-08 -o civil.jsonl.gz
python vectoriser.py civil.jsonl.gz --model <identifiant-du-modele-embeddings> -o civil.npz
python analyse_code.py civil.jsonl.gz --vectors civil.npz --json audit.json --rapport audit.md
```

Les vecteurs locaux sont associés au corpus et à la date d’analyse. Pour ajouter des cibles avec des corpus normalisés déjà prêts, répéter `--index-corpus chemin.jsonl.gz` sur `analyse_code.py`. L’adaptateur `corpus.py` accepte d’autres exports AgentPublic au même format, avec `--code`, `--titre`, `--source`, `--sha256` et `--instantane`.

Voir [validation multi-code](exemples/validation-multicode.md). Les tests de vectorisation emploient un serveur simulé ; ils sont optionnels si NumPy n’est pas installé. Les PDF, codes étrangers et citations qui ne nomment pas suffisamment leur texte ne sont pas pris en charge automatiquement.


## Trier les pistes de revue

`trier` produit une liste de lecture motivée : répétitions textuelles, écarts chiffrés dans une formulation alignée, et cas dont il faut d’abord comparer les périmètres. La file JSON conserve les identifiants des versions, les liens Légifrance et les extraits. Elle n’affirme ni contradiction, ni redondance juridique.

```bash
python lexdiff.py trier donnees/energie-2026-10-31.jsonl.gz --json revue.json --rapport revue.md
python lexdiff.py trier donnees/energie-2026-10-31.jsonl.gz --cache donnees/candidats-2026-10-31.json --categorie "périmètre à comparer" --top 20 --json revue.json --rapport revue.md
```

Sans modèle, le tri cherche des textes identiques et des formulations alignées qui diffèrent par des valeurs dans les mêmes unités. Pour élargir la recherche, utiliser un `--cache` compatible, ou `--vectors` pour des embeddings de ce corpus. Avec un modèle, les quantités non alignées sont des indices faibles, jamais des règles déclarées incompatibles. Les sections différentes, exceptions et restrictions abaissent la priorité. Appliquer le même outil à tout corpus LEGI normalisé. Voir [le bilan du tri](exemples/bilan-tri.md).

## Cartographier les articles modifiés ensemble

`lexdiff.py couplage` utilise les liens vers les actes modificateurs dans le XML natif LEGI pour repérer les articles qui évoluent ensemble. Il produit les actes sourcés, un rapport Markdown et une matrice HTML facultative. Ce regroupement aide à lire et à enquêter, sans proposer automatiquement de déplacer le texte. [Exemple reproductible](exemples/bilan-couplage.md).

La commande `lexdiff.py export-git` produit en parallèle un dépôt local neuf, un fichier Markdown par numéro et par code, et des commits datés pour `git log` et `git diff`. Les commits représentent les changements d’état, pas les actes modificateurs eux-mêmes.

## Documenter le rôle de passages précis

`lexdiff.py documenter` rattache des annotations de revue (objectif, mise en œuvre, rapport ou obligation) à des passages exacts dans un ou plusieurs corpus. Un passage absent ou ambigu reste non qualifié. [Exemple : deux seuils de 40 % qui ne mesurent pas la même chose](exemples/bilan-clauses.md).

## Comparer deux dates et simuler une modification

Le comparateur travaille sur un **seul corpus normalisé qui conserve ses versions historiques**. Il aligne les numéros dans le code choisi, affiche les passages ajoutés ou retirés dans le texte et réévalue les renvois des versions sources communes aux deux dates. Ajoute des corpus via `--index-corpus` (répétable) pour inclure leurs renvois vers le code étudié. Avec `--html`, le rapport s’ouvre hors ligne sur ordinateur ou sur mobile, sans serveur ni JavaScript.

```bash
python lexdiff.py comparer donnees/energie-2026-10-31.jsonl.gz --avant 2025-01-01 --apres 2026-10-31 --json comparaison.json --rapport comparaison.md --html comparaison.html
```

La commande distingue changement de texte, de section, changement d’identifiant sans changement de contenu et appariement incertain. Une disparition peut être un transfert ou une lacune du corpus ; ce n’est pas à elle seule une abrogation. Le rapport compare les deux états, pas toutes les versions intermédiaires.

La simulation applique en mémoire une retouche locale préparée avec `revue.py`. Elle liste les renvois ajoutés ou retirés, et les articles du même code ou des index fournis qui renvoient à la version touchée. Elle ne modifie pas le corpus et ne certifie pas l’équivalence juridique.

```bash
python lexdiff.py simuler donnees/energie-2026-10-31.jsonl.gz --proposition exemples/revue-D142-10.json --json simulation.json --rapport simulation.md
```

Voir [le bilan comparateur et simulation](exemples/bilan-comparateur.md).

Avec `comparer --echeances fichier.json`, signale à part les divergences sourcées sur la fin d’application d’une version encore active dans le corpus. [Exemple reproductible](exemples/bilan-echeances.md).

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

Par défaut, Code de l’énergie : `LEGITEXT000023983208` ; sous-section : `LEGISCTA000031748163`. `--section ''` audite tout le code chargé ; `--index-code CID` ajoute un code à l’index. Reconnaissance explicite des intitulés du Code de l’énergie et du Code pénal pour la commande historique linter.py ; utiliser lexdiff.py pour le catalogue dynamique. Toute autre citation externe reste hors corpus plutôt que d’être rattachée par erreur à un numéro homonyme.

## Interpréter le rapport

- **Résolu** : une seule version applicable à la date d’analyse.
- **Abrogé** : dernière version échue explicitement marquée `ABROGE`, sans version active trouvée dans le corpus. Une simple fin de version ne suffit pas.
- **Hors corpus** : destination non établie dans les données chargées.
- **Ambigu** : plusieurs versions applicables trouvées.
- **Mention à vérifier** : règle pilote pour le comité ; ce n’est pas une analyse générale des organismes.

Les renvois textuels courants, listes et bornes de plages sont reconnus. Une plage ne vaut pas contrôle de chacun des articles intermédiaires. Le prototype ne suit pas encore tous les renvois implicites ou ambigus, les règles transitoires, la jurisprudence, les chaînes d’arrêts et décrets ni les droits européens. Le bilan contient une revue ciblée ; elle ne permet pas de mesurer la précision sur l’ensemble du code.

Données : Direction de l’information légale et administrative (DILA), Licence Ouverte / Etalab 2.0. Les liens officiels permettent de vérifier chaque référence.

### Textes modificateurs dans l’explorateur

L’onglet « Textes modificateurs » analyse les liens directs CREE, MODIFIE et
ABROGE vers des actes identifiés au Journal officiel dans le stock XML LEGI.
Les dates de signature servent à borner le corpus, pas à identifier un acte.
Le rapprochement n’utilise ni les renvois dans le texte, ni la seule date
de prise d’effet. Les grandes réformes écartées du calcul restent distinctes
des textes absents des données.

L’index compact inclus dans le dépôt conserve les identifiants des versions et
les preuves permettant de refaire le calcul. Pour le reconstruire à partir
du stock DILA du 8 novembre 2026 :

```sh
python interface/index_actes.py \
  --corpus donnees/energie-2026-10-31.jsonl.gz \
  --stock Freemium_legi_global_20261108-140000.tar.gz \
  --source https://echanges.dila.gouv.fr/OPENDATA/LEGI/Freemium_legi_global_20261108-140000.tar.gz \
  -o donnees/energie-actes-2026-10-31.json.gz
python interface/construire.py -o LexDiff.html
```

Source : DILA, fonds LEGI, réutilisation sous Licence Ouverte 2.0. Les résultats
sont bornés à l’instantané du 31 octobre 2026, pas à l’état courant du droit.

### Simuler une refonte de plusieurs articles

L’onglet **Actions possibles** montre des variantes de rédaction dans le dossier
chauffage, de la simplification à l’abrogation. Chaque variante part du même
instantané : elles ne s’empilent pas. Si fourni, le tableau comparatif met les
variantes nommées en regard des mêmes cas concrets.
Le simulateur accepte des réécritures et des abrogations. Il valide les identifiants
des versions applicables et les empreintes des textes source, puis relance l’audit
du code entier. Un audit sans alerte ne contrôle ni les arrêtés et autres codes
hors corpus ni les effets juridiques. Les plages de renvois restent limitées à
leurs bornes. Le dossier contient des projets rédigés, pas des réformes
déduites automatiquement des mesures de couplage.

`python interface/construire.py --corpus corpus.jsonl.gz --reformes dossier.json -o LexDiff.html`
affiche un dossier de propositions sur un autre corpus normalisé. Voir
[`exemples/refonte-chauffage.json`](exemples/refonte-chauffage.json) pour le format.

### Produire des propositions sans présélectionner les articles

`python generer.py corpus.jsonl.gz -o propositions.json` parcourt le corpus normalisé
et produit des réécritures multi-articles avec leur bilan de renvois.
`python interface/construire.py --corpus corpus.jsonl.gz --generer -o LexDiff.html`
affiche les résultats. Aucune liste d’articles ni proposition rédigée n’est
nécessaire. Cette première règle factorise des alinéas d’amende identiques dans
le même périmètre et s’abstient si un nouveau renvoi ne se résout pas. Le
contrôle des renvois ne décide pas de l’équivalence juridique.

La démonstration Code de la route s’appuie sur les articles XML du stock LEGI
du 8 novembre 2026, reconstruits au 31 octobre 2026. Pour un autre code,
`python corpus_natif.py ARCHIVE --code CID --titre TITRE --source URL_DILA --date AAAA-MM-JJ -o corpus.jsonl.gz`
convertit les articles sélectionnés par CID sans choisir de chapitre.

Le même lancement `--generer` propose aussi des **règles liées** : le moteur
cherche dans tout le corpus des renvois explicites entre un article, des
exceptions et des sanctions. Pour chaque bloc affiché, il compile deux
simulations indépendantes. La première rapproche une exception entièrement
dédiée si ses renvois le permettent, ou rend les dépendances visibles sans
déplacer de règle. La seconde retire l’article de départ et les articles
annexes strictement dédiés ; elle conserve les dispositions mixtes et affiche
les renvois qui nécessitent encore un travail de coordination. Les références
par plages ne servent pas à attribuer un rôle à tous leurs articles. Les
résultats nécessitent une validation juridique, y compris sans alerte.

### Reproduire le test Code du travail

La [démo Travail](https://polku.github.io/LexDiff/travail/#actions) exécute
les mêmes générateurs sur le corpus complet normalisé, sans proposition
rédigée ni sélection de chapitre. Le stock, les empreintes, le périmètre et
les compteurs sont dans [le manifeste daté](donnees/travail-manifeste.json).
Les conventions collectives, accords, décisions et sources hors code ne sont
pas inclus dans l’analyse d’impact.

Sur le stock LEGI complet indiqué au manifeste :

```sh
STOCK=Freemium_legi_global_20261108-140000.tar.gz
SOURCE=https://echanges.dila.gouv.fr/OPENDATA/LEGI/$STOCK
python corpus_natif.py "$STOCK" --code LEGITEXT000006072050 \
  --titre "Code du travail" --source "$SOURCE" --date 2026-10-31 -o travail.jsonl.gz
python interface/index_actes.py --corpus travail.jsonl.gz --stock "$STOCK" \
  --source "$SOURCE" -o travail-actes.json.gz
python interface/construire.py --corpus travail.jsonl.gz --index-actes travail-actes.json.gz \
  --comparer-depuis 2025-01-01 --generer --compact -o travail.html
```

L’option générale `--compact` compresse les données dans le HTML autonome,
sans CDN ni requête de données au chargement ; elle requiert un navigateur
prenant en charge la décompression gzip intégrée.

### Atelier de simplification par sujet

Les exports `--generer` proposent deux entrées dans **Actions possibles** :
une recherche thématique ou par article, et des pistes calculées sur tout
le code, justifiées par les renvois ou des formulations répétées. La lecture
est extractive et sourcée. La recherche emploie les mots du texte et du plan,
quelques variantes lexicales et un saut dans les renvois explicites ; elle
n’interprète pas librement les textes comme le ferait un juriste.

Conserver les effets affiche les réécritures déjà étayées par les analyses.
Changer les effets part d’une hypothèse et de garanties à préserver. Les
modifications restent choisies par l’utilisateur. Le navigateur peut signaler
les renvois entrants vers les articles retirés et suggérer de relire les
dispositions exclusivement dédiées, sans les retirer à la place du lecteur.

**Découvrir des sujets** part du plan du code : chaque fiche rassemble les
dispositions d’un chapitre, rapproche ses parties législative et réglementaire
lorsqu’elles partagent le même périmètre, et sépare les dispositions reliées par
renvoi hors de ce périmètre. La fiche cartographie les branches, les rôles,
les intervenants et les conditions repérés. Le classement est décroissant par nombre d’articles du périmètre ; la diversité du
régime départage les sujets de même taille. Le classement ne déduit pas
la simplicité, la redondance ou l’inutilité d’une règle.

### Pistes de simplification par IA

Sur GitHub Pages, les pistes sont préparées avant publication puis intégrées au dossier ;
le navigateur ne contacte pas de modèle et n’a besoin d’aucune clé. Le site distingue les
pistes d’une reformulation automatique et indique leurs effets et sources. Un contrôle de
références ne certifie pas l’équivalence juridique.

Pour préparer d’autres dossiers avec un serveur local compatible Chat Completions
(par défaut `127.0.0.1:1234`), utiliser un export produit avec `--generer` :

```sh
python pistes_ia.py dossier.html ID_DU_SUJET "Focus à étudier" --model MODELE_LOCAL -o pistes.json
python interface/construire.py --generer --corpus corpus.jsonl.gz --pistes-ia pistes.json -o dossier.html
```

Le modèle reçoit le texte des dispositions disponibles dans son dossier borné.
Les citations sont contrôlées contre les versions actives du corpus et le dossier transmis.
Relire la piste et son éventuel brouillon avant publication.
