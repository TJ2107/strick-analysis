"""
Email service module for sending analysis summaries
"""

import smtplib
import time
import logging
from email.message import EmailMessage
from config.settings import EMAIL_ADDRESS, EMAIL_PASSWORD, RECIPIENT_EMAIL, SMTP_SERVER, SMTP_PORT


class EmailService:
    """Handles email notifications for analysis results"""
    
    def __init__(self, config=None):
        """Initialize email service with configuration"""
        if config:
            self.config = config
        else:
            # Use configuration from settings
            self.config = {
                'sender_email': EMAIL_ADDRESS,
                'sender_password': EMAIL_PASSWORD,
                'recipient': RECIPIENT_EMAIL,
                'smtp_server': SMTP_SERVER,
                'smtp_port': SMTP_PORT,
                'max_retries': 3,
                'retry_delay': 5
            }
    
    def send_summary(self, dataframe):
        """
        Send email summary of analysis results
        
        Args:
            dataframe (pandas.DataFrame): Analysis results to send
        """
        if dataframe.empty:
            logging.warning("Aucun match à envoyer par email.")
            return
        
        try:
            # Create email message
            msg = self._create_message(dataframe)
            
            # Add CSV attachment
            self._add_csv_attachment(msg, dataframe)
            
            # Send email with retry logic
            self._send_with_retry(msg)
            
        except Exception as e:
            logging.error(f"Erreur envoi email: {e}")
    
    def _create_message(self, dataframe):
        """Create email message with summary"""
        msg = EmailMessage()
        msg['Subject'] = "Strick Analysis V.1.0 - Résumé du jour"
        msg['From'] = self.config['sender_email']
        msg['To'] = self.config['recipient']
        
        # Create summary text
        summary = dataframe.to_string(index=False)
        content = (
            f"Bonjour,\n\n"
            f"Voici le résumé des analyses du jour Strick Analysis V.1.0 :\n\n"
            f"{summary}\n\n"
            f"Cordialement,\n"
            f"Strick Analysis V.1.0"
        )
        
        msg.set_content(content)
        return msg
    
    def _add_csv_attachment(self, msg, dataframe):
        """Add CSV file as email attachment"""
        try:
            csv_filename = "Strick_Analysis_V1.0.csv"
            csv_content = dataframe.to_csv(index=False)
            
            msg.add_attachment(
                csv_content.encode('utf-8'),
                maintype='application',
                subtype='csv',
                filename=csv_filename
            )
        except Exception as e:
            logging.warning(f"Erreur ajout pièce jointe CSV: {e}")
    
    def _send_with_retry(self, msg):
        """Send email with retry logic"""
        max_retries = self.config.get('max_retries', 3)
        retry_delay = self.config.get('retry_delay', 5)
        
        for attempt in range(max_retries):
            try:
                with smtplib.SMTP_SSL(
                    self.config['smtp_server'], 
                    self.config['smtp_port']
                ) as smtp:
                    smtp.login(
                        self.config['sender_email'], 
                        self.config['sender_password']
                    )
                    smtp.send_message(msg)
                
                logging.info(f"✅ Email envoyé à {self.config['recipient']}")
                return
                
            except Exception as e:
                logging.error(f"Tentative {attempt + 1} - Erreur envoi email: {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
        
        logging.error("Échec envoi email après toutes les tentatives")
    
    def test_connection(self):
        """Test email connection and authentication"""
        try:
            with smtplib.SMTP_SSL(
                self.config['smtp_server'], 
                self.config['smtp_port']
            ) as smtp:
                smtp.login(
                    self.config['sender_email'], 
                    self.config['sender_password']
                )
            logging.info("✅ Connexion email testée avec succès")
            return True
        except Exception as e:
            logging.error(f"❌ Erreur test connexion email: {e}")
            return False
