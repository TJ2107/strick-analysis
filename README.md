# Strick Analysis V.2.0

Application d'analyse de paris sportifs pour le football utilisant des données de
plusieurs sources : ESPN, Ruedesjoueurs et Betmines.

## Structure du Projet

```text
Wind/
├── main.py                 # Point d'entrée principal
├── enhanced_main.py        # Point d'entrée amélioré avec nouvelles fonctionnalités
├── analyze_20_upcoming_matches_criteria.py  # Analyse 20 matchs à venir
├── analyze_50_best_matches_all_competitions.py  # Analyse 50 meilleurs matchs
├── requirements.txt        # Dépendances Python
├── README.md              # Documentation
├── config/
│   ├── __init__.py
│   └── settings.py        # Configuration de l'application
└── modules/
    ├── __init__.py
    ├── scraper.py         # Module de scraping web
    ├── analyzer.py        # Module d'analyse des matchs
    ├── email_service.py   # Service d'envoi d'emails
    ├── notification_service.py  # Service de notifications push
    ├── team_comparator.py      # Comparaison d'équipes
    ├── performance_history.py  # Historique des performances
    ├── export_service.py       # Service d'export avancé
    ├── advanced_filters.py     # Filtres personnalisés avancés
    ├── real_time_stats.py      # Statistiques en temps réel
    └── gui.py             # Interface graphique
```

## Fonctionnalités

- **Scraping automatique** : Récupération des données de matchs depuis plusieurs
  sources (ESPN, Ruedesjoueurs, Betmines)
- **Analyse prédictive** : Calcul de probabilités pour Under 2.5, Over 2.5 et BTTS
- **Interface graphique** : GUI moderne avec Tkinter
- **Notifications email** : Envoi automatique des résultats
- **Planification** : Exécution automatique toutes les 3 minutes
- **Filtrage** : Affichage des matchs du Jour-J et de la semaine

### Nouvelles Fonctionnalités de la Version 2.0

1. **Système de notification push** : Alertes en temps réel pour les matchs
   intéressants
2. **Analyse comparative des équipes** : Comparaison détaillée entre deux
   équipes
3. **Historique des performances** : Suivi des performances des équipes au fil
   du temps
4. **Export avancé** : Export des données dans différents formats (PDF, Excel,
   CSV, JSON)
5. **Filtres personnalisés** : Filtres avancés par ligues, dates, équipes,
   etc.
6. **Statistiques en temps réel** : Mise à jour des statistiques pendant les
   matchs en direct

## Installation

1. Installer les dépendances :

```bash
pip install -r requirements.txt
```

1. Pour les fonctionnalités PDF, installer reportlab :

```bash
pip install reportlab
```

1. Configurer ChromeDriver :
   - Télécharger ChromeDriver depuis <https://chromedriver.chromium.org/>
   - Mettre à jour le chemin dans `config/settings.py`

2. Configurer l'email :
   - Modifier les paramètres email dans `config/settings.py`
   - Utiliser un mot de passe d'application pour Gmail

## Configuration

Modifier les paramètres dans `config/settings.py` :

- `SELENIUM_CONFIG` : Configuration du navigateur
- `EMAIL_CONFIG` : Paramètres d'envoi d'emails
- `GUI_CONFIG` : Configuration de l'interface
- `ANALYSIS_CONFIG` : Paramètres d'analyse

## Utilisation

### Lancement de l'application

```bash
python main.py
```

### Tableau de bord Web (React + FastAPI)

Le tableau de bord Web affiche les matchs à venir et conserve un historique des
pronostics après leur coup d'envoi. En local, l'API Python utilise le même modèle
hybride ESPN exporté que le Worker Cloudflare; générez d'abord
`worker/trained-model.js` avec le script d'entraînement décrit plus bas.

1. Installer les dépendances Python et lancer l'API depuis la racine du projet :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

1. Dans un second terminal, lancer l'interface :

```powershell
cd frontend
npm install
npm run dev
```

1. Ouvrir `http://127.0.0.1:5173`. Le bouton **Actualiser** récupère les
   rencontres auprès d'ESPN, relance l'analyse et met à jour le CSV des
   résultats.

La navigation **FAQ** regroupe des réponses consultables sur les pronostics
`NO BET`, les probabilités et indices de confiance, les données ESPN,
l'historique et les principales fonctions du tableau de bord.

