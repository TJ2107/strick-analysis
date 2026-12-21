import logging
import json
import csv
import os
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

# Variable globale pour vérifier la disponibilité de ReportLab
REPORTLAB_AVAILABLE = False

# Vérification de la disponibilité de ReportLab au niveau du module
try:
    import reportlab
    REPORTLAB_AVAILABLE = True
except ImportError:
    logging.warning("[EXPORT] ReportLab non disponible, les exports PDF seront désactivés")
    REPORTLAB_AVAILABLE = False

class ExportService:
    """Service d'export des données d'analyse dans différents formats"""
    
    def __init__(self):
        self.ensure_directories()
    
    def ensure_directories(self):
        """S'assure que les répertoires nécessaires existent"""
        directories = ['exports', 'exports/csv', 'exports/json', 'exports/pdf']
        for directory in directories:
            if not os.path.exists(directory):
                os.makedirs(directory)
    
    def export_to_csv(self, data: List[Dict], filename: Optional[str] = None) -> Optional[str]:
        """Exporte les données au format CSV"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"exports/csv/analyse_strick_{timestamp}.csv"
        
        if not data:
            logging.warning("[EXPORT] Aucune donnée à exporter en CSV")
            return None
            
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = data[0].keys()
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(data)
            
            logging.info(f"[EXPORT] Données exportées en CSV: {filename}")
            return filename
        except Exception as e:
            logging.error(f"[EXPORT] Erreur lors de l'export CSV: {str(e)}")
            return None
    
    def export_to_json(self, data: List[Dict], filename: Optional[str] = None) -> Optional[str]:
        """Exporte les données au format JSON"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"exports/json/analyse_strick_{timestamp}.json"
        
        if not data:
            logging.warning("[EXPORT] Aucune donnée à exporter en JSON")
            return None
            
        try:
            with open(filename, 'w', encoding='utf-8') as jsonfile:
                json.dump(data, jsonfile, indent=2, ensure_ascii=False)
            
            logging.info(f"[EXPORT] Données exportées en JSON: {filename}")
            return filename
        except Exception as e:
            logging.error(f"[EXPORT] Erreur lors de l'export JSON: {str(e)}")
            return None
    
    def _import_reportlab_modules(self) -> Optional[Tuple]:
        """Importe les modules ReportLab de manière sécurisée"""
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            return (colors, A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, 
                   getSampleStyleSheet, ParagraphStyle, inch)
        except ImportError as e:
            logging.error(f"[EXPORT] Erreur lors de l'import des modules ReportLab: {str(e)}")
            return None
    
    def _import_reportlab_modules_with_pagebreak(self) -> Optional[Tuple]:
        """Importe les modules ReportLab avec PageBreak de manière sécurisée"""
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            return (colors, A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak,
                   getSampleStyleSheet, ParagraphStyle, inch)
        except ImportError as e:
            logging.error(f"[EXPORT] Erreur lors de l'import des modules ReportLab: {str(e)}")
            return None
    
    def export_to_pdf(self, data: List[Dict], filename: Optional[str] = None) -> Optional[str]:
        """Exporte les données au format PDF"""
        # Vérification de la disponibilité de ReportLab
        if not REPORTLAB_AVAILABLE:
            logging.warning("[EXPORT] ReportLab non disponible, impossible d'exporter en PDF")
            return None
            
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"exports/pdf/analyse_strick_{timestamp}.pdf"
        
        if not data:
            logging.warning("[EXPORT] Aucune donnée à exporter en PDF")
            return None
        
        try:
            # Import conditionnel des modules ReportLab
            modules = self._import_reportlab_modules()
            if not modules:
                logging.error("[EXPORT] Impossible d'importer les modules ReportLab")
                return None
                
            colors, A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, inch = modules
            
            # Création du document en format paysage
            doc = SimpleDocTemplate(filename, pagesize=landscape(A4))
            story = []
            
            # Styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                spaceAfter=30,
                alignment=1  # Centré
            )
            
            # Titre
            title = Paragraph("Analyse STRICK - Résultats des Paris", title_style)
            story.append(title)
            story.append(Spacer(1, 0.5*inch))
            
            # Date de génération
            date_style = ParagraphStyle(
                'DateStyle',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.grey
            )
            date_text = Paragraph(f"Généré le: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", date_style)
            story.append(date_text)
            story.append(Spacer(1, 0.3*inch))
            
            # Conversion des données en tableau
            if data:
                # En-têtes
                headers = list(data[0].keys())
                table_data = [headers]
                
                # Données
                for item in data:
                    row = [str(item.get(header, '')) for header in headers]
                    table_data.append(row)
                
                # Création du tableau
                table = Table(table_data)
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                
                story.append(table)
            
            # Génération du PDF
            doc.build(story)
            logging.info(f"[EXPORT] Données exportées en PDF: {filename}")
            return filename
            
        except Exception as e:
            logging.error(f"[EXPORT] Erreur lors de l'export PDF: {str(e)}")
            return None
    
    def export_comprehensive_report(self, data: Dict[str, Any], filename: Optional[str] = None) -> Optional[str]:
        """Exporte un rapport complet avec toutes les analyses"""
        # Vérification de la disponibilité de ReportLab
        if not REPORTLAB_AVAILABLE:
            logging.warning("[EXPORT] ReportLab non disponible, impossible d'exporter le rapport complet")
            return None
            
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"exports/pdf/rapport_complet_{timestamp}.pdf"
        
        try:
            # Import conditionnel des modules ReportLab
            modules = self._import_reportlab_modules_with_pagebreak()
            if not modules:
                logging.error("[EXPORT] Impossible d'importer les modules ReportLab")
                return None
                
            colors, A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, getSampleStyleSheet, ParagraphStyle, inch = modules
            
            # Création du document en format paysage
            doc = SimpleDocTemplate(filename, pagesize=landscape(A4))
            story = []
            
            # Styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=20,
                spaceAfter=30,
                alignment=1  # Centré
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=14,
                spaceAfter=20,
                textColor=colors.darkblue
            )
            
            # Titre principal
            title = Paragraph("Rapport Complet d'Analyse STRICK", title_style)
            story.append(title)
            story.append(Spacer(1, 0.5*inch))
            
            # Date de génération
            date_style = ParagraphStyle(
                'DateStyle',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.grey
            )
            date_text = Paragraph(f"Généré le: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", date_style)
            story.append(date_text)
            story.append(Spacer(1, 0.3*inch))
            
            # Section: Résumé
            summary_title = Paragraph("Résumé de l'Analyse", subtitle_style)
            story.append(summary_title)
            
            if 'summary' in data:
                summary_data = [
                    ['Statistique', 'Valeur'],
                    ['Total Matchs Analysés', str(data['summary'].get('total_matches', 0))],
                    ['Matchs Qualifiés', str(data['summary'].get('qualified_matches', 0))],
                    ['Taux de Qualification', f"{data['summary'].get('qualification_rate', 0):.1f}%"],
                    ['Critère Principal', data['summary'].get('main_criterion', 'N/A')]
                ]
                
                summary_table = Table(summary_data)
                summary_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                
                story.append(summary_table)
            
            story.append(Spacer(1, 0.5*inch))
            story.append(PageBreak())
            
            # Section: Détails des Matchs
            details_title = Paragraph("Détails des Matchs Qualifiés", subtitle_style)
            story.append(details_title)
            
            if 'matches' in data and data['matches']:
                # En-têtes
                headers = list(data['matches'][0].keys())
                table_data = [headers]
                
                # Données
                for match in data['matches']:
                    row = [str(match.get(header, '')) for header in headers]
                    table_data.append(row)
                
                # Création du tableau
                table = Table(table_data)
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('FONTSIZE', (0, 1), (-1, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                
                story.append(table)
            
            # Génération du PDF
            doc.build(story)
            logging.info(f"[EXPORT] Rapport complet exporté: {filename}")
            return filename
            
        except Exception as e:
            logging.error(f"[EXPORT] Erreur lors de l'export du rapport complet: {str(e)}")
            return None
    
    def export_detailed_analysis(self, data: Dict[str, Any], filename: Optional[str] = None) -> Optional[str]:
        """Exporte une analyse détaillée avec statistiques avancées"""
        # Vérification de la disponibilité de ReportLab
        if not REPORTLAB_AVAILABLE:
            logging.warning("[EXPORT] ReportLab non disponible, impossible d'exporter l'analyse détaillée")
            return None
            
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"exports/pdf/analyse_detaillee_{timestamp}.pdf"
        
        try:
            # Import conditionnel des modules ReportLab
            modules = self._import_reportlab_modules()
            if not modules:
                logging.error("[EXPORT] Impossible d'importer les modules ReportLab")
                return None
                
            colors, A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, inch = modules
            
            # Création du document en format paysage
            doc = SimpleDocTemplate(filename, pagesize=landscape(A4))
            story = []
            
            # Styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                spaceAfter=30,
                alignment=1  # Centré
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=12,
                spaceAfter=15,
                textColor=colors.darkgreen
            )
            
            # Titre principal
            title = Paragraph("Analyse Détaillée des Performances", title_style)
            story.append(title)
            story.append(Spacer(1, 0.5*inch))
            
            # Date de génération
            date_style = ParagraphStyle(
                'DateStyle',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.grey
            )
            date_text = Paragraph(f"Généré le: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", date_style)
            story.append(date_text)
            story.append(Spacer(1, 0.3*inch))
            
            # Section: Statistiques Générales
            stats_title = Paragraph("Statistiques Générales", subtitle_style)
            story.append(stats_title)
            
            if 'general_stats' in data:
                stats_data = [
                    ['Métrique', 'Valeur'],
                    ['Nombre de Matchs', str(data['general_stats'].get('match_count', 0))],
                    ['Taux de Réussite', f"{data['general_stats'].get('success_rate', 0):.1f}%"],
                    ['Moyenne des Cotes', str(data['general_stats'].get('avg_odds', 0))],
                    ['ROI Moyen', f"{data['general_stats'].get('avg_roi', 0):.2f}%"]
                ]
                
                stats_table = Table(stats_data)
                stats_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue),
                    ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                
                story.append(stats_table)
            
            story.append(Spacer(1, 0.3*inch))
            
            # Section: Analyse par Compétition
            comp_title = Paragraph("Analyse par Compétition", subtitle_style)
            story.append(comp_title)
            
            if 'competition_analysis' in data and data['competition_analysis']:
                comp_headers = ['Compétition', 'Matchs', 'Succès', 'Taux', 'ROI Moyen']
                comp_table_data = [comp_headers]
                
                for comp in data['competition_analysis']:
                    row = [
                        comp.get('competition', 'N/A'),
                        str(comp.get('matches', 0)),
                        str(comp.get('successes', 0)),
                        f"{comp.get('success_rate', 0):.1f}%",
                        f"{comp.get('avg_roi', 0):.2f}%"
                    ]
                    comp_table_data.append(row)
                
                comp_table = Table(comp_table_data)
                comp_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.lightgreen),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                
                story.append(comp_table)
            
            # Génération du PDF
            doc.build(story)
            logging.info(f"[EXPORT] Analyse détaillée exportée: {filename}")
            return filename
            
        except Exception as e:
            logging.error(f"[EXPORT] Erreur lors de l'export de l'analyse détaillée: {str(e)}")
            return None