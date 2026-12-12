# Regrouper les articles qui changent ensemble

Première transposition de l’analyse de couplage de [Code Maat](https://github.com/adamtornhill/code-maat#mining-logical-coupling) : la commande `couplage` compte des **actes modificateurs distincts**, dont l’identifiant JORF figure dans le XML LEGI. Elle ne confond pas deux actes qui ont la même date. Pour chaque paire, le rapport donne les actes communs et les preuves les reliant aux versions observées.

## Un groupe réel, dans un extrait

Sur les **28 versions** de l’extrait natif fourni dans le dépôt, **13 actes retenus**, **5 liens** et **1 groupe**. Chaque cellule compare le nombre d’actes communs au nombre d’actes ayant touché l’un ou l’autre article, dans cet extrait uniquement.

| Code de l’énergie | L. 134-25 | L. 134-26 | L. 134-29 |
|---|---:|---:|---:|
| L. 134-25 | · | 5/10 | 5/10 |
| L. 134-26 | 5/10 | · | 4/8 |
| L. 134-29 | 5/10 | 4/8 | · |

La [loi du 15 avril 2013](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000027310001) figure parmi les actes communs. Elle intervient sur la procédure de sanction de la Commission de régulation de l’énergie, ce qui donne une piste pour expliquer le groupe. L. 134-28 a des liens avec certains membres, mais pas avec chacun au seuil choisi : il reste visible hors groupe, au lieu de créer un groupe par simple proximité indirecte. Cet extrait ne permet pas de déduire le nombre total de modifications du code.

## Méthode et limites

- Le regroupement est une **vue de lecture**, pas une proposition de fusion. Vérifier ce qui est unifié, ce qui distingue des destinataires ou régimes, et ce qui doit rester séparé dans la loi et le règlement.
- Un acte est compté une fois par numéro dans un code. Les créations, modifications et abrogations explicites sont prises en compte quand leur lien source identifie un acte au JORF. Les renvois et les simples concordances ne comptent pas. Les renumérotations ne sont pas suivies : le numéro n’est pas un identifiant juridique permanent.
- Paramètres initiaux : deux actes partagés, part commune d’au moins 30 %, et exclusion des actes touchant plus de 30 articles **observés dans les archives chargées**. Une loi omnibus peut rester sous le plafond dans un extrait incomplet. Les liens ne prouvent ni causalité, ni anomalie.
- La période facultative filtre sur la date de signature portée par le lien LEGI, pas sur l’entrée en vigueur. Plusieurs actes peuvent entrer en vigueur ensemble, et un acte peut avoir plusieurs dates d’application.

## Reproduire

    python lexdiff.py couplage exemples/legi-delta-natif-extrait.tar.gz \
      --code LEGITEXT000023983208 \
      --json couplage.json --rapport couplage.md --html couplage.html

Le rapport HTML affiche une matrice par groupe, avec les liens vers les actes, sans serveur ni JavaScript. Fournir le stock LEGI puis ses différentiels dans l’ordre pour dépasser le pilote. Répéter `--code` pour voir les interactions entre plusieurs codes.

## Réutiliser Git directement

Le second prototype génère **un vrai dépôt Git local**, distinct du dépôt de l’application. Chaque article numéroté a un fichier Markdown par code. Le premier commit est un état initial ; les suivants correspondent aux dates où l’état change dans les données fournies. Cela n’attribue pas artificiellement un commit à une loi : les actes modificateurs restent consultables séparément dans le rapport de couplage.

    python lexdiff.py export-git donnees/energie-2026-10-31.jsonl.gz ./energie-git \
      --depuis 2026-08-15 --jusqua 2026-10-31
    git -C energie-git log -- LEGITEXT000023983208/article-L143-6-1.md
    git -C energie-git diff HEAD^ HEAD --stat

Sur ce test réel, l’export produit **10 commits**. Le journal de L. 143-6-1 montre l’état initial du 15 août puis la disparition du fichier le 16 août dans l’export. Le projet n’écrit ni dans les archives légales ni dans un dépôt Git existant. Les textes en plusieurs fragments restent signalés comme tels ; Git ne remplace pas la vérification des versions Légifrance.

[Archéo-Lex](https://github.com/Legilibre/Archeo-Lex) a déjà démontré l’intérêt de Git pour parcourir les états du droit. L’export LexDiff optimise le format pour l’analyse par fichiers ; sa matrice de couplage utilise les véritables identifiants d’actes du XML, plutôt que d’assimiler les commits de consolidation à des actes distincts.

Pour alimenter [le mode `git2` de Code Maat](https://github.com/adamtornhill/code-maat#generate-a-git-log-file-using-the-following-command), exclure le commit initial : l’import complet ne doit pas compter comme un changement partagé.

    first=$(git -C energie-git rev-list --max-parents=0 HEAD)
    git -C energie-git log "$first..HEAD" --numstat --date=short \
      --pretty=format:'--%h--%ad--%aN' --no-renames -- 'LEGITEXT*/article-*.md' > energie.log

Ce journal décrit des changements qui prennent effet ensemble, tandis que `couplage` décrit des articles touchés par les mêmes actes. Les deux questions peuvent donner des résultats différents. La production du journal a été vérifiée ; Code Maat n’a pas été exécuté.
