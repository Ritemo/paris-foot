# Combinés Foot

Appli (PWA) qui propose 2 à 3 combinés football par jour de match, avec la chance estimée de chaque combiné, son coût (marge des bookmakers), une note sur 10 (compteur), une mise conseillée de 1 à 5 € et le suivi juste/faux.

- **Championnats** : Ligue 1, Premier League, Liga, Serie A, Bundesliga, Ligue des champions, Ligue Europa, et Ligue des champions (probabilités des bookmakers seules, pas d'historique football-data)
- **Cotes** : 1N2 Unibet France, nombre de buts PMU (à vérifier sur Unibet), handicap estimé (à saisir dans l'appli)
- **Robot** : GitHub Actions toutes les heures, de 6 h à minuit environ (résultats, gratuit) ; les cotes (payantes en crédits) seulement au premier passage après 7 h 30 et après 16 h 30, heure de Paris ; ou à la demande avec le bouton ↻ de l'appli
- **Crédits The Odds API** : environ 10 par passage les jours de match, 0 les jours sans match. Le robot passe automatiquement en mode économe sous 40 crédits restants, et ne fait plus d'appel payant sous 12.

## Installation (une seule fois)

1. **Créer le dépôt** sur GitHub : nom `paris-foot`, **public** (GitHub Pages gratuit).
2. **Envoyer les fichiers** : sur la page du dépôt, *Add file > Upload files*, glisser tout le contenu du dossier (y compris le dossier `.github`), puis *Commit changes*.
3. **Ajouter la clé API** : *Settings > Secrets and variables > Actions > New repository secret*, nom `ODDS_API_KEY`, valeur = ta clé The Odds API.
4. **Activer les pages** : *Settings > Pages*, Source *Deploy from a branch*, branche `main`, dossier `/docs`.
5. **Premier passage du robot** : onglet *Actions > Robot > Run workflow*. Au bout de 2 à 3 minutes, l'appli est à l'adresse `https://<ton-compte>.github.io/paris-foot/`.

## Bouton ↻ (actualiser depuis l'appli)

1. Sur GitHub : *Settings (de ton compte) > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token*.
2. *Repository access* : seulement `paris-foot`. *Permissions > Actions* : **Read and write**. Rien d'autre.
3. Copier le jeton dans l'onglet **Réglages** de l'appli. Il reste stocké sur ton téléphone uniquement.

Chaque actualisation manuelle coûte environ 10 crédits les jours de match.

## APK Android

Comme pour l'appli hand : coller l'adresse de l'appli sur pwabuilder.com, puis *Package for stores > Android*.

## Fonctionnement

- Le modèle (Poisson pondéré, buts et tirs cadrés, données football-data.co.uk) est mélangé avec les probabilités des bookmakers. Le poids du modèle (20 % au départ) est **réappris à chaque passage** sur tous les matchs terminés (voir « Amélioration continue »).
- Les combinés du jour J restent provisoires la veille, puis sont **figés au premier passage du jour J** pour que le bilan soit honnête.
- Résultats : football-data.co.uk en priorité, sinon l'API (2 crédits) si assez de crédits restent.
- Tes paris joués, tes cotes corrigées et ton budget sont enregistrés sur ton téléphone.
- **Jauge de jeu** (en haut de l'appli) : elle répond à deux questions. 1) Est-ce que tu rejoues tes gains (à droite, vert) ou est-ce que tu entames ton apport de départ de 30 € (à gauche : orange jusqu'au tiers, puis rouge) ? Le calcul : gains nets des paris terminés moins les mises en cours. 2) Est-ce que tu flambes ? Sur 7 jours : mise moyenne au-delà de 6 % de la bankroll, plus de 15 % de la bankroll en jeu ou plus de 2 tickets par jour donnent un rythme soutenu ; au-delà de 10 %, 25 % ou 4 tickets par jour, « tu flambes ». Le titre prend le pire des deux. À la mise, l'appli prévient si le ticket dépasse 10 % de la bankroll ou ferait perdre tout l'apport.

### NBA et tennis

- **NBA** : chances calculées à partir des cotes DraftKings publiées par ESPN (gratuit, marge retirée). Cote Unibet du vainqueur : la vraie (The Odds API, 1 crédit par jour). Handicap et total de points : cote Unibet **estimée** (marge habituelle d'unibet.fr, environ 12 %, répartie davantage sur l'outsider comme le fait le bookmaker).
- **Tennis** : tournois ATP et WTA en cours (2 au maximum), vainqueur du match via The Odds API (1 crédit par tournoi et par jour). Vraie cote Unibet quand elle existe, sinon estimée.
- Un seul relevé payant par jour pour ces sports ; les autres passages reprennent les mêmes matchs. Résultats et direct : ESPN.
- Les tickets proposés par le robot sont d'un seul sport. Interrupteur « Multisport » en haut des tickets : l'appli ajoute alors le meilleur ticket multisport du jour (calculé par le robot). Tu peux aussi mélanger toi-même en composant ton combiné dans l'onglet Matchs.
- Les cotes estimées (*) sont à vérifier sur Unibet : l'appli te les demande quand tu joues.
- Pari oublié ou fait hors de l'appli : onglet En cours, « + Ajouter un pari fait sur Unibet » (texte, cote totale, mise, résultat). Il compte dans le bilan et la bankroll ; tu indiques toi-même s'il est gagné ou perdu.
- Bouton « Unibet ↗ » sur chaque match dont la page Unibet est connue (adresse fournie par The Odds API, sans crédit en plus) : ouvre le match dans l'appli Unibet. Pas de ticket pré-rempli : Unibet ne le permet pas.
- À note égale, les tickets dont toutes les cotes viennent d'Unibet passent devant (moins de cotes à vérifier).
- Pas de récupération directe chez Unibet (conditions d'utilisation).

## Amélioration continue (onglet Modèle)

- Chaque match des championnats suivis est noté dans `docs/data/learning.json` avec trois jeux de probabilités : modèle maison seul, bookmakers, et ce que le robot a annoncé.
- Une fois le score connu, le robot réapprend le poids du modèle maison (ramené vers 20 % tant que les données sont peu nombreuses, plafonné à 60 %) et, seulement si un type de pari est mal estimé au-delà de 2 écarts-types, une correction prudente et plafonnée pour ce type.
- Il apprend sur des centaines de matchs, jamais sur les seuls tickets joués (trop peu nombreux : du bruit).
- Au premier passage, il rejoue les 13 derniers mois semaine par semaine pour démarrer avec des mesures (cotes moyennes des bookmakers publiées par football-data) ; les matchs suivants utilisent les vraies cotes du jour.
- L'onglet **Modèle** de l'appli affiche les leçons, qui voit le plus juste (robot, bookmakers, modèle seul), la calibration, les écarts par type de pari avec la marge du hasard, et l'évolution mois par mois (`docs/data/model.json`). En tête : une conclusion « en une phrase » et le résumé « En bref ». Le « score de Brier » y est appelé « erreur de prévision » : plus il est bas, mieux c'est.
- **Valeur de clôture** (onglet Bilan) : 25 minutes avant chaque match, le robot relève la chance de la sélection au dernier moment (1N2 foot et vainqueur NBA via ESPN, gratuit ; OddsPapi seulement en secours, au plus 200 requêtes par mois) dans `docs/data/closing.json`. Si les sélections jouées gagnent en probabilité avant le coup d'envoi, on prend en général de bons prix : c'est le meilleur signal disponible sur peu de tickets. Pour les matchs déjà joués, le robot rattrape une fois par jour (après midi) les cotes de clôture publiées par football-data (1N2, double chance, plus/moins de 2,5 buts, 5 championnats) et ESPN (vainqueur NBA) ; pas de rattrapage pour la Ligue des champions, la Ligue Europa, le tennis, les handicaps ni les autres lignes de buts. Verdict à partir de 20 sélections ; le conseil « Quand jouer ? » du Modèle apparaît à partir de 10 sélections mesurées.
- La folie (grosse cote pour le fun) n'est proposée qu'une fois par semaine, le samedi, et reste comptée à part dans le bilan du robot.

Rappel du backtest : aucune stratégie testée ne bat durablement les bookmakers. Les combinés de 2 favoris sont simplement les moins coûteux. Joue pour le plaisir et dans ton budget.

## Tests

Avant chaque publication : `./tools/check.sh` (numéro de version automatique, syntaxe, tests du robot et test de l'appli dans Chromium, sans réseau ni crédit).
Les mêmes tests tournent sur GitHub à chaque modification de l'appli ou du robot, avec une notification ntfy en cas d'échec.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `robot/run.py` | Le robot : cotes, combinés du jour, résultats, historique et bilan. |
| `robot/model.py` | Modèle de Poisson pondéré (scores probables). |
| `robot/learn.py` | Amélioration continue : journal des prédictions, réapprentissage, métriques de l'onglet Modèle. |
| `robot/teams.py` | Correspondance des noms d'équipes entre The Odds API et football-data. |
| `docs/` | L'appli (servie par GitHub Pages) : `index.html`, `app.js`, `compose.js`, `live.js`, `model.js` (onglet Modèle), `style.css`, `sw.js`. |
| `docs/data/` | Données écrites par le robot : `today.json` (combinés du jour), `history.json` (bilan), `meta.json` (crédits restants, derniers passages), `odds_cache.json`, `learning.json` (journal des prédictions), `model.json` (mesures de l'onglet Modèle). |
| `tools/check.sh` | Vérification complète avant publication. |
| `tools/bump_version.py` | Change le numéro de version pour que les téléphones prennent la nouvelle appli. |
| `.github/workflows/robot.yml` | Horaires du robot. |
| `.github/workflows/tests.yml` | Tests à chaque modification de l'appli ou du robot. |

## Réglages GitHub

| Nom | Où | Valeur |
|---|---|---|
| `ODDS_API_KEY` | *Settings > Secrets and variables > Actions* | Clé The Odds API. |
| Pages | *Settings > Pages* | Branche `main`, dossier `/docs`. |
| Jeton du bouton ↻ | Dans l'appli, onglet Réglages | Jeton GitHub « fine-grained », accès `paris-foot` seulement, *Actions : Read and write*. |

Notifications d'échec des tests : sujet ntfy `combines-foot-ritemo-7k3q9x`.

## Modifier l'appli

1. Modifier les fichiers de `docs/` (ou `robot/`).
2. Lancer `./tools/check.sh` (numéro de version, syntaxe, tests sans réseau ni crédit).
3. Déposer les fichiers. Les tests repassent sur GitHub ; en cas d'échec, une notification part sur ntfy.

## Dépannage

| Symptôme | Où regarder |
|---|---|
| Pas de combinés du jour | *Actions > Robot > dernier passage*. Vérifier aussi `docs/data/meta.json` : `credits_remaining` sous 12 = plus d'appel payant jusqu'au renouvellement mensuel des crédits. |
| Le bouton ↻ ne fait plus rien | Le jeton GitHub a expiré (les jetons « fine-grained » ont une date de fin) : en générer un nouveau et le recoller dans Réglages. |
| Erreur 401 dans les logs du robot | Clé The Odds API invalide ou changée : mettre à jour le secret `ODDS_API_KEY`. |
| Une équipe n'est pas reconnue | Ajouter la correspondance de nom dans `robot/teams.py`. |
| Résultats manquants | football-data.co.uk publie parfois avec un jour de retard ; le robot réessaie à chaque passage. |
| Le téléphone garde une ancienne version | Fermer et rouvrir l'appli ; si besoin, vérifier que `tools/bump_version.py` a bien été lancé avant la publication. |

Note sur 10 (compteur, depuis le 26/11) : chaque ticket a un petit compteur à 10 crans, du rouge (0) au vert (10). Le score du ticket = poids du prix x prix + reste x ton style (prix : marge par sélection, 8,5 % ou moins = plein, 12 % = zéro ; style : cote proche de la cote visée par le curseur). La note est relative : l'appli compare ce score à celui de tous les tickets et candidats étudiés par le robot ces 60 derniers jours, calculés avec tes réglages. 10 = parmi les 10 % meilleurs, 5 = dans la moyenne. 8 à 10 = très intéressant, 6 à 7 = intéressant, 4 à 5 = moyen, 0 à 3 = à éviter. En plus des 3 meilleurs tickets pour ton style, l'appli montre toujours le « Meilleur prix du jour » (marge la plus faible), quel que soit ton style.

Coupe de France (depuis le 18/12) : 1N2 Unibet et buts PMU via The Odds API (environ 2 crédits par relevé, seulement les jours où il y a des matchs), direct et résultats via ESPN. Pas d'historique football-data ni d'OddsPapi : chances tirées du marché seul, comme pour les coupes d'Europe. Unibet règle le 1N2 et les buts à la 90e minute : pour un match de coupe allé en prolongation, le robot reprend le score à la 90e (détail des buts ESPN) ; s'il ne l'a pas, il sait seulement que c'était un nul à la 90e et règle le 1N2 avec. En Coupe de France, les tirs au but suivent directement les 90 minutes (sauf en finale).

Boucle Unibet (depuis le 1er janvier) :
- Retour automatique : quand tu touches « Unibet ↗ » sur une sélection puis reviens dans l'appli (dans les 20 minutes), elle te demande aussitôt « Cote vue sur Unibet ? » pour cette sélection.
- Remplaçant : si la cote vue fait perdre au moins 2 points de note au ticket, l'appli propose le meilleur ticket du même jour, en gardant autant que possible les autres sélections ; « Voir le remplaçant » l'affiche et le met en évidence.
- Cotes vérifiées : chaque cote vue part au robot (ntfy, sujet -cotes, avec le match et le marché). Pendant 8 heures, elle remplace la cote du robot pour cette sélection, y compris aux actualisations de 16h30 et 19h30 (docs/data/corrections.json, rubrique verified). La case de cote affiche « ✓ vue il y a 10 min ».

Améliorations du 25/12 :
- Cote boostée : dans l'onglet Matchs, compose le même pari que le boost d'Unibet, puis touche « Cote boostée par Unibet ? » et tape la cote. L'appli compare avec la vraie chance du marché (coût = 1 - chance x cote boostée) : « Bonne affaire » si le pari rapporte en moyenne, « Presque le juste prix » jusqu'à 5 % de coût, sinon « Boost trop faible ». Le ticket joué garde la cote boostée.
- Contrôle de cohérence : avant de composer les tickets, le robot retire toute sélection dont la cote est impossible pour le marché annoncé (somme des inverses d'un marché complet sous 1, ou plus de 15 % de gain moyen sur le juste prix) et envoie une notification « Cotes incohérentes écartées » (une fois par jour).
- Recalibration NBA et NHL : le robot compare la chance annoncée à domicile aux résultats (petite régression logistique). Il ne corrige que si l'écart est net (au moins 150 matchs, test statistique à 95 %), avec prudence. Les coefficients en cours sont dans meta.json (sport_calibration). Au 25/12, l'écart NBA (domicile légèrement surestimé) n'est pas encore assez net : rien n'est corrigé.

Améliorations du 13/12 :
- Correction par la valeur de clôture : pour chaque type de sélection (par exemple « NBA, victoire à domicile »), le robot compare la chance annoncée le matin à celle du marché au coup d'envoi. Si elle baisse régulièrement (au moins 40 cas et un écart net de 2 erreurs-types), il baisse d'autant ses pourcentages pour ce type, avec prudence et un plafond de 3 %. Les coefficients en cours sont dans meta.json (clv_factors).
- Relevé complet de l'après-midi : vers 16h30, si le budget du mois le permet (même règle que pour garder le relevé du matin jusqu'à la fin du mois), le robot refait un relevé The Odds API complet (1N2 Unibet et cotes de buts PMU, environ 14 crédits). Sinon, il se contente du 1N2 via OddsPapi comme avant.
- Hockey NHL : vainqueur du match, prolongation et tirs au but compris (1 crédit The Odds API par jour). Chance = moyenne des cotes françaises sans marge ; la cote Unibet du « Face à face - Match » n'est pas fournie par The Odds API (elle donne le 1N2 en temps réglementaire, un autre pari) : elle est donc estimée, avec la marge Unibet mesurée sur ce marché (11,1 %), et marquée « à vérifier ». Direct et résultats par ESPN, comme la NBA. Handball : pas de cote Unibet chez The Odds API (seulement Betclic et Winamax, Bundesliga allemande), donc pas ajouté.
- Onglet Matchs plus compact : équipes sur une ligne, la date n'est plus répétée sur chaque match, les matchs commencés sont masqués.
- Onglet Modèle : le résumé « En bref » est raccourci.

Améliorations du 26/11 :
- NBA le soir : un passage de plus à 19h30 réactualise gratuitement les cotes NBA (ESPN) et refait les tickets NBA de la nuit. Les cotes Unibet du vainqueur relevées le matin sont gardées avec leur heure. Raison : la valeur de clôture montrait que les cotes NBA du matin étaient en moyenne un peu trop chères. Ce passage refait aussi le 1N2 foot via OddsPapi (1 requête).
- Contrôle par type de pari : le robot compare, sur les sélections foot de ses tickets, les gagnées aux attendues (victoire à domicile, nul, extérieur, buts...). Si l'écart dépasse nettement le hasard (au moins 40 cas et 2 écarts-types), il corrige ce type avec prudence. Tableau « Par type de pari » dans l'onglet Modèle.
- Chaque ticket affiche « N cotes à vérifier » quand il contient des cotes PMU ou estimées (les cotes suggérées restent proposées, tu les affines en jouant).
- Chaque matin, le robot vérifie que les matchs de foot et de NBA des prochaines 24 h sont reconnus par ESPN (direct et résultats). Sinon, il envoie une notification « Direct : match non reconnu ».

Handicap NBA : Unibet n'a pas de lignes en ,5. Son « 1N2 Handicap » se joue sur le temps réglementaire, avec des lignes entières, et l'égalité fait perdre. Le robot propose donc directement la ligne Unibet équivalente (-1,5 devient [-1], +3,5 devient [+4]), corrige la chance pour la prolongation (environ 6 % des matchs) et règle ces paris sur le score après 4 quart-temps.

Caler sur Unibet (Bilan, carte Bankroll) : tu tapes le solde disponible affiché par Unibet ; l'appli enregistre l'écart (cote arrondie, gain mal saisi, ticket oublié) comme « Calage sur le solde Unibet ». Il compte dans le résultat, pas dans l'apport, et un nouveau calage remplace l'ancien.

Paris ajoutés à distance : `docs/data/ajouts.json` contient des paris chiffrés avec le code de récupération (par exemple un ticket validé sur Unibet mais oublié dans l'appli). À l'ouverture, l'appli les ajoute une seule fois dans En cours, puis les envoie au robot comme les autres. Un ajout peut aussi remplacer un pari mal enregistré (correction).

## Confidentialité

- Le dépôt est public. Avec le secret GitHub `CODE_RECUPERATION` (ton code de récupération, celui affiché dans Réglages), tes paris joués sont chiffrés : sur ntfy et dans `docs/data/meta.json`. Sans ce secret, ils restent lisibles par tous.
- La sauvegarde automatique est toujours chiffrée avec ce code.
- Les notifications ntfy (tickets du jour, résultats, coups d'envoi) passent par un canal dont le nom est dans le code : quelqu'un qui le connaît peut les lire pendant 12 h.
- Les cotes que tu corriges sont envoyées au robot pour qu'il apprenne, sans ta mise.

## Limites gratuites

- **OddsPapi** (secret `ODDSPAPI_KEY`) : 250 requêtes par mois (offre gratuite), le robot s'arrête à 230. Ne donne chez Unibet FR que le 1N2 : il actualise ces cotes au relevé de 16h30, quand tu touches le ballon, ou si les crédits The Odds API sont trop bas. Le premier relevé du jour reste sur The Odds API (cotes de buts). Consommation visible dans `docs/data/meta.json` (`oddspapi`).
- **The Odds API** : 500 crédits par mois (offre gratuite). Le robot passe en mode économe sous 40 crédits et s'arrête sous 12. Le relevé de 16h30 est sauté s'il menace celui de 7h30 des jours suivants. Mesure des marges par sport à la demande : atelier « Marges par sport » dans *Actions* (1 crédit par compétition).
- **GitHub Actions** : illimité pour un dépôt public.
- **GitHub** désactive les tâches programmées d'un dépôt sans activité pendant 60 jours ; les commits du robot gardent le dépôt actif tant qu'il y a des matchs. Après une longue pause, réactiver le robot dans *Actions*.