Le calendrier de la section **Calendrier & prévisions** permet aussi de choisir
une date à partir d'aujourd'hui et de demander son analyse à ESPN. La recherche
ciblée tient compte du fuseau horaire du navigateur et ne remplace pas le
calendrier général ni son CSV.

Le **Coupon du jour** affiche jusqu'à 10 matchs du jour avec un pronostic autre
que `NO BET`, triés par confiance décroissante. Il s'agit de recommandations
indicatives, sans cotes combinées, et elles ne sont pas ajoutées automatiquement
aux Stacks.

En local, l'API est disponible sur `http://127.0.0.1:8000` et sa documentation
interactive sur `/docs`. Vite transmet les appels `/api` à cette API. En
production, le Worker Cloudflare sert l'interface et expose les routes `/api`
sur la même origine, sans serveur Python séparé.

#### Authentification Google et Firestore

Le frontend peut utiliser Firebase Authentication (fournisseur Google) et
Firestore pour enregistrer le profil et synchroniser les coupons Stacks de
chaque compte. Les visiteurs non connectés conservent leurs coupons dans le
stockage local du navigateur. Lors de la première connexion, ces coupons locaux
sont importés dans Firestore si le compte ne possède encore aucun coupon; les
connexions suivantes utilisent les données du compte.

1. Créer une application Web dans la console Firebase, activer Google dans
   **Authentication > Sign-in method**, puis vérifier que la base Firestore
   nommée `ai-studio-55247b97-af2f-4aa6-bb70-97bd3c9ee603` existe dans le projet
   `planar-matter-rms1d`.
2. Ajouter les variables de configuration de l'application à
   `frontend/.env.local` en copiant `frontend/.env.example`. Ces valeurs Firebase
   côté navigateur ne sont pas des secrets; ne placez jamais de clé privée de
   compte de service dans le frontend.
3. Ajouter `localhost`, `127.0.0.1` pour les essais locaux et
   `strick-analysis.sthic.workers.dev` dans **Authentication > Settings >
   Authorized domains**. Les ports locaux ne sont pas à inclure.
4. Sélectionner cette base nommée dans **Firestore > Rules** et y publier
   `frontend/firestore.rules`. Les utilisateurs ne peuvent lire et modifier que
   leur propre profil et leurs coupons Stacks. L'administrateur principal
   `cyber.kan587@gmail.com` (adresse vérifiée) peut consulter les profils et
   approuver, refuser, suspendre ou rétablir un accès.
5. Vérifier que `FIREBASE_PROJECT_ID` dans `wrangler.jsonc` correspond à
   `VITE_FIREBASE_PROJECT_ID`. L'identifiant de la base utilisée par le frontend
   est défini par défaut dans le code; si `VITE_FIREBASE_DATABASE_ID` est
   renseigné, il doit correspondre à `FIREBASE_DATABASE_ID` dans
   `wrangler.jsonc`. Redéployer ensuite le Worker et le frontend.

Le panneau **Administration** n'est affiché qu'à l'administrateur principal.
La dernière activité correspond à la dernière ouverture/activité authentifiée
de l'application enregistrée dans Firestore, et non à un historique détaillé
des sessions. Tout utilisateur doit se connecter avec Google. Un nouveau compte
est enregistré avec le statut **en attente**; il ne voit ni les matchs ni les
autres écrans avant validation. Les anciens profils sans statut d'approbation
sont également considérés en attente. L'approbation est conservée pour le
compte jusqu'à son refus ou sa suspension par l'administrateur.

Le Worker vérifie chaque jeton Firebase et l'approbation Firestore avant de
servir une route `/api/*`; les réponses API ne sont pas mises en cache. Une
suspension bloque également les lectures/écritures Stacks via les règles
Firestore. Elle ne désactive pas le compte Google et ne révoque pas les jetons
Firebase ni les sessions sur les autres appareils. Pour activer ce contrôle,
publiez les règles Firestore puis redéployez le Worker et le frontend.

`GET /api/health` vérifie le Worker et son cache, et renvoie la fraîcheur des
données, la couverture du dernier relevé ESPN et les métadonnées du modèle actif.
Il ne sonde pas ESPN en direct : les erreurs de sources sont celles du dernier
rafraîchissement du calendrier.

