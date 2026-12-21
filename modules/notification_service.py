"""
Service de notifications push pour Strick Analysis
Système d'alertes en temps réel pour les matchs intéressants
"""

import logging
import json
import os
from datetime import datetime
from typing import List, Dict, Any
from config.settings import BASE_DIR


class NotificationService:
    """Service de gestion des notifications push pour les analyses de matchs"""
    
    def __init__(self):
        """Initialiser le service de notifications"""
        self.notifications_file = BASE_DIR / "data" / "notifications.json"
        self.ensure_notifications_file()
        logging.info("[NOTIFICATION] Service de notifications initialisé")
    
    def ensure_notifications_file(self):
        """S'assurer que le fichier de notifications existe"""
        if not self.notifications_file.exists():
            # Créer le répertoire data s'il n'existe pas
            data_dir = self.notifications_file.parent
            data_dir.mkdir(exist_ok=True)
            
            # Créer un fichier de notifications vide
            empty_data = {
                "notifications": [],
                "last_cleaned": datetime.now().isoformat()
            }
            with open(self.notifications_file, 'w', encoding='utf-8') as f:
                json.dump(empty_data, f, indent=2, ensure_ascii=False)
    
    def send_match_notification(self, match: Dict[str, Any], reason: str):
        """
        Envoyer une notification pour un match intéressant
        
        Args:
            match (dict): Informations sur le match
            reason (str): Raison de la notification
        """
        try:
            notification = {
                "id": self._generate_notification_id(),
                "timestamp": datetime.now().isoformat(),
                "type": "match_alert",
                "match": {
                    "home_team": match.get("home_team", "Équipe inconnue"),
                    "away_team": match.get("away_team", "Équipe inconnue"),
                    "league": match.get("league", "Ligue inconnue"),
                    "match_date": match.get("match_date", "Date inconnue"),
                    "match_time": match.get("match_time", "Heure inconnue")
                },
                "reason": reason,
                "read": False,
                "priority": self._determine_priority(match, reason)
            }
            
            self._save_notification(notification)
            logging.info(f"[NOTIFICATION] Alerte envoyée: {match.get('home_team')} vs {match.get('away_team')} - {reason}")
            
            # Afficher une alerte dans la console
            self._display_console_alert(notification)
            
        except Exception as e:
            logging.error(f"[NOTIFICATION] Erreur lors de l'envoi de la notification: {e}")
    
    def send_analysis_summary_notification(self, summary_data: Dict[str, Any]):
        """
        Envoyer une notification de résumé d'analyse
        
        Args:
            summary_data (dict): Données de résumé de l'analyse
        """
        try:
            notification = {
                "id": self._generate_notification_id(),
                "timestamp": datetime.now().isoformat(),
                "type": "analysis_summary",
                "summary": summary_data,
                "read": False,
                "priority": "medium"
            }
            
            self._save_notification(notification)
            logging.info("[NOTIFICATION] Résumé d'analyse envoyé")
            
        except Exception as e:
            logging.error(f"[NOTIFICATION] Erreur lors de l'envoi du résumé: {e}")
    
    def _generate_notification_id(self) -> str:
        """Générer un ID unique pour la notification"""
        return f"notif_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(4).hex()}"
    
    def _determine_priority(self, match: Dict[str, Any], reason: str) -> str:
        """
        Déterminer la priorité de la notification
        
        Args:
            match (dict): Informations sur le match
            reason (str): Raison de la notification
            
        Returns:
            str: Priorité (high, medium, low)
        """
        # Priorité élevée pour les matchs de grandes ligues
        high_priority_leagues = [
            "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1",
            "Champions League", "Europa League"
        ]
        
        league = match.get("league", "")
        if league in high_priority_leagues:
            return "high"
        
        # Priorité moyenne pour les recommandations fortes
        if "forte" in reason.lower() or "excellent" in reason.lower():
            return "medium"
        
        return "low"
    
    def _save_notification(self, notification: Dict[str, Any]):
        """
        Sauvegarder la notification dans le fichier
        
        Args:
            notification (dict): Notification à sauvegarder
        """
        try:
            # Lire les notifications existantes
            with open(self.notifications_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Ajouter la nouvelle notification
            data["notifications"].append(notification)
            
            # Limiter à 100 notifications maximum
            if len(data["notifications"]) > 100:
                data["notifications"] = data["notifications"][-100:]
            
            # Sauvegarder les données mises à jour
            with open(self.notifications_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logging.error(f"[NOTIFICATION] Erreur lors de la sauvegarde: {e}")
    
    def _display_console_alert(self, notification: Dict[str, Any]):
        """
        Afficher une alerte dans la console
        
        Args:
            notification (dict): Notification à afficher
        """
        match = notification["match"]
        reason = notification["reason"]
        priority = notification["priority"]
        
        # Couleurs pour différents niveaux de priorité
        colors = {
            "high": "\033[91m",    # Rouge
            "medium": "\033[93m",  # Jaune
            "low": "\033[94m"      # Bleu
        }
        reset_color = "\033[0m"
        
        priority_color = colors.get(priority, "")
        
        print(f"{priority_color}")
        print("=" * 60)
        print("🔔 NOUVELLE NOTIFICATION STRICK ANALYSIS")
        print("=" * 60)
        print(f"🏆 {match['league']}")
        print(f"🏠 {match['home_team']} vs ✈️ {match['away_team']}")
        print(f"📅 {match['match_date']} ⏰ {match['match_time']}")
        print(f"📢 Raison: {reason}")
        print(f"⚡ Priorité: {priority.upper()}")
        print("=" * 60)
        print(f"{reset_color}")
    
    def get_unread_notifications(self) -> List[Dict[str, Any]]:
        """
        Récupérer les notifications non lues
        
        Returns:
            list: Liste des notifications non lues
        """
        try:
            with open(self.notifications_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            unread = [notif for notif in data["notifications"] if not notif.get("read", False)]
            return unread
        except Exception as e:
            logging.error(f"[NOTIFICATION] Erreur lors de la récupération des notifications: {e}")
            return []
    
    def mark_as_read(self, notification_id: str):
        """
        Marquer une notification comme lue
        
        Args:
            notification_id (str): ID de la notification
        """
        try:
            with open(self.notifications_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Marquer la notification comme lue
            for notif in data["notifications"]:
                if notif.get("id") == notification_id:
                    notif["read"] = True
                    break
            
            # Sauvegarder les modifications
            with open(self.notifications_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logging.error(f"[NOTIFICATION] Erreur lors du marquage comme lu: {e}")
    
    def clear_all_notifications(self):
        """Effacer toutes les notifications"""
        try:
            empty_data = {
                "notifications": [],
                "last_cleaned": datetime.now().isoformat()
            }
            with open(self.notifications_file, 'w', encoding='utf-8') as f:
                json.dump(empty_data, f, indent=2, ensure_ascii=False)
            logging.info("[NOTIFICATION] Toutes les notifications ont été effacées")
        except Exception as e:
            logging.error(f"[NOTIFICATION] Erreur lors de l'effacement des notifications: {e}")
