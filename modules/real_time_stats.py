"""
Module de statistiques en temps réel pour Strick Analysis
Intégration des statistiques pendant les matchs en direct
"""

import logging
import json
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
from config.settings import BASE_DIR
import requests


class RealTimeStats:
    """Service de statistiques en temps réel pour les matchs en direct"""
    
    def __init__(self):
        """Initialiser le service de statistiques en temps réel"""
        self.stats_file = BASE_DIR / "data" / "real_time_stats.json"
        self.live_matches = {}
        self.stats_cache = {}
        self.update_interval = 30  # secondes
        self.running = False
        self.update_thread = None
        self.callbacks = []
        self.ensure_stats_file()
        logging.info("[REALTIME] Service de statistiques en temps réel initialisé")
    
    def ensure_stats_file(self):
        """S'assurer que le fichier de statistiques existe"""
        if not self.stats_file.exists():
            # Créer le répertoire data s'il n'existe pas
            data_dir = self.stats_file.parent
            data_dir.mkdir(exist_ok=True)
            
            # Créer un fichier de statistiques vide
            empty_data = {
                "live_matches": {},
                "last_updated": datetime.now().isoformat()
            }
            with open(self.stats_file, 'w', encoding='utf-8') as f:
                json.dump(empty_data, f, indent=2, ensure_ascii=False)
    
    def start_real_time_updates(self):
        """Démarrer les mises à jour en temps réel"""
        if not self.running:
            self.running = True
            self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
            self.update_thread.start()
            logging.info("[REALTIME] Mises à jour en temps réel démarrées")
    
    def stop_real_time_updates(self):
        """Arrêter les mises à jour en temps réel"""
        self.running = False
        if self.update_thread:
            self.update_thread.join(timeout=5)
        logging.info("[REALTIME] Mises à jour en temps réel arrêtées")
    
    def _update_loop(self):
        """Boucle de mise à jour en temps réel"""
        while self.running:
            try:
                self._update_all_live_matches()
                time.sleep(self.update_interval)
            except Exception as e:
                logging.error(f"[REALTIME] Erreur dans la boucle de mise à jour: {e}")
                time.sleep(self.update_interval)
    
    def _update_all_live_matches(self):
        """Mettre à jour toutes les statistiques des matchs en direct"""
        try:
            updated_matches = {}
            for match_id, match_data in self.live_matches.items():
                try:
                    updated_stats = self._fetch_match_stats(match_id, match_data)
                    if updated_stats:
                        updated_matches[match_id] = updated_stats
                        self._trigger_callbacks(match_id, updated_stats)
                except Exception as e:
                    logging.error(f"[REALTIME] Erreur mise à jour match {match_id}: {e}")
            
            # Mettre à jour le cache
            self.stats_cache.update(updated_matches)
            
            # Sauvegarder les statistiques
            self._save_stats()
            
            logging.debug(f"[REALTIME] {len(updated_matches)} matchs mis à jour")
            
        except Exception as e:
            logging.error(f"[REALTIME] Erreur mise à jour globale: {e}")
    
    def _fetch_match_stats(self, match_id: str, match_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Récupérer les statistiques d'un match en direct
        
        Args:
            match_id (str): ID du match
            match_data (dict): Données du match
            
        Returns:
            dict: Statistiques mises à jour ou None si erreur
        """
        try:
            # Pour l'instant, on simule des statistiques
            # Dans une implémentation réelle, on utiliserait une API de données en direct
            
            # Simuler des statistiques en temps réel
            current_stats = match_data.get("current_stats", {})
            
            # Mettre à jour les statistiques avec des valeurs simulées
            elapsed_time = match_data.get("elapsed_time", 0) + self.update_interval
            match_data["elapsed_time"] = elapsed_time
            
            # Simuler l'évolution du score
            home_score = current_stats.get("home_score", 0)
            away_score = current_stats.get("away_score", 0)
            
            # Probabilité de but basée sur les statistiques pré-match
            home_goals_prob = match_data.get("home_goals_prob", 0.05)
            away_goals_prob = match_data.get("away_goals_prob", 0.05)
            
            import random
            if random.random() < home_goals_prob:
                home_score += 1
            if random.random() < away_goals_prob:
                away_score += 1
            
            # Mettre à jour les statistiques
            updated_stats = {
                "home_score": home_score,
                "away_score": away_score,
                "elapsed_time": elapsed_time,
                "possession": {
                    "home": random.randint(40, 60),
                    "away": random.randint(40, 60)
                },
                "shots": {
                    "home": current_stats.get("shots", {}).get("home", 0) + random.randint(0, 2),
                    "away": current_stats.get("shots", {}).get("away", 0) + random.randint(0, 2)
                },
                "corners": {
                    "home": current_stats.get("corners", {}).get("home", 0) + random.randint(0, 1),
                    "away": current_stats.get("corners", {}).get("away", 0) + random.randint(0, 1)
                },
                "yellow_cards": {
                    "home": current_stats.get("yellow_cards", {}).get("home", 0) + (1 if random.random() < 0.02 else 0),
                    "away": current_stats.get("yellow_cards", {}).get("away", 0) + (1 if random.random() < 0.02 else 0)
                },
                "red_cards": {
                    "home": current_stats.get("red_cards", {}).get("home", 0),
                    "away": current_stats.get("red_cards", {}).get("away", 0)
                },
                "last_updated": datetime.now().isoformat()
            }
            
            return updated_stats
            
        except Exception as e:
            logging.error(f"[REALTIME] Erreur récupération stats pour {match_id}: {e}")
            return None
    
    def add_live_match(self, match_info: Dict[str, Any]):
        """
        Ajouter un match à suivre en temps réel
        
        Args:
            match_info (dict): Informations sur le match
        """
        try:
            match_id = match_info.get("match_id") or f"{match_info['home_team']}_vs_{match_info['away_team']}"
            
            # Initialiser les données du match
            self.live_matches[match_id] = {
                "match_id": match_id,
                "home_team": match_info.get("home_team", "Équipe A"),
                "away_team": match_info.get("away_team", "Équipe B"),
                "league": match_info.get("league", "Ligue inconnue"),
                "start_time": match_info.get("start_time", datetime.now().isoformat()),
                "home_goals_prob": match_info.get("home_goals_prob", 0.05),
                "away_goals_prob": match_info.get("away_goals_prob", 0.05),
                "current_stats": {
                    "home_score": 0,
                    "away_score": 0,
                    "elapsed_time": 0,
                    "possession": {"home": 50, "away": 50},
                    "shots": {"home": 0, "away": 0},
                    "corners": {"home": 0, "away": 0},
                    "yellow_cards": {"home": 0, "away": 0},
                    "red_cards": {"home": 0, "away": 0}
                },
                "status": "live"
            }
            
            logging.info(f"[REALTIME] Match ajouté: {match_id}")
            
        except Exception as e:
            logging.error(f"[REALTIME] Erreur ajout match: {e}")
    
    def remove_live_match(self, match_id: str):
        """
        Retirer un match du suivi en temps réel
        
        Args:
            match_id (str): ID du match
        """
        if match_id in self.live_matches:
            del self.live_matches[match_id]
            if match_id in self.stats_cache:
                del self.stats_cache[match_id]
            logging.info(f"[REALTIME] Match retiré: {match_id}")
    
    def get_match_stats(self, match_id: str) -> Optional[Dict[str, Any]]:
        """
        Récupérer les statistiques d'un match spécifique
        
        Args:
            match_id (str): ID du match
            
        Returns:
            dict: Statistiques du match ou None si non trouvé
        """
        return self.stats_cache.get(match_id)
    
    def get_all_live_matches(self) -> Dict[str, Dict[str, Any]]:
        """
        Récupérer tous les matchs en direct avec leurs statistiques
        
        Returns:
            dict: Dictionnaire des matchs en direct
        """
        return {
            match_id: {
                **match_data,
                "current_stats": self.stats_cache.get(match_id, match_data.get("current_stats", {}))
            }
            for match_id, match_data in self.live_matches.items()
        }
    
    def _save_stats(self):
        """Sauvegarder les statistiques dans le fichier"""
        try:
            data = {
                "live_matches": self.live_matches,
                "stats_cache": self.stats_cache,
                "last_updated": datetime.now().isoformat()
            }
            
            with open(self.stats_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logging.error(f"[REALTIME] Erreur sauvegarde stats: {e}")
    
    def load_stats(self):
        """Charger les statistiques depuis le fichier"""
        try:
            if self.stats_file.exists():
                with open(self.stats_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                self.live_matches = data.get("live_matches", {})
                self.stats_cache = data.get("stats_cache", {})
                logging.info("[REALTIME] Statistiques chargées depuis le fichier")
                
        except Exception as e:
            logging.error(f"[REALTIME] Erreur chargement stats: {e}")
    
    def add_callback(self, callback: Callable[[str, Dict[str, Any]], None]):
        """
        Ajouter une fonction de rappel pour les mises à jour
        
        Args:
            callback (function): Fonction à appeler lors des mises à jour
        """
        self.callbacks.append(callback)
    
    def remove_callback(self, callback: Callable[[str, Dict[str, Any]], None]):
        """
        Retirer une fonction de rappel
        
        Args:
            callback (function): Fonction à retirer
        """
        if callback in self.callbacks:
            self.callbacks.remove(callback)
    
    def _trigger_callbacks(self, match_id: str, stats: Dict[str, Any]):
        """
        Déclencher toutes les fonctions de rappel
        
        Args:
            match_id (str): ID du match
            stats (dict): Nouvelles statistiques
        """
        for callback in self.callbacks:
            try:
                callback(match_id, stats)
            except Exception as e:
                logging.error(f"[REALTIME] Erreur callback: {e}")
    
    def generate_live_report(self, match_id: str) -> str:
        """
        Générer un rapport en direct pour un match
        
        Args:
            match_id (str): ID du match
            
        Returns:
            str: Rapport formaté
        """
        match_data = self.live_matches.get(match_id)
        if not match_data:
            return f"Match {match_id} non trouvé"
        
        stats = self.stats_cache.get(match_id, match_data.get("current_stats", {}))
        
        report = []
        report.append("=" * 50)
        report.append("📡 STATISTIQUES EN DIRECT")
        report.append("=" * 50)
        report.append(f"🏆 {match_data['league']}")
        report.append(f"🏠 {match_data['home_team']} {stats.get('home_score', 0)} - {stats.get('away_score', 0)} ✈️ {match_data['away_team']}")
        report.append(f"⏱️  Temps écoulé: {stats.get('elapsed_time', 0)} minutes")
        report.append(f"🕐 Dernière mise à jour: {stats.get('last_updated', 'Inconnue')}")
        report.append("")
        
        # Possession
        possession = stats.get("possession", {})
        report.append(f"⚽ Possession: {possession.get('home', 50)}% - {possession.get('away', 50)}%")
        
        # Tirs
        shots = stats.get("shots", {})
        report.append(f"👟 Tirs: {shots.get('home', 0)} - {shots.get('away', 0)}")
        
        # Corners
        corners = stats.get("corners", {})
        report.append(f"📐 Corners: {corners.get('home', 0)} - {corners.get('away', 0)}")
        
        # Cartons
        yellow = stats.get("yellow_cards", {})
        red = stats.get("red_cards", {})
        report.append(f"🟨 Cartons jaunes: {yellow.get('home', 0)} - {yellow.get('away', 0)}")
        report.append(f"🟥 Cartons rouges: {red.get('home', 0)} - {red.get('away', 0)}")
        
        report.append("=" * 50)
        
        return "\n".join(report)
    
    def get_match_alerts(self, match_id: str) -> List[Dict[str, Any]]:
        """
        Obtenir les alertes pour un match en direct
        
        Args:
            match_id (str): ID du match
            
        Returns:
            list: Liste des alertes
        """
        alerts = []
        match_data = self.live_matches.get(match_id)
        stats = self.stats_cache.get(match_id, {})
        
        if not match_data or not stats:
            return alerts
        
        home_score = stats.get("home_score", 0)
        away_score = stats.get("away_score", 0)
        elapsed_time = stats.get("elapsed_time", 0)
        
        # Alerte but récent
        if elapsed_time > 0:
            # Vérifier s'il y a eu un but récemment (simulation)
            if home_score > 0 or away_score > 0:
                alerts.append({
                    "type": "goal",
                    "message": f"⚽ BUT! Score actuel: {home_score} - {away_score}",
                    "priority": "high",
                    "timestamp": datetime.now().isoformat()
                })
        
        # Alerte carton rouge
        red_cards = stats.get("red_cards", {})
        if red_cards.get("home", 0) > 0 or red_cards.get("away", 0) > 0:
            alerts.append({
                "type": "red_card",
                "message": "🟥 Carton rouge !",
                "priority": "high",
                "timestamp": datetime.now().isoformat()
            })
        
        # Alerte changement de possession
        possession = stats.get("possession", {})
        home_poss = possession.get("home", 50)
        if 45 <= home_poss <= 55:
            alerts.append({
                "type": "possession_change",
                "message": "🔄 Changement de possession",
                "priority": "medium",
                "timestamp": datetime.now().isoformat()
            })
        
        return alerts
    
    def clear_all_matches(self):
        """Effacer tous les matchs en suivi"""
        self.live_matches.clear()
        self.stats_cache.clear()
        logging.info("[REALTIME] Tous les matchs effacés")
    
    def get_service_status(self) -> Dict[str, Any]:
        """
        Obtenir le statut du service en temps réel
        
        Returns:
            dict: Informations sur le statut du service
        """
        return {
            "running": self.running,
            "live_matches_count": len(self.live_matches),
            "cached_stats_count": len(self.stats_cache),
            "update_interval": self.update_interval,
            "last_updated": datetime.now().isoformat(),
            "callbacks_count": len(self.callbacks)
        }
