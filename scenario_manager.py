"""
Scenario Manager pour la degradation progressive sur X secondes vers la deconnexion.
Gere l'evolution temporelle du niveau de degradation (lineaire ou dramatique),
met a jour simultanement l'audio et la video, puis verrouille la deconnexion finale.
"""

import threading
import time
import math


class ScenarioManager:
    def __init__(self, audio_proc, video_proc):
        self.audio_proc = audio_proc
        self.video_proc = video_proc

        self.is_running = False
        self.duration = 15.0       # Duree en secondes
        self.start_time = 0.0
        self.elapsed = 0.0
        self.curve = 'dramatic'    # 'linear' ou 'dramatic' (exponentiel)
        self.disconnect_style = 'freeze' # 'freeze' ou 'reconnect_screen'

        self.is_disconnected = False
        self.thread = None
        self.on_update_callback = None
        self.on_complete_callback = None

    def start_degradation(self, duration=15.0, curve='dramatic', disconnect_style='freeze', on_update=None, on_complete=None):
        """Demarre le compte a rebours de degradation progressive."""
        if self.is_running:
            self.stop()

        self.duration = max(2.0, float(duration))
        self.curve = curve
        self.disconnect_style = disconnect_style
        self.on_update_callback = on_update
        self.on_complete_callback = on_complete

        self.is_running = True
        self.is_disconnected = False
        self.start_time = time.time()
        self.elapsed = 0.0

        # S'assurer que le mode manuel est desactive pour suivre le slider automatique
        self.audio_proc.manual_override = False
        self.video_proc.manual_override = False
        self.video_proc.freeze_enabled = False
        self.video_proc.show_disconnect_screen = False

        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()

    def _compute_level(self, progress: float) -> float:
        """Calcule le niveau de degradation (0.0 a 1.0) selon la progression (0.0 a 1.0)."""
        p = max(0.0, min(1.0, progress))
        if self.curve == 'linear':
            return p
        elif self.curve == 'dramatic':
            # Depart calme (0 a 30%), puis degradation rapide (30 a 80%), crash total a la fin
            if p < 0.3:
                return p * 0.4
            elif p < 0.75:
                return 0.12 + ((p - 0.3) / 0.45) * 0.55
            else:
                return 0.67 + ((p - 0.75) / 0.25) * 0.33
        return p

    def _run_loop(self):
        """Boucle d'animation de la degradation."""
        while self.is_running:
            now = time.time()
            self.elapsed = now - self.start_time
            progress = min(1.0, self.elapsed / self.duration)
            level = self._compute_level(progress)

            # Application du niveau
            self.audio_proc.set_degradation(level)
            self.video_proc.set_degradation(level)

            # Callback d'actualisation de l'interface graphique
            remaining = max(0.0, self.duration - self.elapsed)
            if self.on_update_callback:
                try:
                    self.on_update_callback(progress, level, remaining)
                except Exception:
                    pass

            # Fin du scenario : Deconnexion atteinte !
            if progress >= 1.0:
                self.is_running = False
                self.is_disconnected = True
                
                # Verrouiller l'etat final
                self.audio_proc.set_degradation(1.0)
                self.audio_proc.is_muted = True

                if self.disconnect_style == 'freeze':
                    self.video_proc.freeze_enabled = True
                    self.video_proc.show_disconnect_screen = False
                else:
                    self.video_proc.freeze_enabled = False
                    self.video_proc.show_disconnect_screen = True

                if self.on_complete_callback:
                    try:
                        self.on_complete_callback()
                    except Exception:
                        pass
                break

            time.sleep(0.05)

    def stop(self):
        """Annule le scenario en cours sans retablir la connexion."""
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.3)

    def restore_connection(self):
        """Retablit instantanement une connexion excellente (0.0)."""
        self.stop()
        self.is_disconnected = False
        self.elapsed = 0.0

        self.audio_proc.manual_override = False
        self.video_proc.manual_override = False
        self.video_proc.freeze_enabled = False
        self.video_proc.show_disconnect_screen = False

        self.audio_proc.set_degradation(0.0)
        self.video_proc.set_degradation(0.0)

        if self.on_update_callback:
            try:
                self.on_update_callback(0.0, 0.0, self.duration)
            except Exception:
                pass
