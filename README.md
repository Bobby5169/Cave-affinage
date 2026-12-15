# Cave d'Affinage & Séchage pour Home Assistant

Intégration personnalisée Home Assistant pour piloter une cave de séchage / affinage (charcuterie, fromages) :
- **Régulation climatique** : gestion du chaud, du froid, de l'humidification, de la déshumidification et du brassage d'air avec hystérésis et protection anti-court-cycle.
- **Historique T° & Hygrométrie** : enregistrement local configurable avec purge automatique + statistiques long terme Home Assistant.
- **Base de données de séchage (SQLite)** : suivi des pièces (nom, type de charcuterie, date de début, poids initial, poids objectif, relevés réguliers et calcul automatique de la perte en %).

## Installation via HACS
1. Dans Home Assistant, ouvre **HACS > Intégrations > Dépôts personnalisés**.
2. Ajoute `https://github.com/Bobby5169/Cave-affinage` dans la catégorie **Intégration**.
3. Installe **Cave d'Affinage & Séchage** et redémarre Home Assistant.
4. Va dans **Paramètres > Appareils et services > Ajouter une intégration** et recherche **Cave d'Affinage**.