L'historique est accessible via `GET /api/matches/history`. En local, les
propositions archivées sont enregistrées à côté du CSV des matchs dans un fichier
`.history.csv`; sur Cloudflare, elles sont conservées dans le Durable Object.
Jusqu'aux 500 propositions les plus récentes sont gardées. Le chargement de
l'historique synchronise par lots les scores finaux ESPN à partir de l'identifiant
du match, de la compétition et de la date, sans modifier les probabilités ou le
pronostic initial. Pour les anciennes archives sans identifiants ESPN, l'API
recherche une correspondance unique à partir de la compétition, de la date et
des deux équipes dans le bon ordre; les cas absents ou ambigus restent sans
identifiant. Chaque appel vérifie au plus 40 calendriers compétition/date; les
matchs encore en attente sont réessayés après six heures. Les rencontres
reportées ou annulées n'affichent pas de score final.

Chaque carte de match propose aussi un chargement à la demande des statistiques
ESPN des joueurs. Pour les rencontres à venir, `GET /api/matches/{match_id}/stats`
retourne les statistiques de saison des joueurs du roster des deux équipes; pour
les rencontres commencées, il retourne les statistiques individuelles et
collectives du résumé ESPN du match. Ces réponses sont mises en cache six heures.
L'affichage reprend le glossaire ESPN : âge, taille, poids, nationalité,
apparitions, entrées comme remplaçant, buts, passes décisives, tirs, tirs cadrés,
fautes commises/subies, cartons, arrêts et buts encaissés.
Ces données ne changent pas les pronostics de production. Le workflow quotidien
archive, pour les rencontres des 48 prochaines heures, les rosters ESPN et les
statistiques cumulées à l'heure de collecte, avec l'heure du coup d'envoi et la
prévision du modèle actuel. Il associe ensuite les scores finaux aux snapshots.
Les variables candidates sont des cumuls joueurs ramenés au nombre de matchs
déjà joués par l'équipe; les données démographiques ne sont pas utilisées.
`frontend/public/player-model-validation.json` publie le nombre de snapshots
disponibles et, après au moins 300 matchs d'entraînement et 100 matchs ultérieurs
de holdout, compare les erreurs de buts et les scores de Brier (1N2, Over 2,5 et
BTTS). Le découpage est chronologique, et toute observation capturée après le
coup d'envoi est exclue. Tant que le seuil n'est pas atteint, le statut reste
« collecting »; même après évaluation, le candidat ne remplace pas
automatiquement le modèle actif.
Le bandeau d'entraînement de l'application affiche aussi les métriques du holdout
chronologique du modèle actif (MAE des buts et Brier) ainsi que l'avancement et,
si les seuils sont atteints, les résultats du candidat joueurs. Une notification
dans l'application signale chaque nouveau rapport jusqu'à sa fermeture; si les
notifications du navigateur sont autorisées, les mises à jour reçues pendant que
l'application est ouverte peuvent également déclencher une notification système.
Une erreur de collecte des snapshots est distinguée d'un échec d'entraînement du
modèle. Le bandeau est replié par défaut pour laisser le centre d'analyse visible;
le bouton « Détails » permet de consulter les métriques et de le replier à nouveau.

L'archive de snapshots est conservée dans le cache GitHub Actions, réutilisé par
le workflow quotidien, et non dans le dépôt. Ce mécanisme permet de commencer la
collecte sans données historiques reconstituées, mais le cache GitHub peut
expirer : il ne constitue pas une sauvegarde permanente. Les statistiques
dépendent également de leur disponibilité ESPN par compétition et joueur.

L'archive affiche les scores et évalue séparément chaque version du modèle avec le
Brier 1N2 (somme des trois issues), la perte logarithmique 1N2, le Brier Over 2,5,
le Brier BTTS et une courbe de calibration Over 2,5. Les matchs sans score final ou
sans probabilités valides sont exclus du calcul concerné; chaque métrique indique
son nombre d'observations. Les anciennes archives ne peuvent être évaluées que si
elles contiennent ou permettent de retrouver une correspondance ESPN unique, ainsi
que des probabilités exploitables.
Les pronostics qui n'ont jamais été archivés ne peuvent pas être reconstruits
rétroactivement.

