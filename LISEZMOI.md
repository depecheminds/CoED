<div align="center">

<h1><img src="docs/brand/banner.png" width="560" alt="]CoED, by Emmanuel D."></h1>

**Une console web façon Apple II pour votre partage de disques CoGS**

*Phosphore vert ou Finder du IIGS · Français / English · tourne dans Docker à côté d'ACIM*

*…et CoED sur l'Apple II et le IIGS eux-mêmes, depuis une disquette : bibliothèque, fiches, météo, actus, vraies disquettes*

🇬🇧 **[Read in English → README.md](README.md)**

<img src="docs/screenshots/fr-8-lib.png" width="49%" alt="CoED, style 8-bit phosphore vert"> <img src="docs/screenshots/fr-gs-lib.png" width="49%" alt="CoED, style Finder du IIGS">

<img src="docs/screenshots/fr-a2-80-menu.png" width="49%" alt="COED.SYSTEM sur l'Apple II, 80 colonnes"> <img src="docs/screenshots/fr-a2-80-sheet.png" width="49%" alt="Une fiche de jeu sur l'Apple II">

</div>

> **Non officiel.** CoED est un compagnon fait par des passionnés pour la carte CoGS. Il n'est ni fait, ni vendu, ni pris en charge par le projet CoGS. Il pilote le programme officiel ACIM sans le modifier.

---

## Sommaire

