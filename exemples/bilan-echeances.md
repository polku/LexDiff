# Une source peut avoir expiré en même temps que sa cible

Dans l’export épinglé au 31 octobre 2026, les articles R. 143-4 à R. 143-10 du Code de l’énergie restent marqués en vigueur. Pourtant, [le décret 2023-1418, article 3](https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000048857274/2024-01-01) abroge la section à la date prévue à [l’article 26 III de la loi du 16 août 2022](https://www.legifrance.gouv.fr/loda/id/JORFTEXT000046186723/2026-08-29). La [version historique de L. 143-6-1](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047922096/2026-06-12) donne le 16 août 2026 comme borne de fin. La [vue datée de R. 143-5](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048858454/2026-08-19) affiche le statut et rappelle l’échéance dans une note.

Comparaison du 15 au 19 août 2026, avec les échéances documentées :

| Source du renvoi à L. 143-6-1 | Résultat |
|---|---|
| R. 143-5 | Cible abrogée, mais divergence sur la date d’application de la source. À vérifier séparément. |
| [D. 321-30](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048427556) | Hors de la section abrogée. Le renvoi reste dans la liste ordinaire des renvois à relire. |

LexDiff ne modifie ni les données du corpus, ni les statuts calculés à partir de ces données. La liste additionnelle montre la date, le statut importé et les pièces de preuve. Elle ne s’étend pas aux autres versions ni aux articles qui partagent le même numéro dans un autre code.

    python lexdiff.py comparer donnees/energie-2026-10-31.jsonl.gz \
      --avant 2026-08-15 --apres 2026-08-19 \
      --echeances exemples/echeances-energie.json \
      --json echeances.json --rapport echeances.md --html echeances.html

L’option attend une liste de notices : identifiant du code, liste d’identifiants de versions, date ISO, motif et liens HTTPS. L’utilisateur qui prépare cette liste doit vérifier les sources. Sans fichier annoté, le comparateur conserve son comportement antérieur.
