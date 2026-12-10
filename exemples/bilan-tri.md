# Tri de revue : résultats et garde-fous

La commande `lexdiff.py trier` explique pourquoi une paire mérite une lecture et donne les liens vers **les versions comparées**, pas vers une version courante supposée. Elle ne pose aucun diagnostic juridique.

| Export au 31 octobre 2026 | Articles applicables | Pistes | Classement |
|---|---:|---:|---|
| Code de l’énergie, sans modèle | 3 226 | 94 | 94 périmètres à comparer |
| Code de l’énergie, avec le cache BGE-M3 du dépôt | 3 226 | 240 | 214 périmètres, 26 proximités à relire |
| Code civil, sans modèle | 2 899 | 1 | 1 périmètre à comparer |

Ces volumes décrivent les exports épinglés utilisés dans [la validation multi-code](validation-multicode.md). La sortie n’est pas une mesure de la fréquence des problèmes dans la loi.

## Trois cas réels

- **Même formulation, territoires différents.** [D. 311-27-10](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000032614020) et [D. 361-7-24](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000054128840) ont un texte identique dans l’export, mais des sections distinctes : Corse d’un côté, Guadeloupe, Guyane, Martinique et La Réunion de l’autre. Le tri privilégie la vérification du périmètre plutôt que la piste de répétition.
- **Montants différents, passages non alignés.** [R. 323-49](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053500412) et [R. 323-50](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053500445) contiennent notamment les valeurs « 1 euro » et « 0,75 euros ». Le cache sémantique fait remonter la paire. Le tri montre ces valeurs sans les déclarer comparables : les dispositions ne décrivent pas la même occupation du domaine public.
- **Même formulation, objets différents.** Dans le Code civil, [2372-2](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044071530) et [2488-2](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044072371) reprennent une même formulation sur la fiducie, dans deux sous-titres distincts : sûretés sur les meubles, puis sûretés sur les immeubles.

## Règles de tri

- Seuls les articles applicables à la date demandée entrent dans la file. Un texte en plusieurs fragments n’est pas recollé pour prouver une égalité.
- L’alignement chiffré exige une même formulation (article entier ou clause) et les mêmes unités. Sans contexte global identique, la piste ne reçoit pas une priorité haute. Des exceptions ou périmètres distincts peuvent justifier les écarts.
- Les quantités non alignées sont signalées uniquement pour des paires déjà trouvées par similarité. La présence d’une même unité ne signifie pas que les chiffres décrivent la même situation.
- Les groupes de plus de 40 articles ne sont pas développés paire par paire ; le rapport indique les groupes laissés de côté. Le modèle ou le cache est facultatif. Ce tri ne détecte pas, entre autres, les contradictions qui exigent un raisonnement juridique ou des textes externes.

Les tests positifs sur les écarts alignés utilisent des exemples synthétiques. Aucun écart aligné n’a été observé sur les deux exports ci-dessus ; les exemples réels vérifient surtout la distinction entre égalité, proximité et périmètre.

## Reproduire

Utiliser [les commandes Énergie du README](../README.md#trier-les-pistes-de-revue). Pour le Code civil, reprendre [la normalisation déjà documentée](bilan-comparateur.md#reproduire), puis lancer :

```bash
python lexdiff.py trier civil.jsonl.gz --date 2026-10-31 --json revue-civil.json --rapport revue-civil.md
```
