"""
Audio Processor pour la simulation de mauvaise connexion Teams.
Gere l'acquisition micro, l'application d'effets DSP en temps reel (voix robotique,
stutter / coupures de paquets, filtre bande etroite, gresillements, coupure)
et la reemission vers le peripherique virtuel (VB-Audio Cable) et/ou ecouteurs.
"""

import threading
import time
import math
import numpy as np
import pyaudio


class AudioProcessor:
    def __init__(self, sample_rate=44100, chunk_size=1024):
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size

        self.p = pyaudio.PyAudio()
        self.in_stream = None
        self.out_stream = None
        self.monitor_stream = None

        self.is_running = False
        self.thread = None

        # Parametres de degradation (0.0 = parfait, 1.0 = deconnexion totale)
        self.degradation = 0.0
        self.manual_override = False

        # Parametres individuels
        self.robotic_intensity = 0.0     # 0.0 a 1.0
        self.packet_loss_rate = 0.0      # 0.0 a 1.0 (pourcentage de paquets perdus)
        self.stutter_intensity = 0.0     # 0.0 a 1.0 (repetition de syllabes)
        self.bandwidth_loss = 0.0        # 0.0 a 1.0 (son etouffe / bas debit telephone)
        self.noise_intensity = 0.0       # 0.0 a 1.0 (gresillement / static)
        self.is_muted = False            # Coupure totale

        # Monitoring local (entendre sa propre voix dans le casque)
        self.monitor_enabled = False
        self.monitor_device_index = None

        # Périphériques sélectionnés
        self.input_device_index = None
        self.output_device_index = None

        # Etat interne DSP
        self._carrier_phase = 0.0
        self._last_chunk = np.zeros(self.chunk_size, dtype=np.float32)
        self._stutter_buffer = np.zeros(int(sample_rate * 0.15), dtype=np.float32) # 150ms buffer
        self._stutter_repeat_counter = 0
        self._stutter_repeats_target = 0
        self._is_dropping_packet = False
        self._drop_timer = 0
        self._filter_state = 0.0

        # Mesure de niveau (VU-meter)
        self.current_input_level = 0.0
        self.current_output_level = 0.0

    def get_input_devices(self):
        """Retourne la liste des périphériques d'entrée audio."""
        devices = []
        count = self.p.get_device_count()
        for i in range(count):
            try:
                info = self.p.get_device_info_by_host_api_device_index(0, i)
            except Exception:
                try:
                    info = self.p.get_device_info_by_index(i)
                except Exception:
                    continue
            if info.get('maxInputChannels', 0) > 0:
                devices.append({
                    'index': i,
                    'name': info.get('name', f"Périphérique {i}"),
                    'channels': info.get('maxInputChannels', 1),
                    'default_rate': int(info.get('defaultSampleRate', 44100))
                })
        return devices

    def get_output_devices(self):
        """Retourne la liste des périphériques de sortie audio."""
        devices = []
        count = self.p.get_device_count()
        for i in range(count):
            try:
                info = self.p.get_device_info_by_host_api_device_index(0, i)
            except Exception:
                try:
                    info = self.p.get_device_info_by_index(i)
                except Exception:
                    continue
            if info.get('maxOutputChannels', 0) > 0:
                is_cable = 'cable' in info.get('name', '').lower()
                devices.append({
                    'index': i,
                    'name': info.get('name', f"Périphérique {i}"),
                    'channels': info.get('maxOutputChannels', 2),
                    'default_rate': int(info.get('defaultSampleRate', 44100)),
                    'is_virtual_cable': is_cable
                })
        return devices

    def set_degradation(self, level):
        """Met à jour le niveau global de dégradation (0.0 à 1.0)."""
        self.degradation = max(0.0, min(1.0, float(level)))
        if not self.manual_override:
            # Calcul automatique des sous-effets
            if self.degradation >= 0.98:
                self.is_muted = True
            else:
                self.is_muted = False
                self.robotic_intensity = min(1.0, self.degradation * 1.3)
                self.packet_loss_rate = min(0.9, (self.degradation ** 1.5) * 0.95)
                self.stutter_intensity = min(1.0, (self.degradation ** 1.2) * 1.0)
                self.bandwidth_loss = min(1.0, self.degradation * 1.2)
                self.noise_intensity = min(0.6, self.degradation * 0.4)

    def apply_dsp_effects(self, audio_data: np.ndarray) -> np.ndarray:
        """Applique les effets de dégradation audio en temps réel."""
        if len(audio_data) == 0:
            return audio_data

        # 1. Si déconnecté / muet
        if self.is_muted or self.degradation >= 0.99:
            return np.zeros_like(audio_data)

        # 2. Si aucune dégradation
        if self.degradation <= 0.01 and not self.manual_override:
            return audio_data

        processed = audio_data.copy()

        # A. Voix robotique & Ring Modulation + Bitcrushing
        if self.robotic_intensity > 0.05:
            # Fréquence de modulation métallique (typique 250 - 450 Hz)
            mod_freq = 280.0 + 180.0 * self.robotic_intensity
            t = np.arange(len(processed)) / self.sample_rate
            carrier = np.sin(2.0 * np.pi * mod_freq * t + self._carrier_phase)
            self._carrier_phase = (self._carrier_phase + 2.0 * np.pi * mod_freq * len(processed) / self.sample_rate) % (2.0 * np.pi)

            # Mélange carrier
            mix = self.robotic_intensity * 0.85
            processed = processed * ((1.0 - mix) + mix * carrier)

            # Bitcrushing (réduction du nombre de bits : de 16 bits à 3-6 bits)
            bits = max(3.0, 16.0 - 12.0 * self.robotic_intensity)
            steps = 2.0 ** (bits - 1.0)
            processed = np.round(processed * steps) / steps

        # B. Filtrage passe-bas (bas débit codec VoIP type GSM/AM)
        if self.bandwidth_loss > 0.05:
            # Facteur de lissage (alpha faible = passe bas agressif)
            alpha = max(0.04, 1.0 - 0.92 * (self.bandwidth_loss ** 1.3))
            filtered = np.empty_like(processed)
            val = self._filter_state
            for i in range(len(processed)):
                val = alpha * processed[i] + (1.0 - alpha) * val
                filtered[i] = val
            self._filter_state = val
            processed = filtered

        # C. Bégaiement / Stutter (répétition de paquets)
        if self.stutter_intensity > 0.1:
            if self._stutter_repeat_counter > 0:
                # Rejouer le buffer de stutter
                repeat_len = min(len(processed), len(self._stutter_buffer))
                processed[:repeat_len] = self._stutter_buffer[:repeat_len]
                self._stutter_repeat_counter -= 1
            else:
                # Décider aléatoirement de lancer un bégaiement
                if np.random.random() < (0.25 * self.stutter_intensity):
                    self._stutter_repeats_target = np.random.randint(2, 6)
                    self._stutter_repeat_counter = self._stutter_repeats_target
                    buf_len = min(len(processed), len(self._stutter_buffer))
                    self._stutter_buffer[:buf_len] = processed[:buf_len]

        # D. Perte de paquets / Coupures de sons (Dropout)
        if self.packet_loss_rate > 0.05:
            # Découpage virtuel en sous-paquets de ~20ms (environ 880 échantillons)
            sub_chunk = int(self.sample_rate * 0.02)
            if sub_chunk > 0:
                for start in range(0, len(processed), sub_chunk):
                    end = min(len(processed), start + sub_chunk)
                    if np.random.random() < self.packet_loss_rate:
                        # Paquet perdu : silence ou glitch court
                        processed[start:end] = 0.0

        # E. Bruit blanc / Grésillements numériques
        if self.noise_intensity > 0.05:
            noise = np.random.uniform(-1.0, 1.0, len(processed)).astype(np.float32)
            # Ajout de petits clics sporadiques
            if np.random.random() < (0.4 * self.noise_intensity):
                click_pos = np.random.randint(0, len(processed))
                click_len = min(20, len(processed) - click_pos)
                processed[click_pos:click_pos+click_len] = np.random.choice([-0.8, 0.8])
            processed = processed + noise * (self.noise_intensity * 0.06)

        # Normalisation / Soft-clipping pour éviter la saturation dure
        processed = np.clip(processed, -1.0, 1.0)
        return processed

    def _audio_loop(self):
        """Boucle de streaming audio temps réel."""
        while self.is_running:
            try:
                # Lecture des données du micro physique
                raw_in = self.in_stream.read(self.chunk_size, exception_on_overflow=False)
                audio_in = np.frombuffer(raw_in, dtype=np.int16).astype(np.float32) / 32768.0

                # Niveau input pour VU-meter
                self.current_input_level = float(np.max(np.abs(audio_in))) if len(audio_in) > 0 else 0.0

                # Application des altérations réseau
                audio_out = self.apply_dsp_effects(audio_in)

                # Niveau output pour VU-meter
                self.current_output_level = float(np.max(np.abs(audio_out))) if len(audio_out) > 0 else 0.0

                # Conversion int16
                raw_out = (audio_out * 32767.0).astype(np.int16).tobytes()

                # Envoi vers le périphérique de sortie (VB-Cable)
                if self.out_stream:
                    self.out_stream.write(raw_out, exception_on_underflow=False)

                # Envoi vers le retour casque si activé
                if self.monitor_enabled and self.monitor_stream:
                    try:
                        self.monitor_stream.write(raw_out, exception_on_underflow=False)
                    except Exception:
                        pass

            except Exception as e:
                # Si erreur de lecture, petite pause pour ne pas surcharger le CPU
                time.sleep(0.01)

    def start(self, input_index=None, output_index=None, monitor_index=None):
        """Démarre le traitement audio temps réel."""
        if self.is_running:
            self.stop()

        self.input_device_index = input_index
        self.output_device_index = output_index
        self.monitor_device_index = monitor_index

        try:
            # 1. Ouvrir le flux d'entrée
            in_kwargs = {
                'format': pyaudio.paInt16,
                'channels': 1,
                'rate': self.sample_rate,
                'input': True,
                'frames_per_buffer': self.chunk_size,
            }
            if input_index is not None:
                in_kwargs['input_device_index'] = input_index
            self.in_stream = self.p.open(**in_kwargs)

            # 2. Ouvrir le flux de sortie principal (ex: VB-Cable)
            if output_index is not None:
                out_kwargs = {
                    'format': pyaudio.paInt16,
                    'channels': 1,
                    'rate': self.sample_rate,
                    'output': True,
                    'output_device_index': output_index,
                    'frames_per_buffer': self.chunk_size,
                }
                self.out_stream = self.p.open(**out_kwargs)

            # 3. Ouvrir le flux de monitoring si activé
            if self.monitor_enabled and monitor_index is not None:
                mon_kwargs = {
                    'format': pyaudio.paInt16,
                    'channels': 1,
                    'rate': self.sample_rate,
                    'output': True,
                    'output_device_index': monitor_index,
                    'frames_per_buffer': self.chunk_size,
                }
                self.monitor_stream = self.p.open(**mon_kwargs)

            self.is_running = True
            self.thread = threading.Thread(target=self._audio_loop, daemon=True)
            self.thread.start()
            return True, "Audio démarré avec succès"
        except Exception as e:
            self.stop()
            return False, str(e)

    def stop(self):
        """Arrête le traitement audio."""
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.5)

        for s in [self.in_stream, self.out_stream, self.monitor_stream]:
            if s:
                try:
                    s.stop_stream()
                    s.close()
                except Exception:
                    pass

        self.in_stream = None
        self.out_stream = None
        self.monitor_stream = None

    def close(self):
        self.stop()
        self.p.terminate()