Le détail par compétition compare chaque marché aux probabilités Poisson d'une
référence calculée à partir des seuls résultats archivés antérieurs dans cette
compétition. Les rencontres au même coup d'envoi ne s'influencent pas; une
référence n'est produite qu'après 20 résultats antérieurs, et 30 comparaisons
sont requises avant de considérer un réajustement. Aucun ajustement automatique
n'est appliqué. Les cartes peuvent aussi afficher la forme et le stade transmis
par ESPN. Le flux calendrier utilisé ne fournit pas de compositions probables,
blessures/suspensions, jours de repos, déplacements détaillés ou météo; ces
éléments ne sont donc pas supposés ni intégrés aux probabilités.

#### Déploiement complet sur Cloudflare

Le fichier `wrangler.jsonc` configure le Worker qui sert le frontend construit
dans `frontend/dist`, l'API et le cache persistant SQLite du Durable Object.
Six Workers internes récupèrent les calendriers ESPN par groupes de six
compétitions, sur les huit prochains jours, et ne sont pas exposés sur
`workers.dev`. Le manifeste comprend les 220 compétitions du catalogue ESPN
vérifiées et trois identifiants ESPN supplémentaires encore valides. Les
identifiants obsolètes non reconnus par ESPN sont exclus. Les 38 groupes sont
répartis en vagues de six appels aux Workers de calendrier. Chaque invocation
d’un Worker de calendrier effectue au plus 48 appels ESPN, sous le plafond Free
de 50 sous-requêtes. Le Worker principal effectue au plus 41 sous-requêtes par
actualisation, cache compris. Chaque Worker de calendrier reste déployé comme
un projet Workers Builds distinct dans le même dépôt.

Les appels ESPN sortants passent par la liaison VPC `ESPN_EGRESS` (`cf1:network`)
sur le Worker principal et les six Workers de calendrier. Le compte Cloudflare
doit avoir Gateway configuré avec des IP d’egress dédiées et une politique de
sortie correspondante; cette fonctionnalité nécessite l’extension Zero Trust
Enterprise Dedicated Egress. Faire autoriser ces IP (IPv4 et IPv6) par ESPN
avant de relancer une synchronisation. L’identité de déploiement des Workers
doit également disposer du rôle **Connectivity Directory Admin** pour créer
les liaisons VPC.

Le tableau de bord propose aussi les filtres par date (aujourd’hui, demain,
week-end et semaine), par confédération et par compétition. Le menu compétition
reprend l’index officiel ESPN des ligues, y compris celles sans match à venir;
les identifiants supplémentaires déjà configurés restent disponibles. Le menu
mobile permet de rechercher une compétition. Pour synchroniser les noms et
identifiants ESPN, exécuter
`.\.venv\Scripts\python.exe scripts\update_espn_league_catalog.py`. Les dates et
horaires affichés correspondent au fuseau horaire local du navigateur.
Les boutons **Partager**, **Réseaux** et **Carte PNG** utilisent la période et
les filtres actifs pour partager les pronostics; les résultats finaux synchronisés
disposent aussi d’un partage par rencontre. X et Facebook ouvrent leur fenêtre de
partage avec le texte et le lien. TikTok et YouTube ouvrent leur page de publication,
copient la légende et téléchargent la carte PNG. TikTok peut publier une photo depuis
l’application; YouTube exige une vidéo créée à partir de la carte. Le partage natif
du navigateur reste disponible et joint les images lorsque le navigateur le permet.

#### Installation et utilisation hors ligne

En production, le tableau de bord est installable comme application (PWA) sur
les navigateurs compatibles. Utiliser **Installer** dans l’application ou, sur
iOS, **Partager → Sur l’écran d’accueil** dans Safari. Après une première
visite en ligne, l’interface et le dernier calendrier chargé restent accessibles
hors ligne; l’actualisation des matchs nécessite une connexion.
Le logo fourni est utilisé dans l’interface, le favicon et les icônes PWA
(192, 512 et variante maskable) ainsi que l’icône Apple Touch 180 × 180.

Pour connecter le dépôt GitHub à Cloudflare Workers Builds :

1. Dans Cloudflare, ouvrir **Workers & Pages**, choisir **Create application**,
   puis connecter GitHub et sélectionner `TJ2107/strick-analysis`.
2. Définir `main` comme branche de production et la racine du dépôt comme
   répertoire du projet.
