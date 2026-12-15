# Cave d'Affinage & Séchage pour Home Assistant

Intégration personnalisée Home Assistant tout-en-un pour piloter une cave de séchage / affinage (charcuterie, fromages) :
- **Régulation climatique** : gestion du chaud, du froid, de l'humidification, de la déshumidification et du brassage d'air avec hystérésis réglable à chaud et protection anti-court-cycle.
- **Historique T° & Hygrométrie** : enregistrement local configurable avec purge automatique + statistiques long terme Home Assistant.
- **Base de données de séchage (SQLite)** : suivi des pièces actives (nom, type, date de début, poids initial, poids objectif, pesées régulières, perte % et avancement %).
- **Fiche de préparation & fumage** : méthode (sous vide, enfouissement, saumure, frottage à sec...), quantité de sel (g), épices/aromates, fumage (oui/non, durée en heures, essence de bois).
- **Évaluation & Analyse des temps de sèche** : clôture avec note (/10) et commentaire, calcul automatique de la durée de sèche en jours et moyenne par type de produit.
- **100 % autonome dès l'installation** : toutes les entités de saisie (`number`, `text`, `select`, `switch`, `button`, `climate`, `sensor`) sont créées automatiquement par l'intégration sans aucun helper manuel dans `configuration.yaml`.

## Installation via HACS (GitHub)
1. Dans Home Assistant, ouvre **HACS > Intégrations > Dépôts personnalisés**.
2. Ajoute `https://github.com/Bobby5169/Cave-affinage` dans la catégorie **Intégration**.
3. Installe **Cave d'Affinage & Séchage** et redémarre Home Assistant.
4. Va dans **Paramètres > Appareils et services > Ajouter une intégration** et recherche **Cave d'Affinage**.
5. Ouvre le fichier `lovelace_cave_affinage.yaml` du dépôt et copie-colle son contenu dans une nouvelle vue de ton tableau de bord.
