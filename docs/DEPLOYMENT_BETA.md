# ORACLE — déploiement de la bêta invitée

**État au 23 novembre 2026 : prêt localement, non publié.** Aucune URL publique n'a été créée ou vérifiée. Le dépôt local a été reconstitué sur la branche `deployment/railway-beta`, mais il ne possède aucun dépôt distant et aucun compte d'hébergement n'est authentifié dans cet environnement. Les connexions TLS sortantes vers GitHub, npm et Railway échouent ici. Ces deux obstacles empêchent le déploiement depuis ce poste.

## Plan technique court

Une seule application Railway Free exécute le serveur Python existant, son moteur de simulation et l'interface web. Le fichier SQLite de la démonstration est placé sur **un volume Railway monté sur `/data`**. Le serveur sert également `/immersive`, une relecture interactive de 41 états calculés à l'avance. Aucun frontend, serveur PostgreSQL, Redis ou autre service séparé n'est nécessaire pour cette version.

Le [plan Free officiel](https://docs.railway.com/pricing/free-plan) prévoit un crédit d'utilisation de 1 USD par mois, un volume persistant de 0,5 Go, un sous-domaine `*.up.railway.app` et la mise en veille après environ 5 à 10 minutes d'inactivité. Le coût visé est **0 USD par mois tant que l'utilisation reste dans ce crédit** ; une fois le crédit épuisé, le service s'arrête jusqu'au cycle suivant. Le nouvel utilisateur reçoit d'abord un essai de 30 jours avec 5 USD de crédit. À la fin de l'essai, il doit choisir **Free** dans « Plans » puis redéployer ; le service ne reste pas automatiquement accessible. Aucun abonnement payant ni carte bancaire n'est requis pour le plan Free d'après la [documentation officielle](https://railway.com/pricing).

Railway fournit le [HTTPS et un sous-domaine](https://docs.railway.com/guides/public-networking). Le [volume persiste entre redémarrages](https://docs.railway.com/volumes), contrairement au système de fichiers de [Render Free](https://render.com/docs/free), qui efface les bases SQLite locales à la mise en veille. Vercel en hébergement statique ne peut pas exécuter le serveur Python et son worker actuels. Supabase et PostgreSQL ne sont pas utilisés par le code actuel.

## Accès et données

- Toutes les pages, les données et les mutations exigent un identifiant et un mot de passe HTTP Basic. Seul `/health` est public pour la vérification du service. Les identifiants sont comparés côté serveur et doivent être saisis dans les variables secrètes Railway, jamais dans le dépôt.
- Le lien public **n'est pas privé** : seul le mot de passe limite l'accès. Inviter un testeur à la fois et partager le mot de passe par un canal séparé. Les invités possèdent le **même espace de démonstration** ; il n'existe ni comptes personnels ni séparation des mondes.
- La bêta accepte au plus quatre mondes, dont Kestrel Basin, et douze instantanés par monde. Une restauration crée elle-même un instantané de sécurité et peut être refusée si cette limite est déjà atteinte.
- Le `Dockerfile` ne copie que l'API, le client, le moteur, la relecture et le lanceur. `.oracle/`, les captures `uploads/`, les fichiers `.env` et les bases de développement restent hors de l'image. Le processus quitte les droits root avant de servir les requêtes.
- Le client appelle seulement des chemins `/api/v1/...` de la même origine. Aucun CORS n'est ouvert, et aucun secret n'est transmis au navigateur.

N'utiliser que des mondes artificiels sans données personnelles. Les sauvegardes du volume Railway sont [facturées à l'usage](https://docs.railway.com/volumes/backups) ; elles ne sont **pas activées** dans cette préparation. Un instantané ORACLE est stocké dans la même base SQLite et ne protège donc pas contre la perte du volume.

## Mise en ligne manuelle depuis un ordinateur

Cette voie n'a pas besoin de dépôt GitHub distant. Elle utilise l'archive `ORACLE_Beta_Source.zip` issue de la branche locale et la [CLI Railway](https://docs.railway.com/cli). Toutes les actions suivantes doivent se faire avec **Free**, sans choisir Hobby ou une autre offre payante.

1. Télécharger `ORACLE_Beta_Source.zip` depuis l'espace de travail ORACLE et l'extraire sur l'ordinateur. Ouvrir un terminal dans le dossier extrait ; `Dockerfile`, `apps/`, `packages/` et `scripts/` doivent y être visibles.
2. Créer un compte Railway gratuit si nécessaire et installer la CLI selon la [documentation officielle](https://docs.railway.com/cli). Exécuter `railway login` dans le terminal. Ne communiquer à personne un jeton Railway.
3. Exécuter `railway init --name oracle-beta`, puis `railway add --service oracle-beta`. Vérifier dans `railway status` que le projet et le service sont ceux de la bêta.
4. Exécuter `railway volume add --mount-path /data` sur le service `oracle-beta`. Vérifier que le volume apparaît dans le service. Le lanceur refuse de démarrer si le volume Railway manque ou si son point de montage n'est pas `/data`.
5. Dans le tableau de bord Railway, ouvrir **oracle-beta → Variables**. Ajouter `ORACLE_BETA_USERNAME` (par exemple `tester`) et `ORACLE_BETA_PASSWORD` (une valeur aléatoire d'au moins 24 caractères). Saisir le mot de passe directement dans le tableau de bord. `PORT` et `RAILWAY_VOLUME_MOUNT_PATH` sont fournis par Railway ; ne pas créer de `.env` dans le dépôt.
6. Dans **Settings → Healthcheck**, saisir `/health`. Puis, depuis le dossier extrait, exécuter `railway up` et attendre les journaux de construction et de démarrage. La construction doit sélectionner le `Dockerfile`. Un lancement sans identifiants ou sans volume doit échouer : corriger les paramètres, puis relancer.
7. Dans **Settings → Networking → Public Networking**, cliquer sur **Generate Domain**. Noter l'URL HTTPS effectivement créée. La [commande `railway domain`](https://docs.railway.com/cli) peut aussi générer un domaine.

Si un dépôt GitHub privé doit être utilisé pour les mises à jour automatiques, le publier **après autorisation explicite du propriétaire du code**, puis connecter cette branche au service Railway. Aucun dépôt distant GitHub n'est lié aujourd'hui. Ne jamais faire de `push --force` vers un dépôt existant dont l'historique n'a pas été examiné. La [CLI peut déployer directement le dossier local](https://docs.railway.com/cli/up), ce qui permet de tester sans publication GitHub.

## Vérification depuis l'extérieur

Effectuer ces contrôles sur l'URL Railway créée, dans Safari mobile et dans un navigateur de bureau :

1. `/health` répond `200` avec `{"status":"ok","storage":"ok",...}`. La racine `/` demande les identifiants ; sans eux, elle répond `401`.
2. Après connexion, la salle de contrôle affiche **Kestrel Basin** et son état enregistré. L'interface indique **Shared beta workspace**. Le navigateur ne demande jamais `localhost`.
3. Créer un monde distinct, avancer de deux ticks, inspecter l'historique d'un agent, lancer puis mettre en pause la simulation, créer un instantané, avancer encore et le restaurer. Les mesures doivent refléter ces opérations.
4. Ouvrir `/immersive` : la caméra, les couches et la chronologie fonctionnent. Il s'agit toujours d'une **relecture enregistrée**, sans création de nouveaux ticks.
5. Actualiser la page puis redémarrer le service Railway ; vérifier que le monde, son tick et l'instantané sont toujours présents. Sur mobile, vérifier la navigation et les commandes tactiles.
6. Regarder les journaux du service pour repérer toute erreur critique. Vérifier le budget d'utilisation dans Railway avant de partager le lien.

**Non vérifié à ce jour :** construction de l'image Docker, démarrage sur Railway, URL HTTPS publique, comportement navigateur réel sur iPhone/ordinateur, persistance après redémarrage du volume distant. La commande `railway up` et les étapes de cette section restent à effectuer par une personne ayant accès au compte Railway et à l'archive.

## Limites et mises à jour

Le navigateur affiche un monde calculé par le moteur Python et une interface réelle. Le moteur d'économie, les institutions, l'IA analyste, les expériences et les timelines parallèles restent absents. La relecture immersive est distincte de la simulation en direct.

Pendant la mise en veille gratuite, le worker Python ne calcule aucun tick ; au réveil il reprend l'état enregistré sans rattraper le temps écoulé. Le [volume et son service ont une courte interruption lors d'un nouveau déploiement](https://docs.railway.com/volumes/reference). Le contrôle `/health` est effectué au déploiement et ne remplace pas une surveillance continue. Le budget gratuit et la taille du volume peuvent interrompre une démonstration longue.

Pour mettre à jour la bêta, conserver une copie du code et les états importants, appliquer puis tester les changements localement, et lancer `railway up` depuis le nouveau dossier. Avec un dépôt GitHub connecté, publier un commit sur la branche de déploiement après revue. Vérifier ensuite `/health`, l'interface, la création d'un monde et la présence des états précédents. Ne pas activer des sauvegardes ou ressources payantes sans autorisation.