3. Pour le Worker principal (`strick-analysis`), utiliser `/` comme répertoire
   racine, `npm ci` comme commande de build et `npm run deploy:cloudflare` comme
   commande de déploiement.
4. Conserver `SKIP_DEPENDENCY_INSTALL=1` pour éviter l'installation automatique
   des dépendances Python de la version locale; `npm ci` installe explicitement
   les dépendances JavaScript nécessaires au déploiement.
5. Connecter aussi le dépôt aux six Workers de calendrier, un projet par Worker.
   Pour chaque projet, choisir le répertoire racine indiqué ci-dessous, laisser
   la commande de build vide et définir `npx --yes wrangler@4.176.2 deploy` comme
   commande de déploiement :

   | Worker | Répertoire racine |
   | --- | --- |
   | `strick-analysis-schedule-1` | `/worker/schedules/schedule-1` |
   | `strick-analysis-schedule-2` | `/worker/schedules/schedule-2` |
   | `strick-analysis-schedule-3` | `/worker/schedules/schedule-3` |
   | `strick-analysis-schedule-4` | `/worker/schedules/schedule-4` |
   | `strick-analysis-schedule-5` | `/worker/schedules/schedule-5` |
   | `strick-analysis-schedule-6` | `/worker/schedules/schedule-6` |

6. Déployer d'abord les six Workers de calendrier, puis le Worker principal.
   Après une modification de leur protocole, attendre la fin du déploiement des
   six Workers avant de déployer le Worker principal; celui-ci signale tout
   Worker de calendrier encore sur une ancienne version.
   Le script principal construit le frontend et déploie uniquement l'API; les
   projets de calendrier se déploient séparément à chaque push.

Après cette connexion, chaque push sur `main` déploie les Workers et le
frontend. Le Durable Object utilise le stockage SQLite disponible sur Free;
la sortie ESPN dédiée requiert toutefois l’extension Cloudflare Zero Trust
Enterprise décrite ci-dessus.

Le Worker Cloudflare utilise un modèle hybride entraîné hors ligne à partir des
résultats ESPN : une forêt aléatoire compacte estime les buts attendus, puis
combine cette estimation à un modèle de buts de Poisson. Les probabilités de
Over/Under 2,5, BTTS et 1N2 sont dérivées des buts attendus. Les caractéristiques
comprennent les buts, la possession, les tirs cadrés, les tirs totaux et les
fautes des dix derniers matchs terminés disponibles pour chaque équipe. Le modèle
ajoute les buts marqués/encaissés dans les cinq derniers matchs joués au même
lieu (domicile ou extérieur) et une note Elo actualisée avant chaque rencontre
pour tenir compte du niveau des adversaires. Les tirs assistés ESPN servent
d'indicateur complémentaire de création d'occasions.
La référence Poisson d'inférence utilise l'attaque récente du domicile contre
la défense récente de l'extérieur (et inversement), normalisées par les moyennes
de buts domicile/extérieur de la compétition, comme lors de l'entraînement.

Pour collecter les scores ESPN, entraîner le modèle et régénérer son module
embarqué dans le Worker :

```powershell
.\.venv\Scripts\python.exe scripts\train_espn_model.py
```

