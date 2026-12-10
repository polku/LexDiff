# Code de l’énergie : ce que le linter a trouvé

**Périmètre.** 3 226 articles applicables au 31 octobre 2026 dans un [export daté, issu de LEGI](https://huggingface.co/datasets/AgentPublic/legi/tree/459f3ac771d168feb48ef6a3e329fb284475d147/data/legi-latest/legi_code_de_l_energie), parmi 6 239 versions. L’outil a produit 4 707 liens uniques entre versions actives, 94 paires de répétitions exactes et 200 rapprochements sémantiques. Les 106 occurrences signalées vers une cible marquée abrogée ne sont pas 106 erreurs vérifiées : plusieurs renvois peuvent viser le même article et le contexte peut justifier une référence historique. Les 1 363 occurrences non résolues incluent des textes hors périmètre.

## Un correctif simple à instruire

**D. 142-10 cite encore L. 631-2, abrogé en 2015.** L’[article 60 de la loi de 2015](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000031044385) a, dans la même réforme, réécrit L. 631-1 et abrogé [L. 631-2](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023987314/2025-07-15). L’[article réglementaire D. 142-10](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031747799/2026-11-10) renvoie encore aux deux. Le diff proposé retire le renvoi abrogé et garde la référence à L. 631-1. Il ne supprime pas le pouvoir de demander des documents. C’est une proposition de nettoyage à faire valider, notamment pour le régime transitoire et la portée du nouveau L. 631-1.

```diff
- des dispositions des articles L. 631-1 et L. 631-2
+ des dispositions de l’article L. 631-1
```

## Les cas qui font la différence

| Cas | Relecture | Décision proposée |
|---|---|---|
| [D. 321-30](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048427556/2026-10-08) → [L. 143-6-1](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047922096/2026-06-12) | Le renvoi figure dans une exemption, et la cible a été abrogée à compter du 16 août 2026. | Vérifier les effets transitoires avant de toucher à l’exemption. Pas de diff automatique. |
| [R. 111-19-14 et R. 111-19-26](https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000031747291/2026-10-26/) | Texte identique sur le règlement intérieur, mais un comité pour les zones interconnectées au réseau continental et un comité corse. | Ne supprimer aucun des deux sur le seul critère de similarité. |
| [R. 446-12-51](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141729/2026-11-10) et [R. 446-12-56](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141741) | Même texte sur les indemnités de résiliation, pour deux procédures de sélection distinctes : appel à projets et appel d’offres. | Une disposition commune est envisageable ; comparer d’abord les renvois et préserver l’application aux deux procédures. |
| [R. 446-98](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000045655362/2026-11-10) | Premier candidat « placement à vérifier », mais la disposition traite de la gestion du registre des certificats de biogaz : elle est cohérente avec sa section. | Écarter la piste. La distance sémantique ne suffit pas à conclure au hors-sujet. |
| [R. 241-28 et R. 241-29](https://www.legifrance.gouv.fr/codes/id/LEGISCTA000031748163/) | Les deux articles mentionnent le comité. Leur texte n’établit pas à lui seul son activité actuelle. | Conserver comme piste documentaire, pas comme abrogation ou contradiction. |

Cette relecture ciblée vérifie deux renvois abrogés, deux répétitions de périmètres différents, un faux positif de placement et une mention institutionnelle récurrente. Elle ne donne pas une mesure de précision ou de rappel du linter à l’échelle du code.

## Utilisation

Le rapport brut contient les occurrences et les candidats ; le JSON fournit aussi les arêtes du graphe. Le fichier `revue-D142-10.json` permet de reproduire le diff ci-dessus. La revue peut aussi être lancée dans LM Studio depuis la commande documentée dans le README. Les embeddings ont été exploités sur le corpus complet ; le branchement LM Studio a été testé avec des réponses simulées, pas avec un serveur ou un modèle réel. Aucune réécriture consolidée n’est présentée comme juridiquement validée.
