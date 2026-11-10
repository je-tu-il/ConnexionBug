# 📡 Simulateur de Mauvaise Connexion & Fake Lag pour Microsoft Teams

Application avec panneau de contrôle moderne permettant d'altérer en temps réel vos flux **Audio** (voix robotique, coupures de paquets VoIP, son étouffé bas débit, grésillements) et **Vidéo** (pixelisation macroblocks, chutes de FPS, saccades, micro-freezes, gel d'image) pour simuler une connexion défaillante sur **Microsoft Teams** (compatible également avec Zoom, Google Meet et Discord).

Comprend un scénario automatisé de **dégradation progressive sur X secondes jusqu'à la déconnexion totale** (freeze sur votre tête ou écran de reconnexion Teams).

---

## 🚀 Démarrage Rapide en 3 étapes

### 1. Installation des Pilotes Virtuels (à faire une seule fois)
Pour que Teams reçoive votre flux modifié, Windows doit disposer d'une caméra et d'un micro virtuels :
1. Faites un clic droit sur **`installer_pilotes.bat`** -> **"Exécuter en tant qu'administrateur"**.
2. Le script enregistre la caméra virtuelle (`Unity Video Capture`) et ouvre l'installateur du câble audio (`VB-Audio Cable`).
3. Cliquez sur **"Install Driver"** dans la fenêtre VB-CABLE, puis redémarrez si Windows le demande.

> *Note : Si vous utilisez déjà OBS Studio avec la "Caméra virtuelle OBS", elle est également compatible automatiquement.*

---

### 2. Configuration de Microsoft Teams
Ouvrez Microsoft Teams -> **Paramètres** (les 3 points `...` en haut à droite) -> **Périphériques** :
* **Caméra** : sélectionnez **`Unity Video Capture`** (ou `OBS Virtual Camera`).
* **Microphone** : sélectionnez **`CABLE Output (VB-Audio Virtual Cable)`**.
* **Haut-parleurs** : laissez vos vrais écouteurs / haut-parleurs habituels (pour entendre les autres participants normalement).

---

### 3. Lancer le Panneau de Contrôle
Double-cliquez simplement sur **`Lancer_ConnexionBug.bat`** (ou lancez `python app.py`).

---

## 🎛️ Fonctionnalités du Panneau

### 🎥 Aperçu Vidéo & VU-Mètre en Direct
* **Écran de monitoring** : visualisez en direct exactement ce que vos interlocuteurs Teams voient (résolution, FPS, artefacts).
* **VU-mètre audio** : vérifiez que votre micro réagit bien et visualisez les coupures.
* **Option Retour Casque** : cochez *"Écouter le retour dans mon casque"* pour entendre directement l'effet de votre voix robotisée / hachée dans vos écouteurs.

---

### ⏳ Scénario : Dégradation Progressive sur X secondes
1. Choisissez la durée souhaitée avec le curseur (ex: **15 secondes**).
2. Choisissez l'action finale à la déconnexion :
   * **Geler la caméra** (freeze instantané sur votre visage actuel pendant que vous parlez).
   * **Écran de reconnexion Teams** (écran sombre avec message *"Reconnexion à la réunion en cours..."*).
3. Cliquez sur le gros bouton rouge **🚨 DÉMARRER LE DÉCROCHAGE PROGRESSIF**.
4. La dégradation démarre doucement, saccade de plus en plus, coupe les syllabes, pixelise votre image, puis s'éteint complètement au bout des X secondes.
5. À tout moment, cliquez sur **🔄 Rétablir Connexion Normale** pour revenir instantanément à un flux HD parfait.

---

### ⚡ Presets Rapides 1-Click
* 🟢 **Connexion Excellente (HD)** : Flux 100% propre, 30 FPS, aucun artefact.
* 🟡 **Léger Lag Réseau** : Micro-saccades, ~18 FPS, voix légèrement métallique.
* 🟠 **Mauvaise Connexion** : Gros pixels macroblocks 120p, ~5 FPS, voix robotisée, mots hachés.
* 🔴 **Crash Imminent (1 FPS)** : Diaporama saccadé, coupures audio drastiques.
* 💀 **Déconnexion Totale** : Image figée et micro coupé.
* ❄️ **Bouton Freeze Cam** : Fige ou défige votre image en 1 clic sans toucher au son.

---

### ⚙️ Onglet Matériel & Démo
* **Mode Démo (Mire animée)** : Si votre webcam physique est occupée ou fermée par un cache, sélectionnez *"Mire de test animée"* pour tester tous les effets visuels immédiatement avec un avatar animé et horloge.
* **Choix du Micro physique** : Sélectionnez votre micro réel (micro intégré, casque Bose, micro USB...).
* **Choix de la Sortie Virtuelle** : Sélectionnez `CABLE Input`.

---

## 📁 Structure du Projet
* `app.py` : Interface graphique CustomTkinter principale.
* `video_processor.py` : Moteur de capture webcam, filtres de macroblocking, chute de framerate, glitches et caméra virtuelle.
* `audio_processor.py` : Moteur DSP audio (ring modulation, bitcrushing, pertes de paquets, filtre bande étroite).
* `scenario_manager.py` : Gestionnaire de courbe de décrochage temporel.
* `installer_pilotes.bat` : Script d'installation automatique avec élévation UAC.
* `desinstaller_pilotes.bat` : Script de désinstallation propre.
* `Lancer_ConnexionBug.bat` : Lanceur 1-click pour l'utilisateur.
* `drivers/` : Pilotes UnityCapture et VB-CABLE inclus.
