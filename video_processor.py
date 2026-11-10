"""
Video Processor pour la simulation de mauvaise connexion Teams.
Gere la capture webcam (ou mire de test animee), l'application d'effets visuels
(pixelisation macroblocks, framerate reduit / saccades, micro-freezes, glitches de compression,
gel d'image, ecran de reconnexion Teams) et l'envoi vers la webcam virtuelle (UnityCapture / OBS).
"""

import threading
import time
import math
import cv2
import numpy as np
from PIL import Image

try:
    import pyvirtualcam
    HAS_PYVIRTUALCAM = True
except ImportError:
    HAS_PYVIRTUALCAM = False


class VideoProcessor:
    def __init__(self, width=1280, height=720, fps=30):
        self.width = width
        self.height = height
        self.fps = fps

        self.cap = None
        self.vcam = None
        self.is_running = False
        self.thread = None

        # Parametres de degradation (0.0 = HD parfait, 1.0 = deconnecte)
        self.degradation = 0.0
        self.manual_override = False

        # Parametres d'effets individuels
        self.pixelation_factor = 1.0    # 1.0 (aucun) a 40.0 (tres gros pixels)
        self.target_fps = 30.0          # 30.0 a 0.5 fps
        self.glitch_intensity = 0.0     # 0.0 a 1.0 (deplacement tranches + chrominance)
        self.freeze_enabled = False     # Geler l'image actuelle
        self.show_disconnect_screen = False # Afficher l'ecran "Reconnexion..."
        self.use_test_pattern = False   # Utiliser la mire de test si webcam indisponible

        # Etat interne
        self._last_processed_frame = None
        self._frozen_frame = None
        self._last_frame_time = 0.0
        self._jitter_freeze_until = 0.0
        self._current_frame_for_gui = None
        self._frame_lock = threading.Lock()
        self._animation_counter = 0

        # Statut camera virtuelle
        self.virtual_cam_status = "Non démarré"
        self.virtual_cam_active = False

    def get_available_cameras(self):
        """Detecte les cameras disponibles."""
        cams = []
        # Index 0 standard
        cams.append({'index': 0, 'name': 'Webcam principale (Index 0)'})
        cams.append({'index': 1, 'name': 'Webcam secondaire (Index 1)'})
        cams.append({'index': -1, 'name': 'Mire de test animée (Mode démo)'})
        return cams

    def set_degradation(self, level):
        """Met à jour le niveau global de dégradation (0.0 à 1.0)."""
        self.degradation = max(0.0, min(1.0, float(level)))
        if not self.manual_override:
            if self.degradation >= 0.98:
                self.show_disconnect_screen = True
                self.target_fps = 0.5
            else:
                self.show_disconnect_screen = False
                # Pixelisation : passe de 1.0 a 35.0
                self.pixelation_factor = 1.0 + (self.degradation ** 1.8) * 34.0
                # FPS : passe de 30 a 1 fps
                self.target_fps = max(1.0, 30.0 * (1.0 - (self.degradation ** 0.8) * 0.96))
                # Glitchs
                self.glitch_intensity = min(1.0, (self.degradation ** 1.4) * 1.2)

    def _generate_test_pattern(self) -> np.ndarray:
        """Genere une mire animee réaliste (silhouette visage + horloge + decor)."""
        self._animation_counter += 1
        t = self._animation_counter / 30.0

        # Fond degrade bureau/bureau de travail
        img = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        # Gradient de fond
        for y in range(self.height):
            c = int(35 + 30 * (y / self.height))
            img[y, :] = [c + 10, c, c - 5]

        # Dessin silhouette personne animee (respiration et mouvement legere)
        head_x = int(self.width // 2 + 15 * math.sin(t * 1.2))
        head_y = int(self.height // 2 - 40 + 8 * math.cos(t * 1.5))
        
        # Corps / Epaules
        cv2.ellipse(img, (head_x, head_y + 240), (220, 140), 0, 0, 360, (70, 70, 95), -1)
        # Tete
        cv2.circle(img, (head_x, head_y), 95, (215, 180, 160), -1)
        # Cheveux
        cv2.ellipse(img, (head_x, head_y - 30), (100, 75), 0, 180, 360, (50, 40, 35), -1)
        # Yeux
        blink = math.sin(t * 2.5) > 0.96
        eye_h = 2 if blink else 10
        cv2.ellipse(img, (head_x - 35, head_y - 10), (14, eye_h), 0, 0, 360, (40, 30, 30), -1)
        cv2.ellipse(img, (head_x + 35, head_y - 10), (14, eye_h), 0, 0, 360, (40, 30, 30), -1)
        # Sourire
        cv2.ellipse(img, (head_x, head_y + 40), (30, 15), 0, 0, 180, (150, 60, 60), 3)

        # Horloge en direct et badge "SIMULATION WEBCAM"
        now_str = time.strftime("%H:%M:%S")
        cv2.rectangle(img, (30, 30), (390, 100), (25, 25, 25), -1)
        cv2.rectangle(img, (30, 30), (390, 100), (0, 200, 120), 2)
        cv2.putText(img, f"Mire Test - {now_str}", (45, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        return img

    def apply_video_effects(self, frame: np.ndarray) -> np.ndarray:
        """Applique les effets de mauvaise connexion sur l'image."""
        now = time.time()

        # 1. Ecran de Deconnexion Teams
        if self.show_disconnect_screen or self.degradation >= 0.99:
            # Assombrir et flouter la derniere image
            base = frame.copy() if frame is not None else np.zeros((self.height, self.width, 3), dtype=np.uint8)
            overlay = (base * 0.25).astype(np.uint8)
            
            # Carte d'alerte style Microsoft Teams
            cx, cy = self.width // 2, self.height // 2
            cv2.rectangle(overlay, (cx - 280, cy - 80), (cx + 280, cy + 80), (30, 30, 35), -1)
            cv2.rectangle(overlay, (cx - 280, cy - 80), (cx + 280, cy + 80), (90, 80, 180), 2)

            # Texte d'avertissement Teams
            dots = "." * (int(now * 3) % 4)
            cv2.putText(overlay, "Reconnexion a la reunion en cours" + dots, (cx - 240, cy - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)
            cv2.putText(overlay, "Qualite du reseau insuffisante", (cx - 160, cy + 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (140, 140, 240), 1)
            return overlay

        # 2. Gel d'image manuel
        if self.freeze_enabled:
            if self._frozen_frame is None and frame is not None:
                self._frozen_frame = frame.copy()
            return self._frozen_frame if self._frozen_frame is not None else frame
        else:
            self._frozen_frame = None

        # 3. Micro-freezes / Jitter reseau
        if self.degradation > 0.15:
            if now < self._jitter_freeze_until and self._last_processed_frame is not None:
                return self._last_processed_frame
            
            # Declenchement d'un freeze aleatoire de paquet perdu
            freeze_prob = 0.08 * (self.degradation ** 1.3)
            if np.random.random() < freeze_prob:
                freeze_duration = np.random.uniform(0.2, 0.3 + 1.2 * self.degradation)
                self._jitter_freeze_until = now + freeze_duration
                if self._last_processed_frame is not None:
                    return self._last_processed_frame

        # 4. Controle du Framerate (saccades / diaporama)
        min_interval = 1.0 / max(0.5, self.target_fps)
        if (now - self._last_frame_time) < min_interval and self._last_processed_frame is not None:
            return self._last_processed_frame

        self._last_frame_time = now
        processed = frame.copy()

        # 5. Pixelisation / Baisse drastique de debit (Macroblocking)
        if self.pixelation_factor > 1.2:
            scale = max(2, int(self.pixelation_factor))
            small_w = max(4, self.width // scale)
            small_h = max(4, self.height // scale)
            # Sous-echantillonnage puis redimensionnement au plus proche (Nearest)
            small = cv2.resize(processed, (small_w, small_h), interpolation=cv2.INTER_LINEAR)
            processed = cv2.resize(small, (self.width, self.height), interpolation=cv2.INTER_NEAREST)

        # 6. Glitches de compression et artefacts de tranches (P-frame drop)
        if self.glitch_intensity > 0.05:
            h, w, _ = processed.shape
            num_glitches = int(self.glitch_intensity * 6)
            for _ in range(num_glitches):
                if np.random.random() < (0.4 + 0.6 * self.glitch_intensity):
                    # Tranche horizontale decalee
                    slice_y = np.random.randint(0, h - 20)
                    slice_h = np.random.randint(8, max(12, int(h * 0.15 * self.glitch_intensity)))
                    slice_h = min(slice_h, h - slice_y)
                    shift = np.random.randint(-int(w * 0.25 * self.glitch_intensity), int(w * 0.25 * self.glitch_intensity) + 1)
                    
                    if shift != 0 and slice_h > 0:
                        processed[slice_y:slice_y+slice_h] = np.roll(processed[slice_y:slice_y+slice_h], shift, axis=1)

            # Aberration chromatique (decalage canal rouge ou vert)
            if self.glitch_intensity > 0.3 and np.random.random() < (self.glitch_intensity * 0.5):
                color_shift = int(12 * self.glitch_intensity)
                processed[:, :, 0] = np.roll(processed[:, :, 0], color_shift, axis=1) # Decalage bleu
                processed[:, :, 2] = np.roll(processed[:, :, 2], -color_shift, axis=1) # Decalage rouge

        self._last_processed_frame = processed
        return processed

    def _video_loop(self):
        """Boucle principale de capture, traitement et emission de la video."""
        while self.is_running:
            frame = None
            if self.use_test_pattern or self.cap is None:
                frame = self._generate_test_pattern()
            else:
                ret, captured = self.cap.read()
                if ret and captured is not None:
                    # Redimensionnement a la taille cible
                    if captured.shape[1] != self.width or captured.shape[0] != self.height:
                        frame = cv2.resize(captured, (self.width, self.height))
                    else:
                        frame = captured
                else:
                    # Fallback mire si la camera ne renvoie rien
                    frame = self._generate_test_pattern()

            # Application des degradations
            processed_bgr = self.apply_video_effects(frame)

            # Envoi vers la webcam virtuelle pyvirtualcam (attend du RGB)
            if self.vcam is not None:
                try:
                    processed_rgb = cv2.cvtColor(processed_bgr, cv2.COLOR_BGR2RGB)
                    self.vcam.send(processed_rgb)
                    self.vcam.sleep_until_next_frame()
                except Exception as e:
                    pass

            # Mise a disposition de la derniere image pour l'apercu GUI
            with self._frame_lock:
                self._current_frame_for_gui = processed_bgr

            # Petite pause si pas de vcam pour cadencer a ~30 fps
            if self.vcam is None:
                time.sleep(1.0 / self.fps)

    def get_preview_image(self, target_w=640, target_h=360):
        """Retourne l'image actuelle sous forme de PIL Image pour l'interface graphique."""
        with self._frame_lock:
            if self._current_frame_for_gui is None:
                return None
            frame = self._current_frame_for_gui.copy()

        # Redimensionner pour le widget d'apercu
        resized = cv2.resize(frame, (target_w, target_h))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)

    def start(self, camera_index=0):
        """Demarre la capture webcam et la webcam virtuelle."""
        if self.is_running:
            self.stop()

        self.use_test_pattern = (camera_index == -1)

        # 1. Demarrage capture physique
        if not self.use_test_pattern:
            try:
                # Tenter CAP_DSHOW en premier sur Windows
                self.cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
                if not self.cap.isOpened():
                    self.cap = cv2.VideoCapture(camera_index)
                
                if self.cap.isOpened():
                    self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                    self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                    self.cap.set(cv2.CAP_PROP_FPS, self.fps)
                else:
                    self.cap = None
                    self.use_test_pattern = True
            except Exception:
                self.cap = None
                self.use_test_pattern = True

        # 2. Demarrage webcam virtuelle
        self.virtual_cam_active = False
        if HAS_PYVIRTUALCAM:
            # Tester backend unitycapture puis obs
            backends_to_try = ['unitycapture', 'obs']
            for b in backends_to_try:
                try:
                    self.vcam = pyvirtualcam.Camera(width=self.width, height=self.height, fps=self.fps, backend=b, fmt=pyvirtualcam.PixelFormat.RGB)
                    self.virtual_cam_status = f"🟢 Connecté ({b.upper()} : {self.vcam.device})"
                    self.virtual_cam_active = True
                    break
                except Exception:
                    continue

            if not self.virtual_cam_active:
                self.virtual_cam_status = "⚠️ Pilote virtuel non installé (Lancez installer_pilotes.bat)"
        else:
            self.virtual_cam_status = "⚠️ Bibliothèque pyvirtualcam manquante"

        self.is_running = True
        self.thread = threading.Thread(target=self._video_loop, daemon=True)
        self.thread.start()
        return True, self.virtual_cam_status

    def stop(self):
        """Arrete le flux video."""
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.5)

        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

        if self.vcam:
            try:
                self.vcam.close()
            except Exception:
                pass
            self.vcam = None

        self.virtual_cam_active = False