Le script entraîne le modèle sur les saisons ESPN de 2023 jusqu'à l'année UTC
courante et utilise l'année précédente comme historique de démarrage. Il
réactualise par défaut les tableaux ESPN des deux dernières années civiles afin
que les résultats récents alimentent les statistiques et les cibles
d'entraînement; les saisons plus anciennes réutilisent le cache.
Pour chaque équipe, le calcul conserve l'ordre des 20 derniers matchs et
construit des moyennes générales et domicile/extérieur sur des fenêtres de 5,
10 et 20 matchs. Les variables comprennent les buts, la possession, les tirs,
les tirs cadrés, les fautes et le niveau Elo des adversaires précédents.
Les variables de forme incluent aussi des moyennes exponentiellement pondérées
sur 5 matchs (buts marqués, buts encaissés et tirs cadrés) et 10 matchs
(différence de buts). La décroissance par match vaut `0.55` par défaut et se
configure avec `--recent-form-decay`; une tendance positive indique une
amélioration pour les buts marqués et tirs cadrés, ou une baisse des buts
encaissés pour la défense.
La force de l'adversaire est estimée avant chaque match par son Elo et ses
moyennes récentes de buts, tirs cadrés concédés et xG; des différences
attaque-défense et Elo, ainsi que l'Elo moyen des cinq adversaires précédents,
complètent les caractéristiques. Les xG ESPN restent facultatifs et leur
couverture est exportée avec le modèle; les valeurs manquantes ne sont pas
présentées comme des xG observés.
L'historique détaillé des équipes est exporté localement vers
`data/espn_history/team_recent_history.json`; il reste séparé du modèle embarqué
pour ne pas alourdir le Worker.
Les caractéristiques de chaque match d'entraînement ne contiennent que des
rencontres antérieures; les matchs au même coup d'envoi ne s'influencent pas.
Une période chronologique sert à régler le poids Poisson/ML et une dernière
période, distincte, évalue le modèle hybride contre la forêt seule et la
référence Poisson.
L'entraînement pondère les compétitions par leur volume pour éviter que les
calendriers très fournis dominent l'ensemble du modèle.
Le poids Poisson/ML est calibré sur les marchés Over 2,5, BTTS et 1N2, puis
évalué sur une période chronologique ultérieure indépendante.
Les réponses ESPN mises en cache et le rapport de collecte restent sous
`data/espn_history/` et ne sont pas suivis par Git. Le modèle exporté se trouve
dans `worker/trained-model.js` et ne nécessite aucune requête supplémentaire
du Worker à l'exécution.

#### Entraînement automatique quotidien

Le workflow GitHub Actions `.github/workflows/daily-model-training.yml` lance
l'entraînement chaque jour à 00:00 UTC et peut aussi être démarré depuis l'onglet
**Actions** avec **Run workflow**. Il réutilise le cache historique, rafraîchit
les calendriers des deux dernières années civiles et publie le modèle ainsi
qu'un statut indiquant les saisons apprises, les années rafraîchies et les
échecs de collecte ESPN.
Sur `main`, ce push déclenche le déploiement Cloudflare Workers Builds si le dépôt
est connecté comme décrit ci-dessus. La première exécution peut prendre plus de
temps, car le cache ESPN doit être constitué.

Le tableau de bord consulte le statut toutes les minutes et affiche la date,
la version du modèle et la période de données couverte. Si la page est ouverte,
un nouvel achèvement affiche un avis; une notification système peut être activée
dans l'application. Si le navigateur est fermé, le dernier résultat est visible
à la prochaine visite, mais aucune notification Push hors ligne n'est envoyée.
Les workflows planifiés doivent être activés dans GitHub Actions; le cron indique
00:00 UTC, mais GitHub peut démarrer une exécution avec un léger retard.

Les statistiques publiées par ESPN peuvent être absentes pour certaines
compétitions ou équipes. Chaque analyse affiche la date des données, le nombre
de matchs récents et de matchs domicile/extérieur disponibles, ainsi que la
couverture des statistiques (au moins une statistique disponible et couverture
complète des indicateurs suivis). En l'absence d'historique ESPN,
le modèle utilise des moyennes de ligue ou globales et le signale explicitement;
les statistiques détaillées manquantes sont remplacées par leurs moyennes de
référence. ESPN ne fournit pas de xG dans les statistiques de match présentes dans
les archives collectées; les buts attendus affichés sont les prévisions du
modèle, pas des xG ESPN.
L'analyse affiche aussi, à titre informatif et sans modifier les probabilités,
les buts marqués et encaissés à domicile et à l'extérieur parmi les dix derniers
matchs ESPN terminés de chaque équipe, toutes compétitions collectées confondues.
Les totaux sont accompagnés de leur moyenne par match et du nombre de rencontres
disponibles dans chaque lieu.
Les probabilités sont des estimations statistiques, pas des garanties de
résultat.

### Lancement de l'application améliorée

```bash
python enhanced_main.py
```

### Scripts d'analyse

1. **Analyse 20 matchs à venir** :

```bash
python analyze_20_upcoming_matches_criteria.py
```

1. **Analyse 50 meilleurs matchs toute compétition confondue** :

```bash
python analyze_50_best_matches_all_competitions.py
```

Ou utiliser les fichiers batch :

- `analyze_20_matches.bat` pour l'analyse de 20 matchs
- `analyze_50_matches.bat` pour l'analyse de 50 matchs

