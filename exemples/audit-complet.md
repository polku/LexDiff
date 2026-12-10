# Audit du Code de l’énergie

**Instantané du 2026-10-31 · Date d’analyse : 2026-10-31**

Corpus : 3 226 articles applicables parmi 6 239 versions du [jeu AgentPublic](https://huggingface.co/datasets/AgentPublic/legi/resolve/459f3ac771d168feb48ef6a3e329fb284475d147/data/legi-latest/legi_code_de_l_energie/legi_code_de_l_energie_part_0.parquet).

Texte DILA retravaillé et vectorisé par AgentPublic. Les fragments restent séparés : ils peuvent se chevaucher. Ce n’est ni le stock XML intégral à jour, ni une validation juridique.

## Contrôles déterministes

- 5673 résolus
- 1363 non résolus dans le corpus
- 106 vers une cible marquée abrogée
- 2 mentions à vérifier
- 1 ambigus
- 4707 liens uniques dans le graphe ; 163 paires de renvois réciproques.
- Un renvoi non résolu n’est pas présumé cassé. Un renvoi réciproque peut être intentionnel.

### Exemples à vérifier

- [D142-10](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031747799) → L631-2 : **abrogé**. …d'apprécier le respect des dispositions des articles L. 631-1 et L. 631-2, le ministre chargé de la mer peut demander aux personnes…
- [D321-30](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048427556) → L143-6-1 : **abrogé**. …restreinte ou suspendue en application de l'article L. 143-6-1 du code de l'énergie ; 3° Les consommateurs finals contribuant au service de défense…
- [D321-33](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046714430) → D321-32 : **abrogé**. L'application des articles D. 321-25 à D. 321-32 est limitée à la France métropolitaine continentale. Pour les…
- [D321-33](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046714430) → D321-32 : **abrogé**. …l'article D. 321-30, les dispositions des articles D. 321-25 à D. 321-32 prévalent sur les prescriptions contenues dans les arrêtés…
- [D342-23](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000049948051) → D321-20-5 : **abrogé**. …du schéma dans les conditions prévues aux articles D. 321-20-1 à D. 321-20-5. La suspension du délai ne remet pas en cause l'entrée en file…
- [D342-4-13](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000045302536) → L342-7-1 : **abrogé**. …de production en mer, en application l'article L. 342-7-1, est déterminé selon les modalités et conditions fixées aux II…
- [D342-4-14](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046322888) → L342-3-1 : **abrogé**. …mentionné au premier alinéa de l'article L. 342-3-1 dans les cas suivants : 1° Nécessité d'entreprendre des travaux…
- [D342-4-15](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046322890) → L342-3-1 : **abrogé**. …conditions fixées au premier alinéa de l'article L. 342-3-1, les indemnités dues au propriétaire ou au syndicat des…
- [D342-4-15](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046322890) → L342-3-1 : **abrogé**. …celui mentionné au premier alinéa de l'article L. 342-3-1 et celui précisé dans la convention de raccordement, à…
- [D361-7-21](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000054128934) → D321-20-5 : **abrogé**. …Les mots : “dans les conditions prévues aux articles D. 321-20-1 à D. 321-20-5” sont supprimés.
- [D433-26](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031749387) → L433-17 : **abrogé**. …les mesures prévues au premier alinéa de l'article L. 433-17 est le ministre chargé de l'énergie.
- [D522-5](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031749799) → L522-1 : **abrogé**. …des réserves en énergie mentionnées à l'article L. 522-1 et au dernier alinéa de l'article L. 522-2 sont fixées dans les…
- [D522-5](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031749799) → L522-2 : **abrogé**. …L. 522-1 et au dernier alinéa de l'article L. 522-2 sont fixées dans les conditions mentionnées à l'article R.…
- [L121-4](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031068970) → L121-31 : **abrogé**. …réparties dans les conditions prévues aux articles L. 121-9 à L. 121-31. Les missions imparties par le présent article aux…
- [L135-12](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000051560445) → L134-31 : **ambigu**. …sans préjudice des droits prévus à l'article L. 134-31 du présent code.

## Répétitions textuelles et candidats sémantiques

Même formulation ≠ même périmètre. Une similarité élevée n’établit ni contradiction, ni redondance. Comparer acteurs, champ, dates, conditions, exceptions et sanctions avant de proposer un diff.

Répétitions exactes : 94 paires (articles à un seul fragment, texte ≥ 60 caractères).

- [L111-79](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985450) ↔ [L111-90](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985486) · égalité textuelle 1.000 · formulation très proche.
- [L111-79](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985450) ↔ [L111-96](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985502) · égalité textuelle 1.000 · formulation très proche.
- [L111-79](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985450) ↔ [L111-110](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985535) · égalité textuelle 1.000 · formulation très proche.
- [L111-90](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985486) ↔ [L111-96](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985502) · égalité textuelle 1.000 · formulation très proche.
- [L111-90](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985486) ↔ [L111-110](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985535) · égalité textuelle 1.000 · formulation très proche.
- [L111-96](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985502) ↔ [L111-110](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985535) · égalité textuelle 1.000 · formulation très proche.
- [L134-32](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985820) ↔ [L142-34](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023986053) · égalité textuelle 1.000 · formulation très proche.
- [L134-32](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985820) ↔ [L222-4](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023986240) · égalité textuelle 1.000 · formulation très proche.
- [L134-32](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985820) ↔ [L825-10](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043154185) · égalité textuelle 1.000 · formulation très proche.
- [L134-32](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985820) ↔ [L446-50](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043966888) · égalité textuelle 1.000 · formulation très proche.
- [L142-34](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023986053) ↔ [L222-4](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023986240) · égalité textuelle 1.000 · formulation très proche.
- [L142-34](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023986053) ↔ [L825-10](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043154185) · égalité textuelle 1.000 · formulation très proche.
- [R111-19-14](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031925866) ↔ [R111-19-26](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000032613975) · BGE-M3 / cosinus 0.997 · formulation très proche.
- [R446-12-51](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141729) ↔ [R446-12-56](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141741) · BGE-M3 / cosinus 0.997 · formulation très proche.
- [R111-19-4](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031925844) ↔ [R111-19-18](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000032613849) · BGE-M3 / cosinus 0.996 · formulation très proche.
- [R446-12-50](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141727) ↔ [R446-12-55](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141739) · BGE-M3 / cosinus 0.995 · formulation très proche.
- [R446-12-32](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141687) ↔ [R446-12-46](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141717) · BGE-M3 / cosinus 0.993 · formulation très proche.
- [L111-90](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985486) ↔ [L111-96](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985502) · BGE-M3 / cosinus 0.992 · formulation très proche.
- [R446-12-26](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141675) ↔ [R446-50](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044158455) · BGE-M3 / cosinus 0.992 · formulation très proche.
- [R111-19-5](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031925846) ↔ [R111-19-19](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000032613865) · BGE-M3 / cosinus 0.992 · formulation très proche.
- [R446-12-31](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141685) ↔ [R446-12-45](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141715) · BGE-M3 / cosinus 0.992 · formulation très proche.
- [R446-12-10](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141437) ↔ [R446-12-28](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141679) · BGE-M3 / cosinus 0.991 · formulation très proche.
- [R446-12-28](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141679) ↔ [R446-12-42](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141709) · BGE-M3 / cosinus 0.991 · formulation très proche.
- [R446-12-23](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141669) ↔ [R446-47](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044158449) · BGE-M3 / cosinus 0.990 · formulation très proche.
- [R446-12-22](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044141667) ↔ [R446-46](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044158447) · BGE-M3 / cosinus 0.990 · formulation très proche.
- [R314-27](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000033622614) ↔ [R314-30](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000033622640) · BGE-M3 / cosinus 0.990 · formulation très proche.
- [L111-96](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985502) ↔ [L111-110](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023985535) · BGE-M3 / cosinus 0.990 · formulation très proche.

## Placement dans le code : pistes de relecture

Distance relative aux autres articles du même groupe. Un sujet rare, une définition ou une exception peut être parfaitement à sa place.

- [R446-98](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000045655362) · écart au voisinage de section : 0.344
- [R641-16](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031749893) · écart au voisinage de section : 0.340
- [D448-1](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000049351728) · écart au voisinage de section : 0.318
- [R314-105](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044894070) · écart au voisinage de section : 0.294
- [D461-3](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031749587) · écart au voisinage de section : 0.283
- [R151-1](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000032614605) · écart au voisinage de section : 0.276
- [L452-4](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000023987123) · écart au voisinage de section : 0.276
- [D641-12](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031749885) · écart au voisinage de section : 0.264

Le JSON contient les alertes, le graphe et les candidats complets pour cette exécution.
