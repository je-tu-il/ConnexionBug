"""
Application Principale : Panneau de controle Bad Connection / Fake Lag pour Microsoft Teams.
Interface moderne Dark Mode avec CustomTkinter, visualisation temps reel,
presets 1-click, scenario de degradation progressive sur X secondes et routage Teams.
"""

import os
import sys
import time
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
from PIL import Image

from audio_processor import AudioProcessor
from video_processor import VideoProcessor
from scenario_manager import ScenarioManager

# Configuration globale CustomTkinter
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class FakeConnectionApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Teams Bad Connection Simulator - Fake Lag Panel")
        self.geometry("1100x720")
        self.minsize(980, 680)

        # Moteurs de traitement
        self.audio_proc = AudioProcessor()
        self.video_proc = VideoProcessor(width=1280, height=720, fps=30)
        self.scenario = ScenarioManager(self.audio_proc, self.video_proc)

        # Variables de contrôle
        self.var_global_degradation = ctk.DoubleVar(value=0.0)
        self.var_scenario_duration = ctk.IntVar(value=15)
        self.var_disconnect_style = ctk.StringVar(value="freeze")
        self.var_freeze = ctk.BooleanVar(value=False)
        self.var_monitor_enabled = ctk.BooleanVar(value=False)

        # Construction de l'interface
        self._build_ui()

        # Démarrage des moteurs
        self._init_streams()

        # Boucle d'actualisation de l'affichage vidéo & VU-mètre
        self._is_gui_running = True
        self._update_gui_loop()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        # Header / Barre supérieure
        header_frame = ctk.CTkFrame(self, height=55, corner_radius=0, fg_color="#181824")
        header_frame.pack(fill="x", side="top")

        title_lbl = ctk.CTkLabel(
            header_frame,
            text="📡 SIMULATEUR DE MAUVAISE CONNEXION TEAMS",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#6366F1"
        )
        title_lbl.pack(side="left", padx=20, pady=10)

        # Bouton aide pilotes
        btn_driver_help = ctk.CTkButton(
            header_frame,
            text="⚙️ Installer Pilotes Virtuels",
            command=self._launch_driver_installer,
            fg_color="#334155",
            hover_color="#475569",
            height=32,
            font=ctk.CTkFont(size=12, weight="bold")
        )
        btn_driver_help.pack(side="right", padx=15, pady=10)

        # Conteneur principal 2 colonnes
        main_container = ctk.CTkFrame(self, fg_color="transparent")
        main_container.pack(fill="both", expand=True, padx=15, pady=15)

        # Colonne Gauche : Apercu Direct & Status
        left_col = ctk.CTkFrame(main_container, width=540, fg_color="#1E1E2D", corner_radius=12)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 10))

        # Colonne Droite : Commandes & Scenario
        right_col = ctk.CTkFrame(main_container, width=500, fg_color="#1E1E2D", corner_radius=12)
        right_col.pack(side="right", fill="both", expand=True, padx=(10, 0))

        self._build_left_column(left_col)
        self._build_right_column(right_col)

    def _build_left_column(self, parent):
        # Titre Apercu
        lbl_preview_title = ctk.CTkLabel(
            parent,
            text="🎥 Aperçu du Flux Sortant (Ce que Teams verra)",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        lbl_preview_title.pack(anchor="w", padx=15, pady=(15, 8))

        # Zone d'image vidéo
        self.preview_box = ctk.CTkLabel(parent, text="Chargement du flux vidéo...", width=480, height=270, fg_color="#0F0F17", corner_radius=8)
        self.preview_box.pack(padx=15, pady=5, fill="x")

        # Badges statistiques vidéo en direct
        stats_frame = ctk.CTkFrame(parent, fg_color="#252538", height=38, corner_radius=6)
        stats_frame.pack(fill="x", padx=15, pady=6)

        self.lbl_stat_fps = ctk.CTkLabel(stats_frame, text="FPS : 30.0", font=ctk.CTkFont(size=11, weight="bold"), text_color="#10B981")
        self.lbl_stat_fps.pack(side="left", padx=15)

        self.lbl_stat_quality = ctk.CTkLabel(stats_frame, text="Qualité : HD 720p", font=ctk.CTkFont(size=11), text_color="#94A3B8")
        self.lbl_stat_quality.pack(side="left", padx=15)

        self.lbl_stat_net = ctk.CTkLabel(stats_frame, text="Réseau : Excellent", font=ctk.CTkFont(size=11, weight="bold"), text_color="#10B981")
        self.lbl_stat_net.pack(side="right", padx=15)

        # Indicateur Niveau Audio (VU-Mètre)
        audio_meter_frame = ctk.CTkFrame(parent, fg_color="transparent")
        audio_meter_frame.pack(fill="x", padx=15, pady=(8, 4))

        lbl_vu = ctk.CTkLabel(audio_meter_frame, text="Niveau Micro :", font=ctk.CTkFont(size=12))
        lbl_vu.pack(side="left")

        self.vu_bar = ctk.CTkProgressBar(audio_meter_frame, height=12, progress_color="#10B981")
        self.vu_bar.pack(side="left", fill="x", expand=True, padx=10)
        self.vu_bar.set(0.0)

        # Cartes d'état périphériques virtuels
        status_card = ctk.CTkFrame(parent, fg_color="#171723", corner_radius=8)
        status_card.pack(fill="both", expand=True, padx=15, pady=(10, 15))

        lbl_status_header = ctk.CTkLabel(status_card, text="Périphériques Teams :", font=ctk.CTkFont(size=12, weight="bold"))
        lbl_status_header.pack(anchor="w", padx=12, pady=(8, 4))

        self.lbl_vcam_info = ctk.CTkLabel(status_card, text="📹 Caméra : Recherche...", font=ctk.CTkFont(size=11), text_color="#94A3B8")
        self.lbl_vcam_info.pack(anchor="w", padx=15, pady=2)

        self.lbl_vaudio_info = ctk.CTkLabel(status_card, text="🎙️ Micro : CABLE Input / Output", font=ctk.CTkFont(size=11), text_color="#94A3B8")
        self.lbl_vaudio_info.pack(anchor="w", padx=15, pady=2)

        # Retour casque toggle
        monitor_frame = ctk.CTkFrame(status_card, fg_color="transparent")
        monitor_frame.pack(fill="x", padx=12, pady=6)

        self.chk_monitor = ctk.CTkCheckBox(
            monitor_frame,
            text="Écouter le retour dans mon casque (Test direct)",
            variable=self.var_monitor_enabled,
            command=self._toggle_monitor,
            font=ctk.CTkFont(size=11)
        )
        self.chk_monitor.pack(side="left")

    def _build_right_column(self, parent):
        # Système d'onglets pour garder une vue claire et puissante
        tabview = ctk.CTkTabview(parent, fg_color="transparent")
        tabview.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        tab_scenario = tabview.add("🚀 Déconnexion Progressive")
        tab_presets = tabview.add("⚡ Presets Rapides")
        tab_devices = tabview.add("⚙️ Matériel & Réglages")

        self._build_scenario_tab(tab_scenario)
        self._build_presets_tab(tab_presets)
        self._build_devices_tab(tab_devices)

    def _build_scenario_tab(self, parent):
        # Section centrale pour le scénario demandé : Dégradation progressive sur X secondes
        lbl_title = ctk.CTkLabel(
            parent,
            text="Scénario : Dégradation Progressive jusqu'au Crash",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#F8FAFC"
        )
        lbl_title.pack(anchor="w", pady=(5, 4))

        lbl_desc = ctk.CTkLabel(
            parent,
            text="Simule une perte de connexion naturelle qui empire seconde par seconde,\npuis se fige ou affiche la déconnexion Teams.",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8",
            justify="left"
        )
        lbl_desc.pack(anchor="w", pady=(0, 10))

        # Slider durée X secondes
        dur_card = ctk.CTkFrame(parent, fg_color="#252538", corner_radius=8)
        dur_card.pack(fill="x", pady=8, padx=5)

        dur_top = ctk.CTkFrame(dur_card, fg_color="transparent")
        dur_top.pack(fill="x", padx=12, pady=(8, 2))

        ctk.CTkLabel(dur_top, text="Durée avant coupure totale :", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left")
        self.lbl_duration_val = ctk.CTkLabel(dur_top, text="15 secondes", font=ctk.CTkFont(size=13, weight="bold"), text_color="#6366F1")
        self.lbl_duration_val.pack(side="right")

        self.slider_duration = ctk.CTkSlider(
            dur_card,
            from_=5,
            to=60,
            number_of_steps=55,
            variable=self.var_scenario_duration,
            command=self._on_duration_slider
        )
        self.slider_duration.pack(fill="x", padx=12, pady=(4, 10))

        # Style de déconnexion finale
        style_frame = ctk.CTkFrame(parent, fg_color="transparent")
        style_frame.pack(fill="x", pady=6, padx=5)

        ctk.CTkLabel(style_frame, text="Action finale à la déconnexion :", font=ctk.CTkFont(size=12)).pack(anchor="w", pady=(0, 4))

        radio_frame = ctk.CTkFrame(style_frame, fg_color="transparent")
        radio_frame.pack(fill="x")

        ctk.CTkRadioButton(
            radio_frame,
            text="Geler la webcam (Freeze sur votre tête)",
            variable=self.var_disconnect_style,
            value="freeze",
            font=ctk.CTkFont(size=11)
        ).pack(side="left", padx=(0, 15))

        ctk.CTkRadioButton(
            radio_frame,
            text="Écran noir 'Reconnexion Teams...'",
            variable=self.var_disconnect_style,
            value="reconnect_screen",
            font=ctk.CTkFont(size=11)
        ).pack(side="left")

        # Barre de progression et compte à rebours
        self.progress_frame = ctk.CTkFrame(parent, fg_color="#181824", corner_radius=8)
        self.progress_frame.pack(fill="x", pady=(12, 10), padx=5)

        prog_top = ctk.CTkFrame(self.progress_frame, fg_color="transparent")
        prog_top.pack(fill="x", padx=12, pady=(8, 2))

        self.lbl_scenario_status = ctk.CTkLabel(prog_top, text="Statut : Prêt", font=ctk.CTkFont(size=12, weight="bold"), text_color="#94A3B8")
        self.lbl_scenario_status.pack(side="left")

        self.lbl_countdown = ctk.CTkLabel(prog_top, text="-- s", font=ctk.CTkFont(size=13, weight="bold"), text_color="#F59E0B")
        self.lbl_countdown.pack(side="right")

        self.scenario_prog_bar = ctk.CTkProgressBar(self.progress_frame, height=14, progress_color="#F59E0B")
        self.scenario_prog_bar.pack(fill="x", padx=12, pady=(4, 10))
        self.scenario_prog_bar.set(0.0)

        # Boutons d'action principaux
        self.btn_start_scenario = ctk.CTkButton(
            parent,
            text="🚨 DÉMARRER LE DÉCROCHAGE PROGRESSIF",
            command=self._toggle_scenario,
            height=46,
            fg_color="#DC2626",
            hover_color="#B91C1C",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.btn_start_scenario.pack(fill="x", pady=(5, 6), padx=5)

        self.btn_reset = ctk.CTkButton(
            parent,
            text="🔄 Rétablir Connexion Normale (Annuler)",
            command=self._restore_normal,
            height=36,
            fg_color="#10B981",
            hover_color="#059669",
            font=ctk.CTkFont(size=12, weight="bold")
        )
        self.btn_reset.pack(fill="x", pady=(0, 5), padx=5)

    def _build_presets_tab(self, parent):
        lbl_info = ctk.CTkLabel(
            parent,
            text="Changement instantané de la qualité réseau :",
            font=ctk.CTkFont(size=12, weight="bold")
        )
        lbl_info.pack(anchor="w", pady=(8, 8))

        presets = [
            ("🟢 Connexion Excellente (HD)", 0.0, "#10B981", "#059669", "Qualité 100% nette, aucun glitch"),
            ("🟡 Léger Lag Réseau", 0.30, "#EAB308", "#CA8A04", "Microsaccades d'image, voix légèrement métallique"),
            ("🟠 Mauvaise Connexion", 0.65, "#F97316", "#EA580C", "Gros pixels macroblocks, voix robotisée hachée"),
            ("🔴 Crash Imminent (1 FPS)", 0.88, "#EF4444", "#DC2626", "Diaporama 1 fps, hachures audio sévères"),
            ("💀 Déconnexion Totale", 1.0, "#7F1D1D", "#991B1B", "Webcam figée et micro coupé instantanément")
        ]

        for text, val, col, hov, sub in presets:
            btn_frame = ctk.CTkFrame(parent, fg_color="#252538", corner_radius=6)
            btn_frame.pack(fill="x", pady=4)

            btn = ctk.CTkButton(
                btn_frame,
                text=text,
                command=lambda v=val: self._apply_preset(v),
                fg_color=col,
                hover_color=hov,
                width=240,
                height=34,
                font=ctk.CTkFont(size=12, weight="bold")
            )
            btn.pack(side="left", padx=8, pady=6)

            ctk.CTkLabel(btn_frame, text=sub, font=ctk.CTkFont(size=10), text_color="#94A3B8").pack(side="left", padx=10)

        # Bouton gel indépendant
        freeze_card = ctk.CTkFrame(parent, fg_color="#1F2937", corner_radius=6)
        freeze_card.pack(fill="x", pady=(15, 5))

        self.btn_toggle_freeze = ctk.CTkButton(
            freeze_card,
            text="❄️ Figer / Défiger la caméra maintenant",
            command=self._toggle_manual_freeze,
            fg_color="#4B5563",
            hover_color="#374151",
            height=36,
            font=ctk.CTkFont(size=12, weight="bold")
        )
        self.btn_toggle_freeze.pack(fill="x", padx=10, pady=8)

    def _build_devices_tab(self, parent):
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        # 1. Sélection Vidéo
        ctk.CTkLabel(scroll, text="Source Caméra d'entrée :", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=(5, 2))
        cam_list = self.video_proc.get_available_cameras()
        cam_names = [f"{c['name']}" for c in cam_list]
        self.combo_cam = ctk.CTkComboBox(scroll, values=cam_names, command=self._on_cam_changed, height=32)
        self.combo_cam.pack(fill="x", pady=(0, 10))
        self.combo_cam.set(cam_names[0])

        # 2. Sélection Microphone physique
        ctk.CTkLabel(scroll, text="Microphone d'entrée (Votre vrai micro) :", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=(5, 2))
        in_devs = self.audio_proc.get_input_devices()
        in_names = [f"[{d['index']}] {d['name']}" for d in in_devs] if in_devs else ["Aucun micro détecté"]
        self.combo_in_mic = ctk.CTkComboBox(scroll, values=in_names, command=self._on_audio_device_changed, height=32)
        self.combo_in_mic.pack(fill="x", pady=(0, 10))
        if in_names:
            self.combo_in_mic.set(in_names[0])

        # 3. Sortie Virtuelle Micro (pour Teams)
        ctk.CTkLabel(scroll, text="Sortie Micro Virtuel (ex: CABLE Input) :", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=(5, 2))
        out_devs = self.audio_proc.get_output_devices()
        out_names = [f"[{d['index']}] {d['name']}" for d in out_devs] if out_devs else ["Aucune sortie détectée"]
        self.combo_out_cable = ctk.CTkComboBox(scroll, values=out_names, command=self._on_audio_device_changed, height=32)
        self.combo_out_cable.pack(fill="x", pady=(0, 10))
        
        # Sélectionner VB-Cable automatiquement si trouvé
        for name in out_names:
            if "cable input" in name.lower():
                self.combo_out_cable.set(name)
                break
        else:
            if out_names:
                self.combo_out_cable.set(out_names[0])

        # 4. Sortie Casque Monitoring
        ctk.CTkLabel(scroll, text="Casque pour retour audio personnel :", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=(5, 2))
        self.combo_monitor = ctk.CTkComboBox(scroll, values=out_names, command=self._on_audio_device_changed, height=32)
        self.combo_monitor.pack(fill="x", pady=(0, 10))
        if out_names:
            self.combo_monitor.set(out_names[0])

    def _init_streams(self):
        """Initialise la vidéo et l'audio."""
        # 1. Démarrer vidéo
        self.video_proc.start(camera_index=0)
        self.lbl_vcam_info.configure(text=f"📹 Caméra virtuelle : {self.video_proc.virtual_cam_status}")

        # 2. Démarrer audio
        self._restart_audio()

    def _restart_audio(self):
        in_idx = self._parse_device_index(self.combo_in_mic.get())
        out_idx = self._parse_device_index(self.combo_out_cable.get())
        mon_idx = self._parse_device_index(self.combo_monitor.get())

        success, msg = self.audio_proc.start(input_index=in_idx, output_index=out_idx, monitor_index=mon_idx)
        if success:
            out_name = self.combo_out_cable.get()
            self.lbl_vaudio_info.configure(text=f"🎙️ Micro redirigé vers : {out_name[:35]}...")
        else:
            self.lbl_vaudio_info.configure(text=f"⚠️ Audio : {msg[:40]}...")

    def _parse_device_index(self, combo_str):
        if not combo_str or "[" not in combo_str or "]" not in combo_str:
            return None
        try:
            return int(combo_str.split("[")[1].split("]")[0])
        except Exception:
            return None

    def _on_duration_slider(self, val):
        self.lbl_duration_val.configure(text=f"{int(val)} secondes")

    def _apply_preset(self, level):
        self.scenario.stop()
        self.scenario.is_disconnected = False
        self.scenario_prog_bar.set(level)
        self.lbl_scenario_status.configure(text="Statut : Preset actif", text_color="#6366F1")
        self.lbl_countdown.configure(text="-- s")
        self.btn_start_scenario.configure(text="🚨 DÉMARRER LE DÉCROCHAGE PROGRESSIF", fg_color="#DC2626")

        self.audio_proc.manual_override = False
        self.video_proc.manual_override = False
        self.video_proc.freeze_enabled = (level >= 0.99 and self.var_disconnect_style.get() == "freeze")
        self.video_proc.show_disconnect_screen = (level >= 0.99 and self.var_disconnect_style.get() != "freeze")
        
        self.audio_proc.set_degradation(level)
        self.video_proc.set_degradation(level)
        self._update_stats_display(level)

    def _toggle_manual_freeze(self):
        self.video_proc.freeze_enabled = not self.video_proc.freeze_enabled
        if self.video_proc.freeze_enabled:
            self.btn_toggle_freeze.configure(text="▶️ Défiger la caméra (Reprendre le flux)", fg_color="#DC2626")
        else:
            self.btn_toggle_freeze.configure(text="❄️ Figer la caméra maintenant", fg_color="#4B5563")

    def _toggle_scenario(self):
        if self.scenario.is_running:
            self.scenario.stop()
            self.btn_start_scenario.configure(text="🚨 DÉMARRER LE DÉCROCHAGE PROGRESSIF", fg_color="#DC2626")
            self.lbl_scenario_status.configure(text="Statut : Interrompu", text_color="#EF4444")
        else:
            duration = float(self.var_scenario_duration.get())
            style = self.var_disconnect_style.get()

            self.btn_start_scenario.configure(text="⏹️ INTERROMPRE LE SCÉNARIO", fg_color="#F59E0B")
            self.lbl_scenario_status.configure(text="Statut : Dégradation en cours...", text_color="#F59E0B")

            self.scenario.start_degradation(
                duration=duration,
                curve='dramatic',
                disconnect_style=style,
                on_update=self._on_scenario_tick,
                on_complete=self._on_scenario_complete
            )

    def _on_scenario_tick(self, progress, level, remaining):
        self.scenario_prog_bar.set(progress)
        self.lbl_countdown.configure(text=f"{remaining:.1f} s")
        self._update_stats_display(level)

    def _on_scenario_complete(self):
        self.scenario_prog_bar.set(1.0)
        self.lbl_countdown.configure(text="0.0 s")
        self.lbl_scenario_status.configure(text="💀 DÉCONNECTÉ (Flux coupé)", text_color="#EF4444")
        self.btn_start_scenario.configure(text="🚨 RELANCER LE DÉCROCHAGE", fg_color="#DC2626")
        self._update_stats_display(1.0)

    def _restore_normal(self):
        self.scenario.restore_connection()
        self.scenario_prog_bar.set(0.0)
        self.lbl_countdown.configure(text="-- s")
        self.lbl_scenario_status.configure(text="Statut : Connexion Normale", text_color="#10B981")
        self.btn_start_scenario.configure(text="🚨 DÉMARRER LE DÉCROCHAGE PROGRESSIF", fg_color="#DC2626")
        self.btn_toggle_freeze.configure(text="❄️ Figer la caméra maintenant", fg_color="#4B5563")
        self._update_stats_display(0.0)

    def _update_stats_display(self, level):
        if level <= 0.05:
            self.lbl_stat_fps.configure(text="FPS : 30.0", text_color="#10B981")
            self.lbl_stat_quality.configure(text="Qualité : HD 720p", text_color="#94A3B8")
            self.lbl_stat_net.configure(text="Réseau : Excellent", text_color="#10B981")
        elif level <= 0.4:
            self.lbl_stat_fps.configure(text="FPS : ~18.0", text_color="#FBBF24")
            self.lbl_stat_quality.configure(text="Qualité : Dégradée 360p", text_color="#FBBF24")
            self.lbl_stat_net.configure(text="Réseau : Instable", text_color="#FBBF24")
        elif level <= 0.8:
            self.lbl_stat_fps.configure(text="FPS : ~5.0", text_color="#F97316")
            self.lbl_stat_quality.configure(text="Qualité : Pixels 120p", text_color="#F97316")
            self.lbl_stat_net.configure(text="Réseau : Mauvais", text_color="#F97316")
        else:
            self.lbl_stat_fps.configure(text="FPS : 0 - 1", text_color="#EF4444")
            self.lbl_stat_quality.configure(text="Qualité : Coupure", text_color="#EF4444")
            self.lbl_stat_net.configure(text="Réseau : DÉCONNECTÉ", text_color="#EF4444")

    def _toggle_monitor(self):
        self.audio_proc.monitor_enabled = self.var_monitor_enabled.get()
        self._restart_audio()

    def _on_cam_changed(self, choice):
        if "Mire de test" in choice:
            self.video_proc.start(camera_index=-1)
        elif "Index 1" in choice:
            self.video_proc.start(camera_index=1)
        else:
            self.video_proc.start(camera_index=0)
        self.lbl_vcam_info.configure(text=f"📹 Caméra virtuelle : {self.video_proc.virtual_cam_status}")

    def _on_audio_device_changed(self, choice):
        self._restart_audio()

    def _launch_driver_installer(self):
        bat_path = os.path.join(os.path.dirname(__file__), "installer_pilotes.bat")
        if os.path.exists(bat_path):
            try:
                subprocess.Popen(["cmd.exe", "/c", bat_path])
            except Exception as e:
                messagebox.showerror("Erreur", f"Impossible de lancer l'installateur : {e}")
        else:
            messagebox.showwarning("Fichier manquant", "Le fichier installer_pilotes.bat est introuvable.")

    def _update_gui_loop(self):
        if not self._is_gui_running:
            return

        # 1. Mise à jour de l'image vidéo d'aperçu
        pil_img = self.video_proc.get_preview_image(target_w=480, target_h=270)
        if pil_img is not None:
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(480, 270))
            self.preview_box.configure(image=ctk_img, text="")

        # 2. Mise à jour du VU-mètre audio
        level = self.audio_proc.current_output_level
        self.vu_bar.set(min(1.0, level * 2.5))
        if level > 0.6:
            self.vu_bar.configure(progress_color="#EF4444")
        elif level > 0.2:
            self.vu_bar.configure(progress_color="#10B981")
        else:
            self.vu_bar.configure(progress_color="#3B82F6")

        self.after(33, self._update_gui_loop) # ~30 FPS UI refresh

    def _on_close(self):
        self._is_gui_running = False
        self.scenario.stop()
        self.audio_proc.close()
        self.video_proc.stop()
        self.destroy()


if __name__ == "__main__":
    app = FakeConnectionApp()
    app.mainloop()