### Fonctions principales

1. **Analyse manuelle** : Cliquer sur "Générer Analyse"
2. **Analyse automatique** : Programmée quotidiennement à 10h00
3. **Visualisation** : Résultats affichés dans le tableau avec code couleur
4. **Export** : Sauvegarde automatique en CSV

### Nouvelles fonctions de la version 2.0

1. **Comparaison d'équipes** : Bouton "COMPARE" pour comparer deux équipes
2. **Historique de performance** : Bouton "PERFORMANCE" pour voir
   l'historique d'une équipe
3. **Export avancé** : Bouton "EXPORT" pour exporter dans différents formats
4. **Notifications** : Bouton "NOTIFICATIONS" pour voir les alertes en temps réel

### Code couleur des résultats

- 🟢 **Vert** : Confiance > 8 (Recommandé)
- 🟡 **Orange** : Confiance 5-8 (Modéré)
- 🔴 **Rouge** : Confiance < 5 (Risqué)

## Modules

### scraper.py

Gère le scraping des données depuis plusieurs sources :

- Récupération des matchs du jour depuis ESPN
- Extraction des statistiques d'équipes
- Données head-to-head
- Intégration de Ruedesjoueurs et Betmines comme sources supplémentaires

### analyzer.py

Analyse les matchs et génère des prédictions :

- Calcul des probabilités Under 2.5, Over 2.5 et BTTS
- Score de confiance basé sur les statistiques
- Recommandations de paris

### email_service.py

Service d'envoi d'emails :

- Résumé quotidien des analyses
- Pièce jointe CSV
- Gestion des erreurs et retry

### notification_service.py

Service de notifications push :

- Alertes en temps réel pour les matchs intéressants
- Sauvegarde des notifications dans un fichier JSON
- Priorité des notifications (haute, moyenne, basse)

### team_comparator.py

Comparaison détaillée des équipes :

- Analyse comparative des statistiques
- Prédiction de résultat entre deux équipes
- Export des comparaisons en PDF

### performance_history.py

Historique des performances des équipes :

- Suivi des résultats au fil du temps
- Calcul des métriques de performance
- Export des historiques en PDF

### export_service.py

Export avancé des données :

- Export en Excel, CSV, JSON, PDF
- Rapports formatés avec ReportLab
- Historique des exports

### advanced_filters.py

Filtres personnalisés avancés :

- Filtres par date, ligue, équipe, probabilités
- Requêtes personnalisées
- Préréglages de filtres

### real_time_stats.py

Statistiques en temps réel :

- Suivi des matchs en direct
- Mise à jour automatique des statistiques
- Alertes en temps réel

### gui.py

Interface graphique utilisateur :

- Affichage des résultats
- Contrôles d'analyse
- Visualisation avec code couleur
- Nouveaux boutons pour les fonctionnalités avancées

### Fournisseurs de Données Actifs

Cette version utilise plusieurs fournisseurs de données pour améliorer la
couverture des matchs :

1. **ESPN** (<https://www.espn.com/soccer/schedule>) - Données principales de
   matchs internationaux
2. **Ruedesjoueurs**
   (<https://www.ruedesjoueurs.com/match-en-direct/foot.html>) - Informations
   sur les matchs en direct
3. **Betmines** (<https://betmines.com/fr>) - Données de matchs et analyses de
   paris

Les fournisseurs sont utilisés dans l'ordre de priorité suivant : ESPN
(primaire), Ruedesjoueurs, Betmines (secondaires), avec génération de données
comme solution de repli.

## Sécurité

- Ne jamais commiter les mots de passe dans le code
- Utiliser des variables d'environnement pour les données sensibles
- Configurer un mot de passe d'application pour Gmail

## Logs

Les logs sont sauvegardés dans `strick_analysis.log` avec :

- Informations d'exécution
- Erreurs de scraping
- Statut des envois d'emails

## Dépannage

### Erreurs communes

1. **ChromeDriver introuvable** : Vérifier le chemin dans la configuration
2. **Erreur d'authentification email** : Utiliser un mot de passe d'application
3. **Sélecteurs CSS invalides** : WhoScored peut changer sa structure

### Support

Pour toute question ou problème, consulter les logs dans `strick_analysis.log`.