1. [C'est quoi ? (commencez ici)](#1-cest-quoi--commencez-ici)
2. [Ce que fait CoED](#2-ce-que-fait-coed)
3. [Ce qu'il ne peut pas faire, et pourquoi](#3-ce-quil-ne-peut-pas-faire-et-pourquoi)
4. [Installer sur un NAS Synology, pas à pas](#4-installer-sur-un-nas-synology-pas-à-pas)
5. [Premiers pas](#5-premiers-pas)
6. [Comptes et rôles](#6-comptes-et-rôles)
7. [Ouvrir à des amis à distance](#7-ouvrir-à-des-amis-à-distance)
8. [Visite de chaque écran](#8-visite-de-chaque-écran)
9. [Dépannage](#9-dépannage)
10. [Mise à jour, autres machines, réglages](#10-mise-à-jour-autres-machines-réglages)
11. [Comment ça marche dedans](#11-comment-ça-marche-dedans)
12. [Crédits et licences](#12-crédits-et-licences)

---

## 1. C'est quoi ? (commencez ici)

Trois morceaux s'emboîtent. Si vous ne retenez qu'une phrase : **la carte lit les disques, ACIM les sert, CoED permet de les gérer depuis un navigateur.**

```
  ┌───────────────┐   votre réseau local  ┌──────────────────── NAS (Docker) ───────────────────┐
  │  Apple II     │                       │                                                      │
  │  + carte CoGS │ ◄── blocs de disque ─ │  ACIM  (port 8271)    le serveur de disques officiel │
  └───────────────┘     (Wi-Fi/câble)     │    ▲                                                 │
                                          │    │ même programme, mêmes réglages                  │
  ┌───────────────┐                       │  CoED  (port 8272)    cette console web              │
  │ Votre         │ ◄──── page web ────── │                                                      │
  │ navigateur    │                       │  📁 Disk Images   📁 CoGS Catalog Local   📁 cache    │
  └───────────────┘                       └──────────────────────────────────────────────────────┘
```

* **La carte CoGS** se met dans un slot de l'Apple II (][+, //e, IIGS). Elle rejoint votre Wi-Fi et démarre des images disque par le réseau, bloc par bloc, sans rien installer sur l'Apple. Sur un IIGS, elle joue aussi de la musique et affiche des images. Voir [a2cogs.com](https://a2cogs.com/).
* **ACIM** (le *CoGS Image Manager, édition texte*, de Rob Perissi) est le petit serveur qui partage **votre propre** dossier d'images disque, de musique et d'images avec la carte. Sur un NAS, il n'a pas d'écran : il tourne « sans tête » et n'écrit qu'un journal.
* **CoED** habille ACIM d'une console web. Tout ce qu'on fait dans l'écran texte d'ACIM (ou dans l'application Image Manager du Mac) se fait ici à la souris, avec quelques bonus : créer des disques ProDOS vierges, lire le CATALOG d'un disque, faire des instantanés, envoyer par glisser-déposer, écouter et voir les médias, gérer des comptes.

**Le vocabulaire**

| Mot | Sens |
|:--|:--|
| Image disque | Un fichier qui contient tout un disque Apple II. La carte monte les `.po`, `.2mg` et `.hdv` en **ordre ProDOS**, jusqu'à **32 Mo**. |
| ProDOS | Le système de ces disques. Un volume a un nom comme `/JEUX` (15 caractères maximum). |
| B | « Bootable » : le disque contient un système et démarre tout seul. |
| Partage / source | L'adresse que lit la carte, par exemple `http://192.168.1.50:8271/`. |
| Catégorie | Un dossier de votre bibliothèque que la carte montre comme une ligne à part quand on tape **Y** dans Browse. |
| Catalog Local R/W | Une copie complète du catalogue a2cogs.com (≈ 2 Go) sur votre NAS, où chaque disque est inscriptible. |

---

## 2. Ce que fait CoED

**Disques (bibliothèque)**
* Chaque image disque avec son **nom de volume ProDOS**, sa taille, ses blocs, son dossier, sa date, et un **B** si elle démarre.
* **Voyants de lecteur** : vert quand la carte lit le disque, ambre quand elle écrit, comme dans Image Manager.
* **Nouvelle image ProDOS vierge** en un clic : 140K, 800K, 5, 10, 16 ou 32 Mo, en `.po`, `.2mg` ou `.hdv`. (La carte ne crée jamais de disque, elle écrit seulement dans ceux qui existent.)
* **CATALOG** : la liste des fichiers d'un disque, ses dossiers, et le **téléchargement d'un fichier** qu'il contient (avec son type ProDOS, relisible par CiderPress II).
* **Envoi** par glisser-déposer (sur la liste ou sur un dossier), **téléchargement**, **renommer**, **déplacer**, **nouveau dossier**.
* **Instantané** : une copie datée à côté de l'original, un point de sauvegarde avant un essai risqué.
* **Corbeille** : ce qu'on supprime part dans un dossier caché et peut être remis en place.
* **`.dsk` / `.do` convertis tout seuls** : beaucoup d'images 5,25" sont un disque ProDOS rangé en *ordre DOS*, que la carte ne sait pas monter. CoED les repère et écrit en quelques secondes un `.po` que la carte peut utiliser (l'original part à la corbeille). Les archives ShrinkIt (`.shk`, `.sdk`, `.bxy`) sont décompressées en disques `.po` de la même façon (5.21). Les vrais disques DOS 3.3, les `.nib` et les `.woz` ne peuvent pas marcher depuis la carte : ils sont listés dans *Ignorés* avec une explication claire et quoi faire à la place.
* **Importer depuis le web** : collez le lien d'une image disque (Asimov, Internet Archive…), même dans un `.zip` ou un `.gz` ; le NAS la télécharge directement dans le dossier choisi.
* **Fiche de disque** (double-clic sur un disque) : l'**écran titre** trouvé sur le disque lui-même (une image Super Hi-Res ou Hi-Res) ou une photo que vous ajoutez (depuis l'iPhone par exemple), des **notes** (mots de passe, touches, où on en est), un **★ favori** par compte, et les **versions** ci-dessous.
* **Versions** : avant la première écriture de la journée par la carte sur un disque, CoED garde une copie du disque tel qu'il était. Les 7 dernières restent ; **Restaurer** en un clic.
* **▶ En ce moment sur le IIGS** : une barre au-dessus de la bibliothèque montre quels disques la carte lit ou écrit, en direct, et ce qu'elle a touché dans le dernier quart d'heure.
* **▶ Lancer un disque ici, dans le navigateur** : un Apple //e (apple2js), un IIGS ou un Apple /// émulé (MAME, 1.31) s'ouvre avec le disque inséré ; CoED choisit la machine. Pratique avant de recevoir la carte, et il fait même tourner les vrais disques DOS 3.3 que la carte ne peut pas lire. Rien n'est réécrit sur le NAS.
* **Asimov…** : parcourez les dossiers d'Asimov, la grande archive Apple II, directement dans CoED, cochez des disques et importez-les d'un clic. Un lien de dossier collé dans *Depuis le web…* ouvre le même sélecteur.
* **Ranger…** : CoED propose un dossier pour chaque disque (Jeux, Utilitaires, IIGS, Éducatif, Démos…) d'après le dossier Asimov d'où il vient ou d'après son nom ; vous vérifiez, puis il les déplace.
* **Les plus joués / Derniers lancés** : CoED compte chaque fois que la carte démarre un disque ; deux filtres trient la bibliothèque ainsi, et la fiche dit combien de fois et quand.
* **Un dossier par ami** : donnez à un compte un dossier perso (ex. `Amis/Carlos`) ; cet ami n'ajoute des fichiers que là, et la bibliothèque s'ouvre dessus.

**Catégories ][**
* Un clic sur le chip `][` fait d'un dossier une catégorie Apple II, ou l'enlève.
* Ordre, libellé affiché par la carte, dossiers imbriqués, préfixe de sous-dossier.
* **Aperçu en direct** de l'écran 40 colonnes « Your source » que la carte va afficher.

**Sons & Images (IIGS)**
* MP3, M4A, WAV, AIFF, FLAC, OGG : ACIM les convertit au format PCM de la carte. **Écoute dans le navigateur**, exactement comme le IIGS les entendra.
* JPEG, PNG, GIF, WebP, BMP : convertis en Super Hi-Res. **Vignettes** et grand aperçu décodés comme l'écran du IIGS ; **reconversion** avec d'autres réglages de saturation, contraste, lissage, gamma ou tramage.
* Une image qui porte le nom d'un disque devient sa **jaquette** dans Browse.

**Le dossier `files`** : documents échangés avec des programmes Apple II comme RetroWRITE II (CoGS Share), avec leur nom ProDOS.

**CoGS Catalog Local R/W** : télécharger, synchroniser, arrêter, réinitialiser un ou tous les « Yours », supprimer (deux confirmations) ; filtres *Yours / Plus récents / Ajoutés*, rayon et titre ; téléchargement de n'importe quelle image.

**Commandes du partage** : partage marche/arrêt, **écriture** autorisée ou non (le cadenas sur le bureau du IIGS), adresse source, rescan.

**Journal** : le journal d'ACIM en direct, filtré et coloré, et la liste des **cartes CoGS vues** (adresse, firmware, lectures, écritures, dernière demande).

**Confort** : quatre styles (Moderne, Apple ///, écran Apple //e vert, ambre ou blanc, ou Finder du IIGS), français ou anglais, des explications partout (le bouton `? AIDE` les masque), comptes avec trois rôles, page de connexion.

**L'Apple /// aussi** (1.21) : la même carte CoGS démarre SOS sur un Apple ///. CoED crée le dossier `iii` et le disque WORK que la carte cherche, reconnaît les disques SOS, ajoute un catalogue Apple /// (bibliothèque du Washington Apple Pi) et un look Apple /// (5.26).

**CoED sur l'Apple II lui-même** (1.18 à 1.28) : COED.SYSTEM, sur une disquette ProDOS de 140 Ko que CoED fabrique pour vous. Il parcourt la bibliothèque, les dossiers, les favoris et les fiches, et démarre un disque par la carte. Il tourne en 40 ou 80 colonnes sur ][+, //e, IIc ou IIGS, affiche les accents sur un Apple français, a une démo sans carte, et écrit ou archive de **vraies disquettes** par la carte (1.26, vérifié pour l'instant dans un émulateur seulement) (5.23).

**CoED sur le IIGS lui-même** (1.22) : un programme en Super Hi-Res, à la souris, avec les jaquettes en couleurs, qui démarre depuis son propre disque. Il écrit et archive aussi de **vraies disquettes** (1.29, vérifié pour l'instant dans un émulateur seulement) (5.27).

**Météo, actus et messages sur l'Apple II** (1.25) : le NAS va les chercher, l'Apple II les affiche (5.28).

---

## 3. Ce qu'il ne peut pas faire, et pourquoi

La carte CoGS se pilote **depuis le clavier de l'Apple II**. Elle n'a aucune interface réseau d'administration, donc aucune page web (CoED compris) ne peut :

* choisir le Wi-Fi, l'Ethernet ou l'heure de la carte ;
* monter, démarrer ou éjecter un disque sur l'Apple (c'est Browse et Disk Drives, sur la carte, ou COED.SYSTEM sur l'Apple lui-même, 5.23 et 5.27) ;
* vider le cache de blocs de la carte (touche `w` de sa console USB) ;
* mettre à jour le firmware ou faire un Factory Reset ;
* régler le volume, l'égaliseur ou la radio du lecteur audio.

CoED fait tout ce que **le côté partage** peut faire, c'est-à-dire tout ce que font ACIM et Image Manager.

---

## 4. Installer sur un NAS Synology, pas à pas

Il faut : un NAS Synology sous **DSM 7.2** avec le paquet **Container Manager** (Centre de paquets). Modèles x86 ou ARM64. Comptez 15 minutes.

> Vous utilisez déjà l'ancien kit « ACIM dans Docker » ? Lisez d'abord le [4.6](#46-vous-aviez-déjà-le-kit-acim).

### 4.1 Télécharger CoED

Sur cette page GitHub : bouton vert **Code** > **Download ZIP**. Décompressez-le sur votre ordinateur. Vous obtenez `Dockerfile`, `docker-compose.yml`, `avahi-publish` et un dossier `coed`.

### 4.2 Créer les dossiers (File Station)

1. Dans le dossier partagé **docker**, créez un dossier **coed**, et dedans un dossier **cache**.
2. Copiez dans `docker/coed` tout le contenu du ZIP : `Dockerfile`, `docker-compose.yml`, `avahi-publish` (sans extension, tel quel) et tout le dossier **coed**.
3. Créez (ou choisissez) le dossier de vos fichiers Apple II, par exemple `retro/Disk Images`, et un dossier `retro/CoGS Catalog Local` (il peut rester vide).
4. **Trouvez les vrais chemins** : clic droit sur chaque dossier > **Propriétés**. La ligne *Emplacement* donne quelque chose comme `/volume1/retro/Disk Images`. Notez-les. **Majuscules et minuscules comptent** : `Retro` n'est pas `retro`.

Votre dossier `docker/coed` doit ressembler à ceci :

```
docker/coed/
├── Dockerfile
├── docker-compose.yml
├── avahi-publish
├── cache/
└── coed/
    ├── run.py  coed.py  auth.py  prodos.py
    └── static/
```

### 4.3 Dire à CoED où sont vos dossiers

Ouvrez `docker-compose.yml` avec un éditeur de texte (sur votre ordinateur avant de copier, ou avec le paquet *Éditeur de texte*). Changez **seulement la partie gauche** (avant le `:`) des trois lignes `volumes:` :

```yaml
    volumes:
      - /volume1/retro/Disk Images:/disks          # ← votre bibliothèque
      - /volume1/retro/CoGS Catalog Local:/local   # ← Catalog Local (peut rester vide)
      - /volume1/docker/coed/cache:/cache           # ← données de CoED et cache des conversions
```

Les espaces dans les noms ne posent pas de problème. Réglez aussi `TZ=Europe/Paris` et, si vous voulez, `COGS_NAME=` (le nom que la carte affiche quand elle cherche les partages).

### 4.4 Créer le projet (Container Manager)

1. **Container Manager** > **Projet** > **Créer**.
2. *Nom du projet* : `coed` · *Chemin* : `/docker/coed` · *Source* : **Utiliser le fichier docker-compose.yml existant**.
3. **Suivant**, ignorez la page Web Station, **Terminé**.

DSM **construit l'image** (une à trois minutes la première fois : Python, ffmpeg, Pillow, numpy, et l'ACIM officiel téléchargé depuis GitHub), puis démarre le conteneur. Il redémarre tout seul avec le NAS.

### 4.5 Vérifier que ça tourne

**Conteneur** > `coed` > **Journal** (ou **Projet** > `coed` > **Journal**) doit montrer :

```
share up on port 8271
Bonjour: announcing "CoGS NAS" as _cogs-share._tcp
CoED: no account yet, open on the LAN only (create one in the Accounts tab)
CoED 1.17.0: control panel on http://192.168.x.x:8272/
```

Ouvrez **`http://IP-du-NAS:8272/`** dans un navigateur. CoED est là. 🎉

### 4.6 Vous aviez déjà le kit ACIM

Si le projet `acim` tourne déjà (le même ACIM, sans CoED) : les deux utilisent le port 8271, un seul peut tourner.

1. Container Manager > **Projet** > `acim` > **Action** > **Arrêter**, puis **Supprimer**. Cela supprime le conteneur, pas vos images disque.
2. Suivez 4.2 à 4.5. Dans `docker-compose.yml`, reprenez **les mêmes** chemins de gauche pour `/disks` et `/local`. Pour `/cache`, utilisez le nouveau dossier `/volume1/docker/coed/cache` (étape 4.2), **pas** l'ancien `docker/acim/cache`.
3. Vos catégories et le réglage d'écriture sont dans `.cim-text.cfg`, à l'intérieur de votre bibliothèque : ils sont repris tels quels.

> ⚠️ **Attention au dossier `docker/acim`.** Si, en supprimant le projet, vous cochez aussi la suppression de son dossier (ou si vous l'effacez dans File Station), son sous-dossier `cache` disparaît avec lui. Deux conséquences :
>
> * un `docker-compose.yml` qui pointe encore vers `/volume1/docker/acim/cache` ne démarre plus. Container Manager affiche **« Bind mount failed: '/volume1/docker/acim/cache' does not exist »**. Remède : créez `docker/coed/cache`, mettez `/volume1/docker/coed/cache:/cache` dans `docker-compose.yml`, puis **Projet** > `coed` > **Construire** ;
> * si vous aviez déjà créé des comptes CoED en utilisant ce cache, ils étaient dans `docker/acim/cache/coed/users.json` et sont perdus. Recréez-les : CoED redémarre en mode « aucun compte, réseau local seulement », ou utilisez `COED_ADMIN=nom:mot-de-passe`. Les conversions (sons, images) sont simplement refaites toutes seules au démarrage.
>
> Pour tout garder, copiez `docker/acim/cache` dans `docker/coed/cache` **avant** de supprimer l'ancien dossier.

---

## 5. Premiers pas

1. **Créez votre compte admin** : onglet **Comptes** > **Nouveau compte**, rôle **Admin**, un long mot de passe. Désormais tout le monde, vous compris, se connecte. (Tant qu'aucun compte n'existe, CoED ne répond que sur votre réseau local, sans mot de passe.)
2. **Branchez la carte sur le partage** : sur l'Apple II, tenez **M** à l'allumage (ou ouvrez CoGS Config) > **7** *Image/Audio Source* > **S** (recherche) > choisissez votre NAS > **B** (ou **T** pour aussi le Catalog Local). L'onglet **Carte CoGS** le redit avec votre adresse exacte.
3. **Faites un disque** : onglet **Disques** > **+ Ajouter** > **Nouvelle image ProDOS…**, nom `MES.TRUCS`, 32 Mo. Sur l'Apple : Browse Disks > **Y** > votre dossier > Return. Il se monte, inscriptible, prêt pour le Finder.
4. **Regardez-la travailler** : onglet **Journal**. Chaque bloc lu par la carte s'affiche en direct, et le voyant à côté du disque clignote.

![Nouvelle image ProDOS](docs/screenshots/fr-gs-newdisk.png)

### 5.1 Sur iPhone et iPad

CoED a aussi une mise en page faite pour les écrans tactiles. Rien à installer, rien à régler : ouvrez la même adresse (`http://IP-du-NAS:8272/`, ou votre adresse Tailscale / HTTPS de la section 7) dans Safari, et la page s'adapte toute seule. L'affichage sur ordinateur ne change pas.

<p align="center">
<img src="docs/screenshots/m-fr-iphone-8-lib.png" width="24%" alt="iPhone, style 8-bit"> <img src="docs/screenshots/m-fr-iphone-gs-newdisk.png" width="24%" alt="iPhone, style IIGS, nouveau disque"> <img src="docs/screenshots/m-fr-iphone-8-menu.png" width="24%" alt="iPhone, le menu ≡">
</p>
<p align="center"><img src="docs/screenshots/m-fr-ipad-gs-lib.png" width="60%" alt="iPad, style IIGS"></p>
<p align="center"><img src="docs/screenshots/m-fr-ipad-8-local.png" width="49%" alt="iPad: Catalogue Local en cartes"> <img src="docs/screenshots/m-fr-iphone-8-local.png" width="24%" alt="iPhone: Catalogue Local en cartes"></p>

* **iPhone** : les onglets défilent de côté sous le logo ; le bouton **≡** regroupe l'aide, la langue, la couleur du phosphore, le style et la déconnexion. Touchez un disque : **Lancer ici**, **Fiche** et **Plus** (Catalog, Télécharger, Instantané…) apparaissent dans une barre en bas de l'écran. Les explications se replient sur trois lignes : touchez-en une pour la lire en entier.
* **iPad** : la même mise en page que sur ordinateur, avec des zones à toucher plus grandes et moins de colonnes en portrait.
* **Envoyer depuis l'iPhone ou l'iPad** : **+ Ajouter** > **Depuis cet appareil…** ouvre le menu d'iOS : *Photothèque* (les photos deviennent des images Super Hi-Res pour le IIGS), *Prendre une photo*, ou *Choisir un fichier* pour l'app Fichiers (images disque, musique, téléchargements AirDrop…). Pas besoin de glisser-déposer.
* **Mettre CoED sur l'écran d'accueil** : dans Safari, bouton **Partager** > **Sur l'écran d'accueil**. Vous obtenez l'icône ED, et CoED s'ouvre en plein écran comme une app, sans les barres de Safari.
* Le double-clic n'existe pas sur un écran tactile : touchez, puis utilisez la barre du bas.

### 5.2 Fiches, versions, imports

<p align="center"><img src="docs/screenshots/fr-gs-diskcard.png" width="80%" alt="Fiche de disque : écran titre, notes, favori, versions"></p>

**La fiche de disque.** Double-cliquez un disque (sur téléphone : touchez-le, puis **Fiche**). À gauche, son **écran titre** : CoED cherche dans le disque une image Super Hi-Res (type `$C1`, 32 Ko) ou une page Hi-Res (8 Ko), d'abord celle que charge le programme de démarrage (voir 5.3), et l'affiche comme l'Apple la montre. Pas d'image sur le disque ? **Capture…** permet d'en ajouter une : une photo de votre moniteur prise avec l'iPhone convient très bien. À droite : **★ Favori** (chaque compte a les siens ; le filtre *★ Favoris* de la liste les montre), des informations sur le volume, et des **notes** que tout le monde peut lire et que les utilisateurs peuvent modifier.

**Les versions, le filet de sécurité.** La première fois de la journée que la carte écrit sur un disque (une sauvegarde de jeu, un score, un document), CoED copie d'abord le disque *tel qu'il était* dans un dossier caché `.coed-versions` de votre bibliothèque. Les 7 dernières copies de chaque disque restent (`COED_VERSIONS` change ce nombre, `0` coupe). Dans la fiche : **Télécharger** une ancienne version, ou la **Restaurer** (admins) : l'état actuel est gardé comme version avant, donc une restauration se défait aussi. **Éjectez le disque sur l'Apple II avant de restaurer** : la carte garde en cache les blocs lus récemment. **Garder une version maintenant** en fait une à la main, avant un essai.

<p align="center"><img src="docs/screenshots/fr-gs-webimport.png" width="49%" alt="Importer depuis le web"> <img src="docs/screenshots/fr-8-dos33.png" width="49%" alt="Un disque DOS 3.3, expliqué"></p>

**Importer depuis le web.** **+ Ajouter** > **Depuis le web…** dans l'onglet Disques : collez le lien direct d'un `.po`, `.2mg`, `.hdv`, `.dsk`, `.do`, ou d'un `.zip` / `.gz` qui contient des images disque, et choisissez un dossier. Le NAS le télécharge lui-même (suivez la progression au-dessus de la liste). Pour avoir un lien sur Asimov (mirrors.apple2.org.za) ou Internet Archive (archive.org > *DOWNLOAD OPTIONS*) : clic droit sur le fichier > *Copier le lien*. Un lien de **dossier** ouvre la liste de ses fichiers à cocher (voir *Asimov…* en 5.3). Un disque que la carte ne peut pas utiliser (un vrai disque DOS 3.3, par exemple) apparaît quand même dans la liste, grisé, avec la raison. Par sécurité, les adresses de votre propre réseau sont refusées, et un fichier est limité à 200 Mo (`COED_IMPORT_MAX_MB`).

**`.dsk` et `.do`.** Une image « 5,25" » de 140 Ko peut contenir deux choses très différentes. Si c'est un **disque ProDOS rangé en ordre de secteurs DOS** (très courant), CoED le réécrit en ordre ProDOS dans un `.po`, garde l'original dans la corbeille, et la carte peut le monter : cela se fait tout seul dans les 20 secondes après l'arrivée du fichier, que vous l'ayez envoyé, importé ou copié sur le NAS autrement (`COED_AUTO_CONVERT=0` coupe ; un bouton **Convertir maintenant** reste). Si c'est un vrai **disque DOS 3.3**, aucune conversion n'aide : la carte est un lecteur de blocs ProDOS et DOS 3.3 ne sait pas démarrer dessus. CoED le dit, et propose de copier les fichiers sur un disque ProDOS avec CiderPress II. Même chose pour les `.nib` et `.woz` (copies de la piste magnétique brute, souvent protégées).

**▶ En ce moment sur le IIGS.** Au-dessus de la bibliothèque, une barre liste les disques que la carte a lus ou écrits dans le dernier quart d'heure, avec un voyant en direct : vert quand elle lit, ambre quand elle écrit. Touchez un nom pour ouvrir sa fiche. L'onglet **Carte CoGS** montre la même liste en entier.

<p align="center"><img src="docs/screenshots/fr-gs-now.png" width="80%" alt="En ce moment sur le IIGS"></p>

**Un dossier par ami.** Dans **Comptes**, donnez à un compte **Utilisateur** un *Dossier perso*, par exemple `Amis/Carlos`. CoED le crée, la bibliothèque s'ouvre dessus quand Carlos se connecte (marqué *à vous*), et tout ce que Carlos ajoute (envois, disques vierges, instantanés, imports web) doit aller là. Lire et télécharger restent ouverts sur toute la bibliothèque.

<p align="center"><img src="docs/screenshots/m-fr-iphone-gs-diskcard.png" width="30%" alt="Fiche sur iPhone"> <img src="docs/screenshots/m-fr-iphone-gs-now.png" width="30%" alt="En ce moment sur le IIGS, sur iPhone"></p>

### 5.3 Essayer, Asimov, ranger, statistiques (1.4)

<p align="center"><img src="docs/screenshots/fr-8-asimov.png" width="49%" alt="Parcourir Asimov"> <img src="docs/screenshots/fr-gs-tidy.png" width="49%" alt="Ranger"></p>
<p align="center"><img src="docs/screenshots/fr-gs-plays.png" width="80%" alt="Les plus joués"></p>

**▶ Lancer ici.** Sur un disque (ou un `.dsk` que la carte ne peut pas lire), **▶ Lancer ici** ouvre par-dessus la page (il s'appelait Essayer, et ouvrait un onglet, avant la 1.29.3) **apple2js**, un émulateur d'Apple //e écrit en JavaScript par Will Scullin (licence MIT), le disque dans le lecteur 1 (disques de 140 Ko) ou sur le port disque dur (800 Ko et plus, et depuis la 1.29.2 les petits .hdv : l'émulateur les ignorait sans rien dire, CoED lui envoie donc une copie complétée à 800 Ko, votre fichier ne change pas). Il est construit dans l'image Docker à partir d'une version épinglée, donc il marche sans internet une fois construit. Le disque est copié dans la mémoire du navigateur : ce que vous sauvegardez dans l'émulateur reste dans l'onglet et ne touche jamais le NAS. Si l'émulateur n'a pas pu être construit (pas de réseau pendant la construction), CoED marche normalement et le bouton n'apparaît simplement pas. Pour construire sans l'émulateur : argument de construction `COED_EMU=0`.

**Disques IIGS et Apple /// (1.31).** Le même bouton ouvre la bonne machine : un **IIGS** pour les disques GS/OS et ProDOS 16, les programmes IIGS et les disques importés du dossier `gs` d'Asimov ; un **Apple ///** pour les disques SOS et pour ceux du dossier `iii` que CoED ne sait pas lire (un .woz protégé) ; le //e pour le reste. Une disquette qui a son propre chargeur Apple ///, comme DiagED ///, est reconnue aussi (1.32). Quand CoED se trompe, choisissez la machine sur la fiche du disque ou dans la liste de la barre du haut : CoED garde ce choix avec le disque (1.32). Le bouton de capture marche sur les trois. Ces deux machines sont **MAME**, compilé pour le navigateur par Internet Archive. Elles ne sont pas dans l'image Docker, donc rien à reconstruire : la première fois, CoED demande à un administrateur avant de télécharger la machine, une seule fois (environ 6 Mo pour l'Apple ///, 7 Mo pour le IIGS), depuis archive.org vers `cache/coed/mame`, chaque fichier étant vérifié par son SHA-256. Le téléchargement comprend la ROM de la machine, qui appartient toujours à Apple : à vous de voir si vous pouvez l'utiliser. Ensuite, tout marche sans internet.

Bon à savoir : le IIGS prend les disquettes de 140 et 800 Ko et les images de disque dur (GS/OS 6.0.1 arrive au Finder en moins d'une minute) ; cliquez son écran pour lui donner la souris, Échap pour la reprendre. L'Apple /// ne démarre que sur une disquette de 140 Ko, comme le vrai : une image WORK ou ProFile ne peut pas y démarrer. Alt gauche est la touche Pomme, Ctrl + F12 fait Reset.

**Les boutons (1.32).** Sous l'écran : **Reset**, **Pause**, **Rapide** (sans le son), **Son**, un **Clavier** à l'écran (pour les téléphones aussi) et **Plein écran**. **Choisir…** met une autre disquette dans un lecteur, depuis la bibliothèque CoED ou depuis un fichier de votre appareil, et ⏏ la retire ; appuyez sur Reset pour démarrer sur la nouvelle. La machine démarre en accéléré, puis revient à sa vraie vitesse à la première touche, au premier clic, ou toute seule. Si rien ne s'affiche, la page le dit et propose quoi essayer.

<p align="center"><img src="docs/screenshots/emu-iigs.png" width="49%" alt="Bubble Ghost dans le IIGS émulé"> <img src="docs/screenshots/emu-iii.png" width="49%" alt="DiagED /// dans l'Apple /// émulé"></p>

**Asimov…** (menu **+ Ajouter**). Ouvre Asimov (mirrors.apple2.org.za), la plus grande archive Apple II, dans CoED : raccourcis en haut (*Tout*, *Jeux*, *IIGS*, *Éducatif*, *Utilitaires*, *En français*), ▸ pour ouvrir un dossier, ▲ pour remonter, cochez des fichiers, **Importer la sélection**. CoED se souvient d'où vous étiez. Les fichiers inutilisables par la carte (`.nib`, `.woz`, texte…) sont grisés. Coller n'importe quel lien de dossier (Asimov, archive.org, un simple dossier web) dans **Depuis le web…** ouvre le même sélecteur.

**L'onglet Archives, côté Asimov (1.6).** La même archive en une seule liste, comme le Catalogue Local : nom, machine (IIGS ou 8-bit, d'après le dossier Asimov), dossier Asimov, taille, et une colonne **Carte** qui dit clairement ce que la carte peut faire de chaque fichier : **✓** monté tel quel (`.po`, `.2mg`, `.hdv`), **~** utilisable si c'est du ProDOS (CoED convertit les `.dsk` / `.do`, ouvre les `.zip` / `.gz` et les ShrinkIt `.shk` / `.sdk` / `.bxy`), **✗** pas pour la carte (`.nib`, `.woz` ; ▶ Lancer ici sait souvent les lancer). Cherchez, filtrez par machine, dossier et format, choisissez le dossier de destination, **Importer**. Asimov n'a pas de fichier catalogue, donc CoED construit la liste lui-même : un admin clique une fois **Construire la liste** (une barre de progression montre les dossiers parcourus, les fichiers trouvés et le temps restant) ; CoED parcourt les dossiers en douceur (une page à la fois avec une pause, 20 à 40 minutes environ), garde la liste dans `cache/coed/asimov.json` (quelques Mo, jamais les disques) et recommence chaque semaine.

<p align="center"><img src="docs/screenshots/fr-8-asimovlist.png" width="80%" alt="Asimov"></p>

**Ranger…** (menu **Outils**). Pour les disques du dossier où vous êtes, CoED propose une destination : le dossier Asimov d'où chacun vient (`/images/games/` donne *Jeux*), sinon des mots de son nom. Les dossiers que vous avez déjà passent avant (*Games* plutôt qu'un nouveau *Jeux*). Changez une ligne, ou laissez *(laisser ici)* ; **Ranger** crée les dossiers manquants et déplace les disques, avec leurs notes, favoris et versions. Sur l'Apple II, un disque déplacé se reprend dans *Your source* (Récents garde l'ancien chemin).

**Les plus joués, Derniers lancés.** Chaque fois que la carte se met à lire un disque après une demi-heure de silence compte pour une partie. Deux entrées du menu de filtre, **▶ Les plus joués** et **⏱ Derniers lancés**, trient la bibliothèque ainsi, et la fiche affiche *Lancé 12 fois par la carte, la dernière le…*. La fiche dit aussi d'où vient un disque importé.

**Écran titre.** L'image montrée d'abord est celle que le programme de démarrage du disque charge par son nom (CoED lit le premier fichier `.SYSTEM` et le programme `STARTUP`), puis les images à la racine du disque, puis les noms comme `TITLE`. Ce n'est pas la bonne ? **Autre image ▸** passe en revue toutes les images trouvées sur le disque ; CoED retient votre choix.


### 5.4 Firmware de la carte et Catalogue Local : à jour ? (1.5)

<p align="center"><img src="docs/screenshots/fr-gs-firmware.png" width="49%" alt="Firmware de la carte"> <img src="docs/screenshots/fr-gs-localcheck.png" width="49%" alt="Catalogue Local comparé à a2cogs.com"></p>

**Firmware de la carte.** Chaque requête de la carte CoGS dit quel firmware elle fait tourner (son *User-Agent*, `CoGS/1.51 … id/…`). CoED le note pour chaque carte (par l'identifiant de la carte, le même que sur sa page About), le garde d'un redémarrage à l'autre, et le compare au dernier firmware publié sur a2cogs.com (lu une fois par jour dans la documentation de la carte). L'onglet **Carte CoGS** montre chaque carte, sa version, et soit *à jour*, soit **★ la 1.52 est sortie**, avec la marche à suivre : sur l'Apple II, *CoGS Config > 0 About / Update > U*, choisir la version, Return. CoED ne met jamais la carte à jour lui-même. Tant qu'une carte n'a pas lu de disque sur ce partage, CoED ne peut pas connaître sa version. Tant qu'a2cogs.com n'a pas répondu une fois, la dernière version affichée est celle de la documentation avec laquelle CoED a été construit.

**Catalogue Local.** Toutes les 6 heures, CoED récupère le catalogue a2cogs (le même `catalog-all.json` que lit la synchro d'ACIM) et le compare à la copie sur votre NAS : nouveaux titres, images à télécharger, titres retirés. L'onglet **Catalogue Local** dit *✓ À jour avec a2cogs.com* ou **★ a2cogs.com a du nouveau : 3 titres nouveaux, 4 images à télécharger**, avec leurs noms ; **Synchroniser** les rapatrie. *Vérifier maintenant* fait les deux vérifications d'un coup. Les deux apparaissent aussi en ★ discrète dans la barre d'état, pour les admins, et `COED_UPDATE_CHECK=0` les coupe.

### 5.5 Jaquettes et mosaïque (1.7)

<p align="center"><img src="docs/screenshots/fr-gs-mosaic.png" width="49%" alt="La mosaïque des jaquettes"> <img src="docs/screenshots/fr-8-covercard.png" width="49%" alt="Une fiche avec sa jaquette"></p>

Le catalogue a2cogs.com donne à beaucoup de jeux une **jaquette** : la vraie boîte, déjà convertie en image Super Hi-Res pour le IIGS. CoED compare les noms de vos disques (et leurs noms de volume ProDOS) à ce catalogue et, quand l'un correspond, garde la jaquette sur le NAS (`cache/coed/covers/`, 32 Ko chacune). Il cherche quelques disques à la fois en arrière-plan, et **Chercher** dans une fiche cherche tout de suite. Le catalogue vient de votre copie du Catalogue Local quand il y en a une (aucun accès réseau), sinon d'a2cogs.com, au plus une fois par jour ; les jaquettes sont celles qu'a2cogs sert déjà à toutes les cartes CoGS.

* **▦ Mosaïque** (onglet Disques, en haut à droite) montre la bibliothèque en mur de boîtes. L'image choisie sur la fiche passe d'abord, puis la jaquette, puis l'image trouvée ailleurs (ci-dessous), sinon le nom. Un clic sélectionne, un double-clic ouvre la fiche. **☰ Liste** revient à la liste.
* La **fiche** montre d'abord la boîte ; **Écran titre** bascule sur l'image trouvée dans le disque.
* **Jaquette sur le IIGS** copie la boîte dans un dossier `Covers` de votre bibliothèque, au nom du disque. ACIM associe les images aux disques par leur nom : la carte la montre alors comme boîte du disque dans Browse Disks. Rien n'est copié si vous ne cliquez pas. `COED_COVERS=0` arrête la recherche en arrière-plan.

**Pas de jaquette ? CoED cherche ailleurs (1.27).**

<p align="center"><img src="docs/screenshots/fr-pro-pictures.png" width="49%" alt="La mosaïque avec les écrans titres trouvés"> <img src="docs/screenshots/fr-pro-pick.png" width="49%" alt="Choisir une image"></p>

Pour un disque sans jaquette a2cogs, CoED essaie dans cet ordre et garde la première image trouvée (`cache/coed/pictures/`) :

1. **le disque lui-même**, si une image est clairement l'écran titre : le programme de démarrage la charge, ou son nom dit TITLE, INTRO, COVER… CoED lit le Hi-Res, le Double Hi-Res et le Super Hi-Res, simple ou compressé (PackBytes, Apple Preferred, Paintworks, 3 200 couleurs). Il lit aussi les disquettes **DOS 3.3**, même celles que les disques « PRODOS (4am pack) » d'Asimov contiennent entières dans un fichier `SIDE.A` ;
2. **Total Replay** (les projets [4cade](https://github.com/a2-4am/4cade) et [4sports](https://github.com/a2-4am/4sports) de 4am) : l'écran titre de 610 jeux 8 bits, souvent la boîte et une vue du jeu. CoED connaît la liste des noms et prend chaque image sur GitHub seulement pour un jeu que vous avez ;
3. **What is the 2gs?** : la photo de la boîte, si vous avez construit cette liste (onglet Archives) ;
4. **Internet Archive** : l'écran du titre dans sa bibliothèque Apple II, utile pour les **applications** et les logiciels éducatifs ;
5. le disque encore : une autre image qu'il contient.

**🖼 Choisir une image…**, sur la fiche, montre tout ce que ces sources ont. Le champ de recherche accepte un autre titre, pour un disque au nom peu clair. L'image cliquée devient celle du disque, sur la fiche, dans la mosaïque et dans CoED sur le IIGS ; **Retirer** revient en arrière. Le nom doit correspondre : un disque nommé « DISK1 » ne trouvera rien tout seul. Les requêtes sortent seulement, et n'envoient que le titre cherché.

### 5.6 Compilations : plein de jeux sur un seul disque (1.8)

<p align="center"><img src="docs/screenshots/fr-gs-compile.png" width="80%" alt="Créer une compilation de jeux"></p>

**Compilation…** (onglet Disques, menu **+ Ajouter**) réunit des jeux ProDOS de votre bibliothèque sur **un seul disque dur `.hdv`** de 32 Mo au plus. On le monte une fois sur la carte et tous les jeux sont là.

1. Il faut **ProDOS 2.4** quelque part dans la bibliothèque (un disque master ProDOS 2.4.x d'Asimov, dossier `images/masters/prodos`). Il fournit les blocs de démarrage et son menu intégré, **Bitsy Bye**. Si CoED n'en trouve pas, la fenêtre le dit et propose un bouton qui ouvre l'onglet Archives dessus.
2. Cochez les jeux. Seuls les disques qui contiennent des fichiers et un programme `.SYSTEM` peuvent être cochés ; la colonne de droite dit ce que chacun lancera. La barre montre le remplissage des 32 Mo.
3. Nommez le volume et cliquez **Créer le disque**. Le fichier va dans un dossier `Compilations` (ou votre dossier personnel). Les disques d'origine ne changent pas.

Sur l'Apple II, démarrez la compilation : ProDOS 2.4 ouvre Bitsy Bye sur une liste de dossiers, un par jeu. Entrez dans l'un avec **Return**, choisissez le programme `.SYSTEM`, et le jeu démarre. Quittez le jeu (ou Ctrl-Reset) pour revenir au menu.

**Ce qui marche, honnêtement :** la plupart des jeux ProDOS 8, qui chargent leurs fichiers depuis leur propre dossier. **Ce qui ne marche pas :** les jeux GS/OS (ils veulent être le disque de démarrage), les disques protégés ou qui démarrent sans fichiers, et le jeu occasionnel qui exige son propre nom de volume. CoED écrit lui-même le volume ProDOS, bloc par bloc, d'après le ProDOS 8 Technical Reference ; tout a été vérifié en relisant chaque fichier octet par octet, mais pas encore sur un vrai IIGS.

### 5.7 Guide de premier démarrage (1.9)

<p align="center"><img src="docs/screenshots/fr-gs-guide.png" width="80%" alt="Le guide de premier démarrage, coché en direct"></p>

Le jour où la carte arrive, ouvrez l'onglet **Carte CoGS** (ou cliquez *La carte arrive ? Guide de premier démarrage* sous les compteurs). Sept étapes mènent du carton au premier jeu : installer la carte (slot 7, prise Ethernet vers le clavier), régler le slot du IIGS sur Your Card, rejoindre le réseau (Wi-Fi 2,4 GHz ou Ethernet), ce NAS comme source, le premier jeu, le firmware, les sauvegardes. Elles suivent le manuel de la carte CoGS. **Les coches se mettent toutes seules** : CoED voit la première requête de la carte (avec sa version de firmware), puis sa première lecture de disque, et compare le firmware avec le dernier publié sur a2cogs.com. La page se rafraîchit toutes les 5 secondes : laissez-la ouverte sur un portable à côté de l'Apple II.

### 5.8 Sauvegarde automatique (1.9)

Vos parties sauvegardées et vos scores vivent dans les images disque. **Sauvegarde…** (onglet Disques, admin) active une copie de chaque disque **modifié par la carte**, toutes les 10 minutes, quand elle n'y a plus écrit depuis 5 minutes (ou de toute la bibliothèque, si vous préférez). Le dossier de sauvegarde reprend la bibliothèque en fichiers simples : **Hyper Backup** de Synology peut en garder l'historique (versions, autre disque, cloud). Ajoutez ce dossier à une tâche Hyper Backup.

* Dossier par défaut : `coed-backup` dans le dossier cache de CoED, soit `docker/coed/cache/coed-backup` sur le NAS. Rien à changer dans docker-compose.yml.
* Un autre dossier du NAS : ajoutez sous `volumes:` une ligne comme `- /volume1/Backup/coed:/backup`, reconstruisez, puis choisissez `/backup` dans la fenêtre.
* **Sauvegarder maintenant** lance un passage tout de suite. Le dossier ne peut pas être dans la bibliothèque (la carte verrait les copies).

### 5.9 Doublons (1.10)

<p align="center"><img src="docs/screenshots/fr-gs-dupes.png" width="80%" alt="La fenêtre des doublons"></p>

**Doublons…** (onglet Disques, menu **Outils**) range vos disques en trois listes, de la plus sûre à la plus large :

* **Copies identiques** : les mêmes octets, quels que soient les noms (CoED compare un SHA-1 de chaque fichier, seulement entre fichiers de même taille). Les copies en trop sont cochées ; la plus ancienne est gardée.
* **Même jeu, contenu différent** : même nom, autres octets. Souvent un disque avec vos sauvegardes, une autre version ou un autre crack : rien n'est coché. Le « Disk 1 » et le « Disk 2 » d'un jeu ne sont jamais confondus.
* **Aussi en ligne** : les disques dont le nom est dans le catalogue a2cogs (la carte peut les démarrer depuis Browse Disks sans copie ici) ou sur Asimov. Gardez votre copie si vous y sauvegardez des parties : les disques a2cogs en ligne sont en lecture seule.

Les disques cochés vont à la **corbeille** (admin) : rien n'est perdu tant qu'elle n'est pas vidée.

### 5.10 Liste de souhaits (1.10)

<p align="center"><img src="docs/screenshots/fr-gs-wishes.png" width="80%" alt="La liste de souhaits avec deux titres trouvés"></p>

Notez les jeux que vous cherchez : **☆** sur une ligne de l'onglet Archives (CoED propose un titre court, comme *The Locksmith* pour *006a - The Locksmith 5.0.dsk*, pour que toutes les versions comptent), ou **☆ Souhaits** pour en taper un. CoED guette la liste d'Asimov (chaque semaine) et le catalogue a2cogs. Une **★** s'allume dans la liste et sous les compteurs quand un fichier que la carte monte tel quel (`.po`, `.2mg`, `.hdv`) apparaît alors qu'il n'y était pas au moment du souhait, ou quand le catalogue a2cogs a le titre. **Importer** le récupère ; **Vu** éteint l'étoile.

### 5.11 Mode soirée pour la télé (1.10)

<p align="center"><img src="docs/screenshots/en-8-party.png" width="49%" alt="Mode soirée, style Apple //e"> <img src="docs/screenshots/fr-gs-party.png" width="49%" alt="Mode soirée, style IIGS"></p>

**📺 Soirée** (onglet Disques, menu **Outils**) remplit l'écran avec ce que joue le IIGS en ce moment : la boîte (ou l'écran titre, ou votre photo), le nom en grand, si la carte lit ou sauvegarde, et combien de fois le jeu a été lancé. En bas, les jeux les plus joués et l'heure. Quand rien ne tourne, il fait défiler vos boîtes. Mettez un portable ou le navigateur d'une télé connectée sur `http://<NAS>:8272/#party` : il s'ouvre directement dans ce mode, et l'écran reste allumé quand le navigateur le permet. **Esc** ou **✕** pour revenir.


### 5.12 Disque du jour (1.11)

<p align="center"><img src="docs/screenshots/fr-gs-daily.png" width="80%" alt="Le disque du jour au-dessus de la bibliothèque"></p>

Au-dessus de la bibliothèque, CoED tire **un disque qui démarre et que la carte n'a jamais lancé** (quand tout a été joué : un des moins joués). Il reste le même toute la journée, avec sa boîte ou son écran titre, son année, son éditeur et son genre. **Fiche** ouvre sa fiche, **▶ Lancer ici** le lance dans le navigateur, **📲 À jouer sur l'Apple II** le met dans la liste *à jouer* (5.15), **↻ Un autre** retire au sort, **✕** le masque jusqu'à demain.

**Pour découvrir (1.14).** Une fois vos propres disques passés, **↻ Un autre** continue avec des titres que vous n'avez pas encore : les disques qui démarrent de votre copie **CoGS Catalog Local** (déjà sur la carte, dans *Browse Catalog Local* : rien à importer) et, mélangés, des titres des archives que CoED a listées (What is the 2gs?, Asimov, Brutal Deluxe ; seulement ce que la carte peut monter, tel quel ou après conversion par CoED). Pour ceux-là, **⇩ Importer** télécharge le disque dans la bibliothèque, **Sa page** ouvre sa page sur What is the 2gs?, **☆** l'ajoute aux souhaits. Une quarantaine de nouveautés par jour, les mêmes toute la journée. Construisez d'abord la liste d'une archive (onglet Archives) pour y voir ses titres.

### 5.13 Fiches de jeu : année, éditeur, genre, manuel (1.11)

<p align="center"><img src="docs/screenshots/fr-gs-sheet.png" width="80%" alt="Une fiche avec sa partie jeu, son manuel et ses captures d'émulateur"></p>

Chaque fiche de disque gagne une partie **Fiche du jeu**. CoED remplit lui-même l'**année**, l'**éditeur** et le **genre** quand il le peut, d'après le nom du fichier et le fichier Asimov du même nom (Asimov écrit souvent les noms à la manière TOSEC, *Titre (1984)(Broderbund).dsk*, et range les jeux par genre). Une valeur devinée porte la mention *(deviné)* : corrigez et **Enregistrer**, votre valeur l'emporte ensuite.

**📖 Manuel** : CoED parcourt aussi le dossier `documentation/` d'Asimov (une fois, un admin clique **La construire**, puis chaque semaine, au même rythme tranquille que les images) et liste les PDF et textes dont le nom contient celui du jeu. **Le lien** l'ouvre sur Asimov ; **Garder sur le NAS** le télécharge dans `cache/coed/manuals/` et le lie au disque, pour qu'il s'ouvre même quand Asimov est lent. Requêtes sortantes uniquement.

### 5.14 📸 Captures dans l'émulateur (1.11)

<p align="center"><img src="docs/screenshots/emu-capture.png" width="70%" alt="Le bouton de capture sur l'émulateur"></p>

Dans **▶ Lancer ici**, le bouton **📸 Capturer l'écran** est dans la barre du haut (en bas à droite quand l'émulateur est dans son propre onglet). Un appui garde l'écran de l'émulateur en PNG dans la fiche du disque (**Captures de l'émulateur**, les 12 dernières) et, si la fiche n'a pas encore d'image à elle, en fait son image. Si elle en a une, CoED demande avant de la remplacer (1.29.3). Les disquettes que la carte CoGS ne peut pas monter (DOS 3.3, .woz...) ont aussi une fiche, pour leur image et leurs notes. Sous chacune, **Photo** en fait l'image de la fiche (celle que montrent la mosaïque et le mode soirée), **✕** la supprime. Les fichiers de l'émulateur ne sont pas modifiés : CoED ajoute le bouton en servant la page. Il faut un compte utilisateur (les invités regardent, sans capturer).

### 5.15 À jouer, depuis l'iPhone (1.11)

<p align="center"><img src="docs/screenshots/m-fr-iphone-next.png" width="32%" alt="La liste à jouer sur iPhone"> <img src="docs/screenshots/fr-gs-next.png" width="60%" alt="La fenêtre à jouer"></p>

D'abord la version honnête : **la carte ne se pilote pas de l'extérieur**. C'est l'Apple II qui choisit ses disques, et CoED n'ouvre rien sur le réseau pour essayer. Ce que CoED peut faire, c'est préparer le choix. **📲 À jouer** (onglet Disques, ou **📲 À jouer sur l'Apple II** dans une fiche ou sur le disque du jour) met jusqu'à 8 disques dans une liste. Sur votre partage, la carte montre alors une catégorie **> A JOUER** en tête : sur l'Apple II, **Browse Disks**, **Y**, **> A JOUER**, **Return** sur le jeu. On choisit depuis le canapé sur l'iPhone, on lance sur le IIGS sans chercher.

La carte lit la liste des catégories une fois par session : si **> A JOUER** n'apparaît pas, rechoisissez la source (touche **7**) ou redémarrez l'Apple II. Une fois utilisée, la ligne reste, même vide, pour ne jamais manquer.

### 5.16 Musique pour le IIGS : playlists et radios (1.11)

<p align="center"><img src="docs/screenshots/fr-gs-music.png" width="49%" alt="Playlists et radios"> <img src="docs/screenshots/fr-gs-playlist.png" width="49%" alt="Modifier une playlist"></p>

**♫ Playlists et radios…** (onglet Sons & Images). Une **playlist** est une liste de morceaux du NAS dans l'ordre que vous voulez (touchez un morceau pour l'ajouter, ▲ ▼ pour le déplacer). Chacune devient une catégorie de votre partage sur le IIGS : **CoGS Config**, Browse Audio, **Y**, **PL** *nom*, et les morceaux arrivent dans votre ordre (marquez-les et **Return** les joue à la suite).

**Radios** : un nom et l'adresse du flux (MP3, http ou https). La carte demande la liste des radios au partage quand on appuie sur **R** dans le hub audio ; ACIM répond une liste vide, CoED répond la vôtre. Le NAS ne fait que donner la liste ; c'est la carte qui écoute la radio, directement sur Internet. *Pas encore essayé sur une vraie carte : si une radio ne joue pas, essayez son adresse en `http://`.*

### 5.17 Le mur de la semaine (1.11)

<p align="center"><img src="docs/screenshots/fr-gs-wall.png" width="80%" alt="Le mur de la semaine"></p>

**🏆 Mur…** (onglet Disques, menu **Outils**) : qui a joué à quoi cette semaine (ou ce mois-ci). Une **partie**, c'est la carte qui démarre un disque qu'elle n'avait pas lu depuis 30 minutes ; une **sauvegarde**, c'est la carte qui réécrit sur un disque après 30 minutes de calme (une partie gardée, un score, un niveau). Les jeux les plus joués reçoivent 🥇 🥈 🥉, chaque carte est listée avec ses parties et sauvegardes (un admin peut la **Nommer**, « IIGS salon »), puis viennent les derniers événements. Tout reste sur le NAS, dans `cache/coed/more.json`.

### 5.18 Les archives Brutal Deluxe (1.11)

<p align="center"><img src="docs/screenshots/fr-gs-bdx.png" width="80%" alt="L'onglet Archives réglé sur Brutal Deluxe"></p>

L'onglet **Archives** (ex-Asimov) a un sélecteur : **Asimov** ou **Brutal Deluxe**. Brutal Deluxe (brutaldeluxe.fr) conserve trois grandes collections : **IIGS** (les collections GS), **France** (environ 150 éditeurs français, un dossier chacun) et **Underground** (environ 100 groupes de crackers et de démos). Même fonctionnement qu'Asimov : un admin clique **Construire la liste** une fois, CoED parcourt les dossiers en douceur (requêtes sortantes uniquement, rien n'est ouvert sur le NAS), garde la liste dans `cache/coed/brutaldeluxe.json` et repasse chaque semaine. Le menu des dossiers filtre par collection (▸ France) ou par éditeur ou groupe ; **Importer** télécharge dans le dossier choisi.


### 5.19 What is the 2gs? et l'Apple II Documentation Project (1.13)

<p align="center"><img src="docs/screenshots/fr-gs-w2gs.png" width="49%" alt="L'onglet Archives réglé sur What is the 2gs?"> <img src="docs/screenshots/fr-gs-a2doc.png" width="49%" alt="L'onglet Archives réglé sur le Doc Project"></p>

Deux boutons de plus dans l'onglet **Archives** :

* **What is the 2gs?** (whatisthe2gs.apple2.org.za) présente les logiciels du IIGS un par un : année, éditeur, scan de la boîte, souvent le manuel en PDF, et une archive **2image** (un `.zip` qui contient un `.2mg` : CoED l'ouvre à l'import, la carte monte le `.2mg`). CoED lit les pages de catégories, puis la page de chaque titre, une à la fois avec une pause (15 à 30 minutes la première fois), et repasse chaque semaine. Le menu des dossiers filtre par Jeux, Applications ou Éducatif, ou par catégorie. Un disque importé d'ici reçoit tout seul son **année, son éditeur, son genre et son manuel** dans sa fiche de jeu, un lien vers sa page, et **Boîte comme photo** télécharge le scan de la boîte comme photo de la fiche.
* **Doc Project** : l'Apple II Documentation Project (sur le miroir mirrors.apple2.org.za) rassemble manuels, livres, schémas et notices de cartes. Il publie la liste de tous ses fichiers (`index.txt`) : CoED lit ce seul fichier au lieu de parcourir les dossiers, en une minute environ. **Ouvrir** lit un document dans le navigateur, depuis le miroir ; les quelques images disque qu'il contient s'importent. Les manuels dont le nom contient celui d'un de vos jeux apparaissent aussi dans sa fiche (5.13).

Mêmes règles qu'Asimov : requêtes sortantes uniquement, rien n'est ouvert sur le NAS, les listes restent dans `cache/coed/whatisthe2gs.json` et `cache/coed/a2docproject.json`.

### 5.20 Chercher partout (1.15)

<p align="center"><img src="docs/screenshots/fr-ii-everywhere.png" width="80%" alt="L'onglet Archives réglé sur Partout"></p>

Le premier bouton de l'onglet **Archives**, **🔎 Partout**, cherche dans **toutes les listes à la fois** : Asimov, Brutal Deluxe, What is the 2gs?, le Doc Project et votre copie **CoGS Catalog Local**. Tapez au moins deux lettres ; la colonne **Source · dossier** dit d'où vient chaque réponse, et le menu des dossiers filtre par source. Les titres qui commencent par votre mot viennent en premier. **Importer** et **☆** marchent comme d'habitude, les documents s'**Ouvrent** dans le navigateur, et un titre du CoGS Catalog Local indique **Sur la carte** (il est déjà dans *Browse Catalog Local*). **✓ déjà chez vous** marque un titre que votre bibliothèque a déjà.

La recherche lit seulement les listes déjà construites sur le NAS : rien ne part sur Internet pendant que vous tapez. Une liste pas encore construite est nommée au-dessus des résultats ; ouvrez le bouton de cette archive pour la construire.

### 5.21 Archives ShrinkIt et « Ma copie » (1.16)

**Les archives ShrinkIt s'ouvrent toutes seules.** Beaucoup de logiciels d'Asimov et du IIGS sont en `.shk`, `.sdk` ou `.bxy` (ShrinkIt, le zip de l'Apple II). La carte ne sait pas les lire, alors CoED les décompresse sur le NAS, d'où qu'elles viennent (envoi, glisser-déposer, **Depuis le web…**, **Importer** dans l'onglet Archives, fichier copié à la main dans la bibliothèque), en quelques secondes :

* un **disque** archivé (un `.sdk`, ou un élément « Disk » dans un `.shk`) redevient un `.po`, bloc pour bloc ;
* des **fichiers** archivés sont rangés sur un **nouveau disque ProDOS** (`.po`, 140 Ko, 800 Ko ou plus selon le besoin), avec leurs dossiers, types, aux types, dates et **forks de ressources** : GS/OS les voit comme si ShrinkIt les avait restaurés. Ce disque ne démarre pas tout seul : montez-le à côté de votre disque système.

L'archive part à la corbeille. CoED lit le LZW/1, le LZW/2 (tous les ShrinkIt), le deflate et le bzip2 (NuLib2), en Python pur, rien à installer. Une archive qu'il ne sait pas ouvrir reste dans *Ignorés* avec la raison (CiderPress II prend alors le relais). Dans l'onglet Archives, ces fichiers affichent maintenant **~** au lieu de ✗.

**Ma copie.** Les disques de la bibliothèque commune et du CoGS Catalog Local sont les mêmes pour tout le monde : la partie sauvegardée ou le meilleur score d'un ami atterrit sur le disque de tous. **Ma copie** (menu **Plus** d'un disque sélectionné, et un bouton sur chaque ligne du CoGS Catalog Local) copie le disque dans **votre dossier perso** (ou `Copies` pour un compte qui n'en a pas). Sur la carte, il est sous **Y (Your source)** ; les sauvegardes et scores que la carte y écrit ne sont qu'à vous. L'interrupteur **Writable** du partage doit être allumé pour que la carte puisse sauvegarder.

**Remplacer un disque est sans risque.** La carte garde les blocs déjà lus dans son cache en mémoire flash, rangés d'après la date du fichier (le `Last-Modified` envoyé par le partage). CoED s'assure qu'un disque remplacé sur place (envoi par-dessus, version restaurée) reçoit toujours une nouvelle date, même dans la même seconde : la carte va chercher les nouveaux blocs au lieu de servir les anciens.

### 5.22 Quel Apple II, dépannage, activité en direct (1.17)

**Pour quel Apple II est un disque.** CoED regarde dans chaque disque et l'écrit après le nom : **IIGS** (un disque GS/OS, ou seulement des programmes IIGS), **8 bits** (ProDOS 8 avec un programme : tous les Apple II qui ont assez de mémoire, ][+ compris) ou **//e enh.** (ProDOS 2.0, qui demande un //e amélioré, un IIc ou un IIGS). Un disque de données n'affiche rien. Le menu de filtre de l'onglet Disques a **Pour //e et ][+** et **IIGS seulement** : pratique pour les amis qui ont une machine 8 bits. C'est lu sur le disque lui-même, donc un jeu qui demande 128 Ko ou une souris n'est pas repéré ; l'onglet CoGS Catalog Local montre déjà la machine qu'a2cogs donne à chaque titre.

**Si ça coince.** Le guide de premier démarrage (onglet Carte CoGS) se termine par les pannes que les propriétaires rencontrent le plus, d'après le manuel CoGS : pas de menu avec M (une CFFA3000 prend cette touche, utilisez C ; sur un //e ou un ][+ la carte ne démarre que depuis le slot de contrôleur de disque le plus haut, ou `PR#n`), le Wi-Fi (2,4 GHz, pas de WPA3 seul), une pause ou une erreur de lecture en plein démarrage (le partage ne répondait plus : sur un Synology, la mise en veille des disques est la cause habituelle), les titres IIGS sur une machine 8 bits, `system error $0201`, les disques montés mais absents du bureau, les programmes qui veulent une Uthernet, et le Support Snapshot à envoyer pour demander de l'aide.

**Activité en direct.** Sous le guide, un encadré montre ce que la carte demande au NAS, seconde par seconde : un graphique de la dernière minute, le débit, les demandes par seconde, le temps de **réponse du NAS** (habituel, le pire une fois sur vingt, maximum), le **rythme de la carte** (l'écart habituel entre deux de ses demandes pendant un chargement), et les dernières demandes. Il dit ensuite quel côté semble lent : un NAS qui a mis plus de 2 secondes (ses disques qui se réveillent), ou un NAS qui répond tout de suite pendant que la carte demande lentement (son Wi-Fi, ou l'Apple II lui-même). CoED ne voit que le côté NAS : il ne peut pas mesurer le signal Wi-Fi de la carte. Tout reste en mémoire ; rien n'est écrit sur le disque.

### 5.23 CoED sur l'Apple II lui-même : COED.SYSTEM (1.18)

<p align="center"><img src="docs/screenshots/fr-a2-title.png" width="49%" alt="Écran titre de COED.SYSTEM"> <img src="docs/screenshots/fr-a2-menu.png" width="49%" alt="Menu"><br>
<img src="docs/screenshots/fr-a2-list.png" width="49%" alt="Bibliothèque"> <img src="docs/screenshots/fr-a2-sheet.png" width="49%" alt="Fiche de jeu"></p>

Un vrai programme Apple II, **COED.SYSTEM**, pour parcourir CoED depuis la machine, sans téléphone ni ordinateur : la bibliothèque de A à Z, les dossiers, **vos favoris**, **À JOUER**, les **fiches de jeu** (année, éditeur, genre, machine, nombre de lancements, votre note), le **disque du jour**, la recherche, les derniers arrivés et les plus joués. **Return** sur « Démarrer ce disque » et la carte démarre le jeu tout de suite. Il tourne sur **][+, //e et IIGS** (en 40 colonnes, en majuscules sur un ][+) et ne montre à chaque machine que les disques qu'elle peut lancer.

**Où le trouver.** CoED range tout seul une disquette **« CoED Apple II.po »** (140 Ko) à la racine de la bibliothèque : sur l'Apple II, Browse Disks, choisissez-la, Return. Pour une **vraie disquette 5,25"**, onglet **Carte CoGS**, encadré **CoED sur l'Apple II**, **Télécharger la disquette COED.po**, puis écrivez-la avec ADTPro (ou copiez-la sur un Floppy Emu). Elle contient ProDOS 2.4.3, COED.SYSTEM, et COED.CFG avec l'adresse du NAS. Rien à faire pour ProDOS : la première fois, le NAS télécharge une seule fois la disquette officielle ProDOS 2.4.3 depuis le dépôt de versions du projet ProDOS-8 sur GitHub (une version fixe, vérifiée par son empreinte SHA-256) et la garde dans son dossier cache. Si ce téléchargement est impossible, CoED prend ProDOS 2.4 sur un disque de votre bibliothèque. Si vous la supprimez, CoED ne la remet pas.

**80 colonnes.** Avec une carte 80 colonnes (//e avec carte étendue, IIc, IIGS), COED.SYSTEM passe en 80 colonnes après l'écran titre : une barre en haut avec le **chemin** (Menu > Bibliothèque > Fiche), une **fenêtre encadrée**, des **choix numérotés** (tapez <kbd>1</kbd> à <kbd>9</kbd> pour aller droit au choix), et des listes en colonnes : titre, année, éditeur, machine, nombre de lancements. Les cadres sont en MouseText sur un //e amélioré, un IIc ou un IIGS, en caractères simples sur un //e non amélioré. Sans carte 80 colonnes (ou sur un ][+), tout reste en 40 colonnes. Le menu propose **Écran en 40 colonnes** pour revenir en 40, et la disquette s'en souvient.

**Démo sans carte (1.23).** Sur un Apple II sans carte CoGS (un Apple IIc, ou avant l'arrivée de la carte), l'écran titre propose **D : voir la démo**. Le programme montre alors de vraies pages de CoED, que le NAS a écrites sur la disquette en la fabriquant (menu, bibliothèque, dossiers, favoris, fiches, disque du jour), en français ou en anglais, en 40 ou 80 colonnes, avec le même code d'affichage qu'avec la carte. Rien ne démarre et rien ne change : les pages sont une photo de votre bibliothèque le jour où la disquette a été faite, et une page absente de la photo dit qu'elle viendrait par la carte.

**Barres lisibles et accents français (1.23.2, 1.23.3).** Testé sur un vrai Apple IIc. Avec MouseText (//e enhanced, IIc, IIGS), les lignes du haut et du bas sont en texte normal, et la barre de sélection montre majuscules et minuscules. Beaucoup de machines françaises ont un jeu de caractères français, qui dessine `]` en `§`, `{` en `é`, `@` en `à`, etc. Les pages n'utilisent donc jamais ces caractères. En échange, le menu a un choix **Accents** (en français, sur //e et IIc). Activez-le si votre Apple a le jeu français : à, ç, é, è et ù s'affichent alors pour de vrai. Laissez-le désactivé avec un jeu américain, où ils deviendraient des crochets. Le choix est gardé dans `COED.CFG` (`ACC=1`). Les majuscules restent sans accent, car le jeu n'en a pas.

**edlib, pour les autres applis ED (1.25).** Le dossier [edlib/](edlib/README.md) contient la petite bibliothèque qui trouve la carte CoGS et lui parle, ainsi qu'à CoED. Elle s'utilise en 6502 pur ou en C cc65. Elle reprend aussi l'allure commune des applis ED (l'en-tête `]CoED` avec son curseur, les lignes pleines, les accents français) et un test de carte prêt à l'emploi, `COGSTEST.SYSTEM`, qu'une autre appli comme DiagED-II peut reprendre.

**Écrans titres (1.28).** Sur un Apple de 128 Ko (//e enhanced ou //e avec carte 80 colonnes étendue, IIc, IIGS), la fiche d'un jeu propose **Voir l'écran titre** quand CoED a une image pour lui (celle trouvée par la 1.27, ou choisie sur la fiche du disque). Le NAS la transforme en page Hi-Res, l'Apple l'affiche en plein écran, et une touche ramène la fiche. La page Hi-Res est l'endroit où tourne COED.SYSTEM lui-même : l'image passe donc par la mémoire auxiliaire, le programme s'écarte un instant et revient intact. Pour cela, le disque virtuel /RAM est débranché (il est vide après le démarrage de la disquette COED). La disquette démo emporte jusqu'à trois écrans titres, compressés, pour que la démo les montre aussi. Un ][+ ou un //e de 64 Ko n'a pas ce choix.

**Vraies disquettes (1.26).** Le menu a un choix **Vraies disquettes** (et chaque fiche d'un disque de 140 Ko ou 800 Ko a **Ecrire sur une vraie disquette**). Tout passe par la carte CoGS, sans PC ni câble série.

* **Écrire** : choisissez un disque de la bibliothèque, puis le lecteur. L'Apple dit ce que contient la disquette déjà dans le lecteur et attend votre accord, car **tout ce qu'elle contient est effacé**. Il écrit piste par piste, relit et compare. Une disquette 5,25" vierge se formate d'abord : touche <kbd>F</kbd>. La liste montre aussi les disques **DOS 3.3** en .dsk ou .do, que la carte ne sait pas démarrer mais qu'un vrai lecteur lance très bien.
* **Archiver** : donnez un nom (ou gardez celui du volume), mettez la disquette, et elle arrive dans le dossier **Disquettes** de la bibliothèque (dans votre dossier personnel si votre compte en a un) : en .po pour ProDOS et les autres formats, en .dsk pour DOS 3.3. L'Apple ne fait que la lire. Un bloc illisible est essayé trois fois, puis remplacé par des zéros, et la note du disque donne la liste des blocs perdus.
* **Lecteurs** : 5,25" (35 pistes, 16 secteurs) et 3,5" de 800 Ko. Les disques durs, le disque RAM et les disques de la carte ne sont jamais proposés. Un compte **guest** peut écrire une disquette, mais pas archiver.
* **Limites** : les disquettes protégées contre la copie et les disquettes à 13 secteurs ne se lisent pas ainsi. Il faut la carte, donc pas d'Apple IIc. Refaites la disquette COED (elle passe en 1.1) : une ancienne n'a pas ce choix. Vérifié dans un émulateur, formatage compris (chaque octet au cycle près), **pas encore avec un vrai lecteur ni une vraie carte** : commencez par une disquette sans valeur.

**Règles de la carte (1.21.1).** COED.SYSTEM suit le [SDK CoGS](https://github.com/rperissi/cogs-sdk) officiel (1.0, MIT) pour tout ce qu'il dit à la carte. Il trouve la carte avec le test de présence du SDK (sur un IIGS, réglez le slot sur **Your Card** dans le Tableau de bord). Avant tout, il vérifie que rien ne joue en fond (arrêtez d'abord la radio ou la musique), que la carte fait HTTP et que son micrologiciel est en **1.32 ou plus** (sinon il vous demande de mettre la carte à jour depuis son propre menu). Si une réponse se perd, **Réessayer** resynchronise la carte comme le décrit la Technical Reference, sans la réinitialiser. Démarrer un disque change ce que la carte garde dans son lecteur 1, comme Browse Disks : COED.SYSTEM le dit maintenant et attend **Oui, démarrer**.

<p align="center"><img src="docs/screenshots/fr-a2-80-list.png" width="49%" alt="Bibliothèque en 80 colonnes"> <img src="docs/screenshots/fr-a2-80-sheet.png" width="49%" alt="Fiche en 80 colonnes"></p>

**Avec des comptes.** Dans le même encadré, chacun crée son **code Apple II** (4 à 8 chiffres). Sur l'Apple, tapez votre nom de compte puis ce code, une seule fois : la disquette garde un jeton dans COED.CFG (sur une disquette protégée en écriture, il faudra le retaper à chaque fois). Changer ou supprimer le code déconnecte l'Apple. Sans compte, l'Apple entre directement, comme la console, depuis le réseau local seulement.

**Touches.** <kbd>↑</kbd> <kbd>↓</kbd> déplacent la barre (sur un ][+ : <kbd>←</kbd> <kbd>→</kbd>), <kbd>Return</kbd> ouvre, <kbd>Esc</kbd> revient. Sur une fiche : <kbd>D</kbd> démarre, <kbd>F</kbd> favori, <kbd>J</kbd> À JOUER. Dans une liste : <kbd>N</kbd> et <kbd>P</kbd> changent de page. Le disque du jour : <kbd>A</kbd> en propose un autre.

**Comment ça marche.** COED.SYSTEM est un petit terminal d'écrans : il demande les pages `/a2/…` au port d'ACIM, par la carte CoGS (une commande HTTP qui garde la réponse sur la carte, puis la lecture par morceaux), et CoED les fabrique en quelques lignes de texte. Toutes les fonctions sont donc sur le NAS : **une nouvelle version de CoED apporte de nouvelles pages sans refaire la disquette**. Le programme trouve le NAS dans COED.CFG, sinon dans la source de catalogue de la carte, sinon il vous demande l'adresse. Le démarrage d'un jeu met son adresse dans le lecteur 1 de la carte, comme Browse : pour revenir à CoED, redémarrez la disquette COED (ou prenez-la dans les Récents de la carte). Les sources (cc65) sont dans [`a2/`](a2/).

**Limites honnêtes.** Testé dans un émulateur 6502 avec une imitation logicielle de la carte, pas encore sur une vraie carte CoGS. Pas d'import depuis Asimov et les autres archives en ligne (la console s'en charge), pas de jaquettes à l'écran, et le favori d'un compte s'applique à ce compte.

### 5.24 Vérification avec la vraie carte, .woz / .nib, visionneuse, modifier un disque, réglages (1.19)

**Vérification avec la vraie carte.** L'onglet **Carte CoGS** a une liste de 14 choses que CoED fait avec la carte : la carte parle au NAS, lit les catégories de disques, démarre un disque, écrit sur un disque, montre **> A JOUER**, les catégories de sons, une playlist **PL**, un morceau joué, les stations de CoED, les images, le CoGS Catalog Local, le dossier files, COED.SYSTEM, CoED sur le IIGS. Chaque ligne se coche toute seule la première fois qu'une **vraie** carte le fait (CoED ne compte que les requêtes qui disent « CoGS » dans leur User-Agent : un ordinateur ou un émulateur ne coche rien), avec la date et le nombre de fois. Sous chaque ligne pas encore cochée, une phrase dit comment l'essayer sur l'Apple. Le jour où la carte arrive, il suffit de s'en servir : la liste montre ce qui marche et ce qui n'a pas encore été essayé. **Tout décocher** la remet à zéro.

**Disquettes .woz et .nib.** Un fichier WOZ (Applesauce) ou NIB garde la piste magnétique brute, pas des blocs : la carte ne peut pas le monter. Quand c'est une disquette **ProDOS 16 secteurs non protégée**, CoED la relit maintenant secteur par secteur (champ d'adresse, champ de données, décodage 6-et-2, sommes de contrôle) et écrit un .po à côté, en quelques secondes ; l'original part à la corbeille. Le reste ne bouge pas et apparaît dans **Ignorés**, avec la raison : **protégée contre la copie ou abîmée** (avec le nombre de secteurs illisibles sur 560), **DOS 3.3** (lue sans erreur, mais la carte ne démarre pas DOS 3.3), **DOS 3.2** (13 secteurs), ou **pas un disque ProDOS** (format maison d'un jeu). ▶ Lancer ici peut souvent les lancer quand même. L'import depuis le web et Asimov acceptent aussi les .woz et .nib. Le décodeur a été vérifié avec l'encodeur de pistes de l'émulateur apple2js, pas encore sur de vrais fichiers Applesauce.

**Lire un fichier dans Catalog.** Dans **Catalog**, cliquez un fichier : un programme Applesoft est **listé** comme avec `LIST`, un texte est affiché, une image haute résolution (HGR, 8 Ko) ou Super Hi-Res (32 Ko, aussi compressée PackBytes `$C0`) est **dessinée**, le reste est montré en hexadécimal (les 4 premiers Ko). **Télécharger** récupère le fichier lui-même.

**Modifier un disque.** Toujours dans **Catalog** : **Ajouter un fichier…** copie un fichier de l'ordinateur dans le dossier ouvert du disque (un .txt devient un TXT ProDOS avec les fins de ligne Apple, une photo .jpg / .png devient une image Super Hi-Res, un nom à la CiderPress `NOM#TTAAAA` garde son type exact, `#TTAAAAr` écrit une resource fork), **Nouveau dossier…** en crée un, et **✕** supprime un fichier ou un dossier vide. Avant chaque changement, CoED garde une **version** du disque (fiche du disque, Versions), et il refuse tant que la carte s'en sert (une écriture dans les deux dernières minutes, une lecture dans les 30 dernières secondes). Les Utilisateurs ne changent que les disques de leur dossier ; les Invités lisent seulement.

**Vérifier et réparer un disque.** **Vérifier** dans Catalog parcourt tout le volume : chaque dossier, les blocs de chaque fichier, la carte des blocs libres. Les problèmes graves (deux fichiers qui se partagent un bloc, un pointeur au-delà de la fin du volume, une chaîne de dossier cassée) sont **montrés, pas réparés** : deviner perdrait des données, alors CoED conseille de copier d'abord les fichiers qui comptent ou d'ouvrir le disque dans CiderPress II. Les problèmes sans risque sont proposés à la **Réparation** : blocs utilisés mais marqués libres (ProDOS pourrait écrire par-dessus), blocs marqués occupés que rien n'utilise, nombres de blocs ou de fichiers faux, lien vers le dossier parent faux. Une version est gardée avant.

**Sauvegarder les réglages.** Dans la fenêtre **Sauvegarde…** (onglet Disques), **Télécharger les réglages** donne un petit .zip avec ce qui fait votre CoED : comptes, notes et favoris, fiches de jeux, A JOUER, playlists et stations, envies, le choix de sauvegarde, la carte vue, l'état de COED.SYSTEM, les captures et écrans titres, et les réglages ACIM de la bibliothèque. Pas les disques eux-mêmes (la sauvegarde et Hyper Backup s'en chargent). **Restaurer des réglages…** remet un tel fichier (administrateurs seulement) : CoED vérifie d'abord chaque nom dedans, garde les réglages actuels dans `settings-before-restore.zip`, puis redémarre. Quand la sauvegarde automatique est active, elle garde aussi une copie des réglages dans le dossier de sauvegarde à chaque changement.

### 5.25 Le style Moderne, pour travailler (1.20)

L'écran vert du //e et le Finder du IIGS sont amusants, mais après une heure à ranger des disques ils fatiguent, et la police en pixels n'est pas toujours facile à lire. **Moderne** est un troisième style fait pour ça : la police du système de votre ordinateur ou de l'iPhone, un vrai contraste, de l'espace, des fenêtres en cartes nettes, un bleu franc pour l'onglet choisi et le bouton principal. Il est **clair ou sombre comme l'appareil** (il suit le mode sombre de macOS, Windows, iOS ou iPadOS), et il marche sur iPhone et iPad comme les deux autres.

Pour le choisir, cliquez **//e**, **IIGS** ou **Aa** en haut à droite (ou le logo en haut à gauche) : la fenêtre **Apparence** montre les trois avec un petit aperçu. Un clic et c'est appliqué. Le choix est gardé dans le navigateur, donc chaque ordinateur, iPhone ou iPad garde le sien : Moderne sur le Mac où vous travaillez, le Finder du IIGS sur l'iPad à côté de l'Apple II, par exemple. Rien ne change sur la carte ni sur le NAS. Les styles //e (avec son phosphore VERT / AMBRE / BLANC) et IIGS sont toujours là, sans changement.

<img src="docs/screenshots/fr-pro-lib.png" width="49%" alt="Style Moderne, l'onglet Disques"> <img src="docs/screenshots/fr-pro-dark-lib.png" width="49%" alt="Style Moderne, sombre">
<img src="docs/screenshots/fr-pro-looks.png" width="49%" alt="La fenêtre Apparence"> <img src="docs/screenshots/m-fr-iphone-pro-lib.png" width="24%" alt="Style Moderne sur iPhone">

### 5.26 L'Apple /// : dossier iii, disque WORK, catalogue et look (1.21)

La même carte CoGS démarre maintenant **SOS sur un Apple ///** (voir [a2cogs.com/iii](https://a2cogs.com/iii/)) : catalogue de plus de 500 programmes, horloge réseau, disques modifiables sur le NAS, navigateur CoGS Web. Sur l'Apple ///, **Browse Disks > Your source** montre les disques rangés dans un dossier nommé **`iii`** du partage, et le guide de la carte conseille d'y créer un volume vierge **WORK** pour vos fichiers. CoED s'en occupe :

* **Bouton Apple ///…** (onglet Disques) : dit si le dossier `iii` et le disque `/WORK` existent, et combien de disques SOS sont égarés ailleurs. **Préparer pour l'Apple ///** crée le dossier et un WORK vierge (5 Mo comme un ProFile par défaut, ou 140K, 800K, 10 ou 32 Mo). **Ranger les disques SOS dans iii** y déplace ceux qui traînent ailleurs (fiches, notes et favoris suivent).
* **Disques SOS reconnus** : un disque qui a `SOS.KERNEL` (et pas `PRODOS`) porte l'étiquette **Apple ///** dans la liste, et le filtre **Apple ///** les montre seuls. SOS et ProDOS ont la même organisation de disque : Catalog, la visionneuse, la vérification et l'ajout de fichiers marchent aussi sur un disque SOS, avec les types SOS (BA3 = programme Business BASIC, DA3, PCD, PTX, SOS…).
* **Démarrage** : ACIM ne marque « démarrable » que les disques ProDOS. CoED ajoute la règle de l'Apple /// : un disque du dossier `iii` qui a `SOS.KERNEL` et `SOS.INTERP` est annoncé **B** à la carte. Hors de `iii`, rien ne change pour l'Apple II. COED.SYSTEM, sur l'Apple II, dit qu'un disque SOS n'est pas pour lui et ne propose pas de le démarrer.
* **Catalogue Apple ///** (onglet Disques, **+ Ajouter** > **apple3.org…**, ou onglet Archives, bouton **Apple /// (apple3.org)** ; la première visite d'un admin lit la liste, environ une minute) : la bibliothèque de disques du **Washington Apple Pi**, conservée par apple3.org, par catégorie, avec le titre et la description de chaque disque. **Importer** range le disque dans `iii` (créé au besoin) ; les `.dsk` en ordre DOS deviennent des `.po` tout seuls ; un disque à deux faces arrive en deux fichiers. Il est aussi dans **🔎 Partout**.
* **Look Apple ///** : dans la fenêtre **Apparence**, à côté de Moderne, //e et IIGS. La mise en page de Moderne, aussi lisible, aux couleurs de l'Apple /// : boîtier mastic, barre de menus brune comme le clavier, vert du Monitor /// pour les accents et le journal, titres de fenêtres dans la police de la carte. Clair ou sombre selon l'appareil. Moderne et les autres looks ne changent pas.

Sur l'Apple /// : avec la ROM **SOSHDBoot** de Rob Justice, la carte démarre seule ; avec la ROM d'origine, laissez la **disquette de démarrage CoGS** dans le lecteur interne. Dans le menu CoGS : **3** Browse Disks, **Y** Your source, un disque, **Return** deux fois. Pour enregistrer, **2** met WORK sur D2 : vos fichiers vont dans `/WORK/…`, sur le NAS.

Limites honnêtes : rien n'a encore été essayé sur un vrai Apple /// (la carte elle-même y est encore en validation). La lecture d'apple3.org a été vérifiée sur le vrai site le 26 décembre 2026 (282 disques, 566 images), depuis la 1.30.1 : avant, les titres étaient souvent faux. Les disques sans titre sur le site gardent leur numéro (AWZ-02). Si la liste reste vide, le message d'erreur de l'onglet le dira.

<img src="docs/screenshots/fr-iii-lib.png" width="49%" alt="Look Apple ///, l'onglet Disques"> <img src="docs/screenshots/fr-iii-dark-lib.png" width="49%" alt="Look Apple ///, sombre">
<img src="docs/screenshots/fr-iii-setup.png" width="49%" alt="La fenêtre Apple ///"> <img src="docs/screenshots/fr-iii-catalog.png" width="49%" alt="Le catalogue Apple ///">

### 5.27 CoED sur le IIGS, en Super Hi-Res avec la souris (1.22)

<p align="center"><img src="docs/screenshots/fr-iigs-title.png" width="49%" alt="Écran titre"> <img src="docs/screenshots/fr-iigs-home.png" width="49%" alt="Accueil et disque du jour"><br>
<img src="docs/screenshots/fr-iigs-list.png" width="49%" alt="Bibliothèque avec aperçu"> <img src="docs/screenshots/fr-iigs-sheet.png" width="49%" alt="Fiche d'un disque"></p>

Le même CoED que COED.SYSTEM (5.23), dessiné pour le IIGS : barre de menus, fenêtres, boutons, **jaquettes en couleurs**, accents français. **Accueil** montre le disque du jour. **Disques**, **Favoris**, **À jouer** et **Chercher** ouvrent des listes, et la jaquette du disque choisi apparaît à droite dès que la sélection s'arrête. La fiche a **Démarrer**, **Favori**, **À jouer** et **Image**, qui affiche la jaquette en plein écran. Les dossiers, les derniers arrivés et les plus joués sont sur l'accueil.

**Où le trouver.** CoED range **« CoED IIGS.po »** (800 Ko) à la racine de la bibliothèque : Browse Disks, choisissez-le, Return. L'onglet **Carte CoGS** le propose aussi en téléchargement, pour une vraie disquette 3,5". Il démarre tout seul, sans GS/OS, et se lance aussi depuis le Finder. Si vous le supprimez de la bibliothèque, CoED ne le remet pas. Quand CoED refait ce disque pour une nouvelle version, votre connexion et votre langue sont conservées.

**Souris.** Un clic dans une liste choisit un disque, un second clic ouvre sa fiche. Un seul clic suffit pour les menus et les boutons.

**Clavier.** Les flèches déplacent la sélection, <kbd>Return</kbd> ouvre, <kbd>Esc</kbd> revient. Dans une liste, <kbd>←</kbd> et <kbd>→</kbd> changent de page. Sur une fiche : <kbd>D</kbd> démarre, <kbd>F</kbd> favori, <kbd>J</kbd> À jouer, <kbd>I</kbd> image, <kbd>V</kbd> vraie disquette. <kbd>R</kbd> cherche.

**Vraies disquettes (1.29).** Comme COED.SYSTEM (5.23), avec des fenêtres et la souris. L'accueil a une ligne **Vraies disquettes**, et la fiche d'un disque de 140 Ko ou 800 Ko a un bouton **Vraie disquette**.

<p align="center"><img src="docs/screenshots/fr-iigs-floppies.png" width="49%" alt="Le menu des vraies disquettes"> <img src="docs/screenshots/fr-iigs-writing.png" width="49%" alt="Une disquette 3,5 pouces en cours d'écriture"></p>

* **Écrire** : choisissez le disque, puis le lecteur. CoED dit ce que contient la disquette en place et attend votre accord, car **tout ce qu'elle contient est effacé** ; le bouton choisi d'avance est **Annuler**. **Écrire** garde le formatage, **Formater, écrire** le refait (obligatoire pour une disquette vierge). Chaque bloc est relu et comparé : une case verte veut dire vérifié. La liste a aussi les disques **DOS 3.3**.
* **Archiver** : la disquette est seulement lue et arrive dans le dossier **Disquettes** de la bibliothèque, sous le nom que vous donnez ou celui de son volume. Une case rouge marque des blocs illisibles, remplacés par des zéros ; la note du disque en donne la liste.
* **Lecteurs** : 5,25" et 3,5" de 800 Ko, en slot 5, 6 ou ailleurs. Les disques durs, le disque RAM et les disques de la carte ne sont jamais proposés. <kbd>Esc</kbd> ou un clic sur **Arrêter** interrompt.
* Il faut le disque CoED IIGS de la 1.29 : celui de la bibliothèque se refait tout seul, une copie sur vraie disquette est à refaire. Commencez par une disquette sans valeur : rien de cela n'a encore tourné avec un vrai lecteur.

**Les images.** CoED prend l'image choisie sur la fiche, sinon la jaquette du catalogue a2cogs, sinon l'image trouvée sur le disque ou en ligne (5.5), sinon il dessine une disquette. Le NAS prépare chaque image une fois et la garde dans son cache.

**Avec des comptes**, c'est le même **code Apple II** que pour COED.SYSTEM (5.23). Il faut un firmware de carte **1.32 ou plus récent**. Démarrer un jeu met son adresse dans le lecteur 1 de la carte : pour revenir à CoED, redémarrez son disque.

**Limites honnêtes.** Testé dans un émulateur 65816 avec une imitation du IIGS et de la carte, **pas encore sur un vrai IIGS ni avec une vraie carte**. Pas de musique, pas d'import depuis le IIGS (la console s'en charge). Les sources sont dans [`gs/`](gs/).

### 5.28 Météo, actus et messages sur l'Apple II (1.25)

<p align="center"><img src="docs/screenshots/fr-a2-weather.png" width="49%" alt="Météo en 80 colonnes"> <img src="docs/screenshots/fr-a2-news.png" width="49%" alt="Titres de l'actualité en 40 colonnes"><br>
<img src="docs/screenshots/fr-iigs-weather.png" width="49%" alt="Météo sur le IIGS"> <img src="docs/screenshots/fr-iigs-messages.png" width="49%" alt="Messages sur le IIGS"></p>

Le menu de COED.SYSTEM (5.23) et l'accueil du IIGS (5.27) ont une ligne **Météo, actus, messages**. Le NAS va chercher les informations en HTTPS, l'Apple II les affiche. Rien à refaire sur la disquette.

* **Météo** : le temps qu'il fait, sept jours, puis heure par heure. La température est aussi rappelée en haut du menu.
* **Actus** : jusqu'à six sources, avec les 40 premiers titres de chacune. <kbd>Return</kbd> ouvre le résumé, <kbd>N</kbd> et <kbd>P</kbd> passent d'un article à l'autre (les flèches sur le IIGS).
* **Messages** : un petit tableau commun. On écrit dans la console ou depuis l'Apple II (une ligne, 60 caractères au plus), et tout le monde le voit. Les 40 derniers sont gardés.

**À régler une fois.** Onglet **Carte CoGS**, encadré **Météo, actus et messages** : tapez votre ville et choisissez-la dans la liste, puis ajoutez des sources (franceinfo, Le Monde, A2Central, ou l'adresse d'un flux RSS ou Atom). Avec des comptes, seul un admin change la ville et les sources ; un invité lit les messages sans pouvoir en écrire.

**Ce qui sort du NAS.** Rien tant que vous n'avez rien réglé. Ensuite, CoED ne demande que quand quelqu'un ouvre une page, et au plus une fois par demi-heure et par source. [Open-Meteo.com](https://open-meteo.com/) (gratuit pour un usage non commercial, sans compte ni clé) reçoit les coordonnées de la ville au kilomètre près. Les sites d'actus voient passer une lecture de leur flux. Les messages ne quittent jamais votre réseau.

**La démo sans carte** contient aussi la météo et les cinq premiers titres de chaque source, tels qu'ils étaient quand la disquette a été faite, donc le nom de votre ville. Les messages n'y sont pas.

**Limites honnêtes.** Seuls le titre et le résumé que le site publie sont affichés, pas l'article entier. Testé avec des imitations locales d'Open-Meteo et des flux, pas encore avec une vraie carte.

---

## 6. Comptes et rôles

| Rôle | Peut |
|:--|:--|
| **Admin** | Tout : comptes, partage, écriture, catégories, renommer, déplacer, supprimer, corbeille, Catalog Local, reconversion d'images. |
| **Utilisateur** | Regarder, télécharger, écouter, CATALOG, et **ajouter** : envoyer, créer une image vierge, instantané, nouveau dossier. Ne supprime ni n'écrase rien. |
| **Invité** | Regarder, télécharger, écouter et CATALOG seulement. |

* Les mots de passe sont salés et hachés (PBKDF2-SHA256, 200 000 tours) dans `cache/coed/users.json`, jamais en clair.
* Une session dure 30 jours. Changer un mot de passe déconnecte ce compte partout.
* Après 8 mauvais mots de passe depuis une même adresse, les connexions depuis celle-ci sont bloquées 5 minutes.
* Mot de passe du seul admin oublié ? Arrêtez le projet, supprimez `cache/coed/users.json`, relancez : CoED revient à « aucun compte, réseau local seulement ».
* `COED_ADMIN=nom:motdepasse` dans `docker-compose.yml` crée un premier admin automatiquement s'il n'y a aucun compte.

![Comptes](docs/screenshots/fr-gs-users.png)

---

## 7. Ouvrir à des amis à distance

Des amis dans une autre ville (ou un autre pays) peuvent utiliser CoED pour parcourir votre bibliothèque, télécharger des disques, écouter la musique, ou vous déposer des disques. **Leur propre carte CoGS ne peut pas démarrer sur votre partage par Internet** : le partage est fait pour un réseau local. Leur carte continue d'utiliser a2cogs.com ou un partage chez eux.

**Règles d'or**

* Créez les comptes **avant** d'ouvrir quoi que ce soit. Sans compte, CoED refuse tout visiteur extérieur, même à travers un proxy.
* Donnez aux amis le rôle **Utilisateur** ou **Invité**, pas Admin.
* **N'ouvrez jamais** le port **8271** (ACIM) sur votre box. Seulement la console CoED, et seulement en HTTPS ou par un réseau privé.

### Option A (conseillée) : Tailscale, rien à ouvrir sur la box

[Tailscale](https://tailscale.com/) crée un petit réseau privé chiffré entre vos appareils et ceux de vos amis.

1. Sur le NAS : **Centre de paquets** > cherchez **Tailscale** > Installer > Ouvrir > connectez-vous.
2. Dans la page d'administration de Tailscale, trouvez votre NAS et utilisez **Share** pour inviter vos amis par e-mail (ils gardent leur propre compte Tailscale et ne voient que cette machine).
3. Vos amis installent Tailscale, acceptent l'invitation, et ouvrent `http://NOM-DU-NAS:8272/` (le nom ou l'adresse `100.x.y.z` indiqués par Tailscale).

Rien n'est exposé sur Internet, et tout est chiffré de bout en bout.

### Option B : proxy inversé HTTPS sur le NAS (une vraie adresse web)

Pour une adresse publique comme `https://coed.votrenom.synology.me` :

1. **Un nom** : Panneau de configuration > **Accès externe** > **DDNS** > Ajouter > Synology > `votrenom.synology.me`.
2. **Un certificat** : Panneau de configuration > **Sécurité** > **Certificat** > Ajouter > *Obtenir un certificat de Let's Encrypt*, domaine `coed.votrenom.synology.me` (ou le nom DDNS).
3. **Le proxy** : Panneau de configuration > **Portail de connexion** > **Avancé** > **Proxy inversé** > Créer :
   * Source : protocole **HTTPS**, nom d'hôte `coed.votrenom.synology.me`, port **443**, activer HSTS.
   * Destination : protocole **HTTP**, nom d'hôte `localhost`, port **8272**.
4. Dans **Certificat** > **Paramètres**, attribuez le certificat Let's Encrypt à cette entrée de proxy inversé.
5. Sur la box, redirigez le TCP **443** vers le NAS (et le **80** seulement si Let's Encrypt le demande pour le renouvellement).
6. Pare-feu (Panneau de configuration > Sécurité > Pare-feu) : 443 autorisé partout, 8271 et 8272 **depuis le réseau local seulement**.

CoED comprend le proxy : il lit la vraie adresse du visiteur dans `X-Forwarded-For` et marque son cookie de connexion *Secure* quand le proxy annonce du HTTPS.

---

## 8. Visite de chaque écran

Chaque écran commence par une courte explication (le bouton `? AIDE` les masque quand vous connaissez le chemin). En haut à droite : **Aa / //e / IIGS** ouvre la fenêtre **Apparence** (Moderne, Apple ///, Apple //e ou IIGS, voir 5.25 et 5.26), phosphore **VERT / AMBRE / BLANC** dans le style //e, **FR / EN**.

| | |
|:--:|:--:|
| ![Catégories](docs/screenshots/fr-8-cat.png) **Catégories et aperçu de la carte** | ![Sons et images](docs/screenshots/fr-gs-media.png) **Sons & Images** |
| ![Catalog Local](docs/screenshots/fr-8-local.png) **CoGS Catalog Local R/W** | ![Carte](docs/screenshots/fr-8-card.png) **Brancher la carte** |

**Disques.** À gauche, vos dossiers, avec le chip `][` sur les catégories (cliquez-le pour basculer). À droite, les éléments, triables en cliquant un titre de colonne. Cliquez un élément : **Lancer ici** et **Fiche** sont à côté de son nom, tout le reste (Catalog, Télécharger, Instantané, Ma copie, Renommer, Déplacer, corbeille) est dans **Plus**, ou au clic droit, sur un disque comme sur un dossier. En haut, **+ Ajouter** crée et importe, **Outils** range, sauvegarde et rouvre la corbeille (depuis la 1.30 ; avant, chaque action avait son bouton). Double-cliquez un disque pour sa fiche, un son pour l'écouter, une image pour la voir. Glissez des fichiers depuis votre ordinateur sur la liste ou un dossier. *Instantané* crée `Nom 2026-12-09 14.30.05.po` à côté de l'original. La *Corbeille* garde ce que vous supprimez jusqu'à ce que vous la vidiez.

**Catégories.** Le tableau, c'est ce que la carte montre sous **Y** : touche, dossier, libellé (30 caractères), nombres (I disques, A sons, P images). ▲ ▼ pour l'ordre, × pour retirer, *Ajouter* pour n'importe quel dossier, même imbriqué. La carte affiche 12 lignes ; les suivantes sont grisées. *Enregistrer* écrit le `.cim-text.cfg` d'ACIM. L'écran noir à droite est un aperçu de la page 40 colonnes de la carte.

**Sons & Images.** Les morceaux convertis avec leur durée, *Écouter* (PCM 8 bits à 21 973 Hz, le vrai son), *Original* pour télécharger le fichier source. Les images en vignettes ; cliquez-en une pour la voir à la résolution du IIGS et la reconvertir avec les curseurs.

**files/.** Des documents seulement, 4 Mo maximum chacun, avec entre crochets le nom ProDOS de 15 caractères que voit l'Apple.

**Catalog Local.** Le premier *Télécharger* prend environ 2 Go, et peut être arrêté puis repris. *Synchroniser* récupère les titres nouveaux ou modifiés et ne touche jamais aux disques **\*** Yours (Local). **!** signale une version plus récente sur a2cogs (la vôtre est gardée jusqu'à *Réinitialiser*). **+** marque les disques que vous avez ajoutés vous-même.

**Journal.** En ambre les écritures et les actions web (avec le nom du compte), en rouge les erreurs. En dessous, chaque carte qui a parlé au partage.

---

## 9. Dépannage

**« Bind mount failed: … does not exist » à la création du projet**
La partie gauche d'une ligne `volumes:` ne correspond pas à un vrai dossier. Vérifiez-la dans File Station > clic droit > Propriétés > *Emplacement*, recopiez-la exactement (les majuscules comptent : `/volume1/Retro` ≠ `/volume1/retro`), créez le dossier s'il n'existe pas, puis Projet > `coed` > **Construire** à nouveau. Si le dossier manquant est `/volume1/docker/acim/cache`, vous avez supprimé le dossier de l'ancien projet ACIM : voir l'avertissement en [4.6](#46-vous-aviez-déjà-le-kit-acim).

**La mise à jour ne se voit pas (pas de « v1.x » à côté du logo, pas de bouton « Depuis le web… »)**
Le conteneur tourne encore avec l'ancienne image. Vérifiez dans l'ordre :
1. File Station > `docker/coed/coed/` : il doit contenir `VERSION` (ouvrez-le : il donne le numéro attendu) et `extras.py`. S'il y a un dossier `docker/coed/coed/coed/`, le ZIP a été décompressé un niveau trop bas : remettez son contenu à sa place.
2. Container Manager > **Projet** > `coed` > **Arrêter** ; **Image** > supprimez `coed:local` ; **Projet** > `coed` > **Construire**.
3. Dans le **Journal**, la ligne de démarrage doit dire `CoED 1.x: control panel on …`. Sans numéro, c'est une version antérieure à 1.3.1.
4. Dans le navigateur, rechargez avec Ctrl+F5 (Cmd+Maj+R sur Mac).

**« port is already allocated » ou « cannot listen on port » dans le journal**
Un autre conteneur (souvent l'ancien projet `acim`) ou un service DSM utilise déjà 8271 ou 8272. Arrêtez l'ancien projet, ou changez `COGS_PORT` / `COED_PORT`.

**La recherche S de la carte ne trouve pas le NAS**
Bonjour a besoin de `network_mode: host` (déjà réglé) et de l'UDP 5353 autorisé par le pare-feu DSM. Sinon tapez l'adresse de l'onglet Carte CoGS avec **D** sur la page Image/Audio Source de la carte.

**`http://NAS:8272/` ne s'ouvre pas**
Vérifiez que le conteneur tourne et que son journal dit `control panel on`. Avec le pare-feu DSM actif, autorisez le TCP 8272 depuis le réseau local.

**Erreur « réservé au réseau local »**
Aucun compte n'existe encore et vous arrivez de l'extérieur (ou par un proxy). Créez d'abord un compte admin depuis la maison.

**Un fichier copié avec File Station ou en SMB n'apparaît pas**
ACIM relit le dossier toutes les 3 secondes. Vérifiez l'extension (`.po`, `.2mg`, `.hdv`) et regardez le filtre *Ignorés* : il dit pourquoi un fichier est écarté.

**J'ai remplacé un disque et la carte voit l'ancien**
Même nom et même taille : la carte peut servir des blocs en cache. Éteignez-la un moment, ou utilisez un autre nom.

**Les fichiers créés par CoED appartiennent à root et je ne peux pas les modifier en SMB**
Ajoutez `COED_OWNER=1026:100` (votre numéro d'utilisateur et de groupe ; en SSH, `id votre_compte` les donne) dans la liste `environment:`.

**Des images ou des sons restent « en attente de conversion »**
Ils se convertissent un par un en arrière-plan ; la barre d'état affiche *Conversion :*. Un fichier qui échoue apparaît dans *Ignorés*. Les très gros fichiers prennent plus de temps sur un petit NAS.

---

## 10. Mise à jour, autres machines, réglages

**Mettre CoED à jour depuis la console (1.12).** Cliquez le numéro de version à côté du logo (ou la note **★ CoED x.y disponible**) : la fenêtre **Mettre à jour CoED** dit quelle version tourne et quelle est la dernière sur GitHub, avec ce qui change.

<p align="center"><img src="docs/screenshots/fr-gs-update.png" width="80%" alt="La fenêtre Mettre à jour CoED"></p>

**Mettre à jour vers x.y** (admins seulement) fait télécharger la nouvelle version par le NAS lui-même, depuis GitHub, en HTTPS : une requête sortante, comme la vérification quotidienne. Rien n'est ouvert vers l'extérieur et le socket Docker n'est pas utilisé. Ce qu'il faut télécharger est écrit dans `coed/MANIFEST.json` : la version, le commit git exact et une empreinte SHA-256 pour chaque fichier. Chaque fichier est vérifié ; une seule différence et rien ne change. La copie vérifiée va dans `cache/coed/app/<version>/` et CoED redémarre tout seul en quelques secondes (le conteneur continue de tourner ; vos disques, comptes et réglages ne bougent pas). La nouvelle version est *à l'essai* tant que sa console n'a pas répondu : si elle ne démarre pas, CoED revient tout seul à la précédente et la fenêtre le dit. **Revenir à …** annule une mise à jour à la main. Les 3 dernières versions téléchargées sont gardées.

Ce qui demande encore la méthode manuelle ci-dessous : une version dont le manifeste demande une image Docker plus récente (`image_rev`, augmenté quand le Dockerfile change) ou un autre ACIM (`acim_ref`). La fenêtre dit alors « elle s'installe à la main » au lieu de proposer le bouton. Un CoED installé avant la 1.12 n'a pas encore le bouton : installez la 1.12 une fois à la main. `COED_SELFUPDATE=0` désactive la fonction ; une image reconstruite avec un CoED plus récent passe toujours avant une version téléchargée plus ancienne.

**Mettre à jour CoED et ACIM** : téléchargez le nouveau ZIP, remplacez les fichiers de `docker/coed` (gardez `cache/` et votre `docker-compose.yml`), puis Container Manager > **Projet** > `coed` > **Action** > **Arrêter**, **Image** > supprimez `coed:local`, **Projet** > `coed` > **Construire**.

**Quel ACIM j'obtiens ? Une version épinglée.** Le Dockerfile ne prend pas « ce qu'il y a sur GitHub aujourd'hui ». Il nomme une version précise d'ACIM (un *commit*, le long code après `ACIM_REF=`) et l'empreinte SHA-256 de chaque fichier. Pourquoi :

* le même ZIP construit toujours la même chose, aujourd'hui ou dans un an ;
* si ACIM change d'une façon que CoED ne connaît pas encore, rien ne casse dans votre dos ;
* si un fichier téléchargé n'est pas exactement celui attendu (téléchargement coupé, copie modifiée), la construction s'arrête avec `sha256sum: WARNING` au lieu de le lancer.

Épinglé aujourd'hui : ACIM 0.7, commit `d2a3a96` (CoED 1.29.1). CoED marche aussi avec ACIM 0.5, celui des images construites avant : **Mettre à jour** continue d'y fonctionner, et seule une reconstruction apporte ACIM 0.7. Ce que la 0.7 ajoute (un disque fait avec un dossier d'images, une arborescence mémorisée) est dans l'écran texte d'ACIM, que CoED n'affiche pas ; ce que lit la carte ne change pas.

**Être prévenu quand il y a du nouveau.** Une fois par jour, CoED demande à GitHub s'il existe un ACIM ou un CoED plus récent, et à a2cogs.com s'il existe un firmware de carte ou des titres de catalogue plus récents (section 5.4). Les admins voient alors une petite note **★** discrète dans la barre d'état (un clic mène ici). Rien n'est téléchargé ni installé tout seul. Pour couper : `COED_UPDATE_CHECK=0`.

**Passer vous-même à un ACIM plus récent** (sur n'importe quel ordinateur avec `git`, `curl` et `sh`) :

```sh
sh tools/bump-acim.sh          # épingle le dernier ACIM, réécrit les 3 lignes ARG du Dockerfile
sh tools/bump-acim.sh <sha>    # ou un commit de votre choix
```

Lisez d'abord ce qui a changé sur [github.com/rperissi/acim/commits](https://github.com/rperissi/acim/commits/main), puis reconstruisez comme ci-dessus. Changer seulement `ACIM_REF` à la main ne suffit pas, exprès : la vérification d'empreinte échouerait. Utilisez le script.

**Autres machines Docker** (Raspberry Pi, Linux, Unraid…) : `docker compose up -d --build` dans le dossier, après avoir modifié les volumes.

**Sans Docker** : Python 3.8 ou plus, puis
```sh
curl -O https://raw.githubusercontent.com/rperissi/acim/d2a3a9612fd20724254387225828e6cd38598190/cim.py
curl -O https://raw.githubusercontent.com/rperissi/acim/d2a3a9612fd20724254387225828e6cd38598190/img2shr.py
ACIM_DIR=. COED_DATA=./coed-data python3 coed/run.py --headless --name "CoGS" "/chemin/vers/Disk Images"
```
(`ffmpeg`, et `pip install pillow numpy`, pour les conversions.)

**Variables d'environnement**

| Variable | Par défaut | Sens |
|:--|:--|:--|
| `COGS_NAME` | `CoGS NAS` | Nom que la carte affiche quand elle cherche (Bonjour). |
| `COGS_PORT` | `8271` | Port du partage ACIM, pour la carte. Réseau local seulement. |
| `COGS_EXTRA` | | Options d'ACIM en plus, par ex. `--read-only`, `--no-auto-sync`, `--local-download`. |
| `COGS_IP` | auto | Forcer l'adresse annoncée quand le NAS a plusieurs réseaux. |
| `COED_PORT` | `8272` | Port de la console CoED. `0` la désactive. |
| `COED_ADMIN` | | `nom:motdepasse` : crée un premier admin s'il n'y a aucun compte. |
| `COED_NAME` | `CoED` | Nom affiché dans la console. |
| `COED_DATA` | `/cache/coed` | Comptes et clé de session. |
| `COED_UPDATE_CHECK` | `1` | `0` : ne jamais interroger GitHub sur les nouvelles versions. |
| `COED_AUTO_CONVERT` | `1` | `0` : ne pas convertir tout seul en `.po` les `.dsk` / `.do` en ordre DOS qui contiennent du ProDOS. |
| `COED_VERSIONS` | `7` | Versions gardées par disque avant la première écriture du jour par la carte. `0` : aucune. |
| `COED_IMPORT_MAX_MB` | `200` | Taille maximale d'un fichier *Depuis le web*. |
| `COED_EMU` (argument de construction) | `1` | `0` : construire l'image sans l'émulateur ▶ Lancer ici. |
| `COED_IMPORT_LAN` | | `1` : autoriser aussi les imports depuis des adresses de votre propre réseau. |
| `COED_ASIMOV_URL` | miroir Asimov | Où l'onglet Archives se promène pour Asimov (`…/images/`). `COED_ASIMOV_REFRESH=0` : pas de parcours hebdomadaire. |
| `COED_SELFUPDATE` | `1` | `0` : pas de **Mettre à jour** depuis la console, seul le CoED de l'image tourne. |
| `COED_W2GS_URL`, `COED_A2DOC_URL`, `COED_A3_URL` | les sites | Où sont lues les listes What is the 2gs?, Doc Project et Apple /// (apple3.org). |
| `COED_BDX_URL` | `https://brutaldeluxe.fr/products/` | Où commence le parcours Brutal Deluxe (`gs/`, `france/`, `underground/` dessous). |
| `COED_OWNER` | | `uid:gid` donné aux fichiers créés par CoED. |
| `TZ` | | Fuseau horaire du journal. |

---

## 11. Comment ça marche dedans

* `coed/run.py` importe le `cim.py` officiel, **sans le modifier**, démarre le serveur web de CoED dans un fil, puis passe la main au `main()` d'ACIM. Un seul processus, une seule bibliothèque, un seul fichier de réglages, un seul journal.
* Chaque action passe par les objets d'ACIM lui-même (`Library.set_writable`, `HubConfig`, `LocalCatalog.start/stop/remove`, `rescan`…) : CoED ne peut pas être en désaccord avec ACIM.
* CoED ajoute ce qu'ACIM n'a pas : un lecteur et formateur ProDOS (`coed/prodos.py`), les envois, la corbeille, les instantanés, les comptes (`coed/auth.py`) et une API JSON utilisée par la page.
* La page est du HTML, CSS et JavaScript simples, sans aucune ressource externe : elle marche sans accès Internet. (La page de l'émulateur ▶ Lancer ici va chercher ses icônes de boutons sur un site de polices ; sans Internet, elles manquent simplement.) Les images Super Hi-Res et le son PCM sont décodés dans le navigateur.
* `coed/extras.py` contient ce qui est arrivé en 1.3 : détection et conversion de l'ordre DOS, imports depuis le web, versions (branchées juste avant qu'ACIM traite une écriture PUT de la carte), la liste *En ce moment sur le IIGS*, et les fiches (notes, favoris et captures dans `cache/coed/disks.json` et `cache/coed/shots/`).
* `coed/more.py` (1.11) : disque du jour, fiches de jeu et manuels, captures d'émulateur, la liste *à jouer*, playlists et radios (CoED ajoute des catégories virtuelles aux pages de catalogue d'ACIM et répond à la liste des radios de la carte, sans toucher à `cim.py`), et le mur de la semaine. `coed/bdx.py` : le parcours de Brutal Deluxe, qui réutilise celui d'Asimov.
* `coed/selfupdate.py` (1.12) : **Mettre à jour**. Télécharge les fichiers listés dans `coed/MANIFEST.json` (fait par `tools/mkmanifest.py` à chaque version ; les fichiers viennent du commit exact qu'il nomme), vérifie chaque SHA-256 et passe la main à `run.py`, qui choisit le code à lancer et revient en arrière si une version ne démarre pas.
* `coed/mame.py`, `coed/static/mame.html`, `coed/static/mame.js` (1.31) : le IIGS et l'Apple /// de ▶ Lancer ici : le téléchargement unique, ses vérifications, et la page qui démarre MAME avec le disque.
* `coed/sources.py` (1.13) : What is the 2gs? (pages de catégories, puis une page par titre) et l'Apple II Documentation Project (son `index.txt`), montrés dans l'onglet Archives et utilisés par les fiches de jeu.
* `coed/bulletin.py` (1.25) : la météo (Open-Meteo), les flux RSS et Atom, les messages, et leurs pages pour les deux programmes Apple II. Réglages dans `cache/coed/bulletin.json`.
* La police pixel est fabriquée par `tools/mkfont.py` à partir des glyphes 5×7 classiques d'Adafruit GFX, avec les accents français.

* **La famille ED.** CoED partage son allure avec les autres applis de l'auteur : l'invite `]`, le nom en pixels, les deux lettres **ED** aux six bandes de couleur, un curseur plein, et un petit « by Emmanuel D. » dans un coin (sur les programmes Apple II et IIGS, « (c) Emmanuel D. », comme les autres logiciels Apple II). Les programmes Apple II et IIGS commencent leur barre du haut par le même `]CoED` et le même curseur plein que l'écran titre. ED, ce sont les initiales de l'auteur. Couleurs, police, générateur de logo et squelette de README sont dans **[docs/BRAND.md](docs/BRAND.md)**.

---

## 12. Crédits et licences

* **CoED** : licence MIT, voir [LICENSE](LICENSE).
* **ACIM** (`cim.py`, `img2shr.py`) de Rob Perissi, licence MIT, [github.com/rperissi/acim](https://github.com/rperissi/acim). Il n'est pas inclus dans ce dépôt : le Dockerfile le télécharge à la construction.
* **CoGS** et a2cogs.com appartiennent au projet CoGS, voir [a2cogs.com](https://a2cogs.com/). CoED est un compagnon non officiel, sans lien avec lui. Les questions sur la carte elle-même vont au projet CoGS, pas ici.
* **apple2js** (l'émulateur de ▶ Lancer ici) de Will Scullin et ses contributeurs, licence MIT, [github.com/whscullin/apple2js](https://github.com/whscullin/apple2js). Il n'est pas inclus dans ce dépôt : le Dockerfile le construit à partir d'un commit épinglé.
* **MAME** (le IIGS et l'Apple /// de ▶ Lancer ici) de l'équipe MAME, GPL-2.0 ou ultérieure, [mamedev.org](https://www.mamedev.org), compilé pour le navigateur par [Internet Archive](https://archive.org/details/emularity_engine_v1). Il n'est pas inclus dans ce dépôt : CoED le télécharge quand un administrateur le demande. Les ROM des machines appartiennent à Apple.
* **cc65** (le compilateur C et sa bibliothèque, dans COED.SYSTEM), licence zlib, [cc65.github.io](https://cc65.github.io/).
* **SDK CoGS** de Rob Perissi, licence MIT, [github.com/rperissi/cogs-sdk](https://github.com/rperissi/cogs-sdk) : le code carte de COED.SYSTEM (a2/cogs.s) suit sa détection, son contrôle au départ et sa lecture. ProDOS 2.4.3 n'est pas dans ce dépôt : le NAS le télécharge depuis le [projet ProDOS-8](https://github.com/ProDOS-8/ProDOS8-Releases) (prodos8.com) quand il fabrique la disquette Apple II.
* **Météo** : données [Open-Meteo.com](https://open-meteo.com/), licence CC BY 4.0. Les titres et résumés d'actualité appartiennent à leurs éditeurs.
* **Police** : glyphes de la police 5×7 classique de la bibliothèque Adafruit GFX, © 2012 Adafruit Industries, licence BSD.
* Apple II, IIGS, ProDOS et GS/OS sont des marques d'Apple Inc. Ce projet n'est pas affilié à Apple.

<div align="center"><sub>]RUN COED</sub></div>
