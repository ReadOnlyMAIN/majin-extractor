extends RefCounted
## French preview data only. No settings are read from or written to the game.

const SWITCH := ["Non", "Oui"]
const QUALITY := ["Faible", "Moyenne", "Élevée", "Ultra"]
const LEVELS := ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]
const LANGUAGES := ["Japonais", "Anglais", "Français", "Allemand", "Espagnol", "Italien", "Portugais", "Néerlandais", "Russe"]
const GROUPS := {
	"Gameplay": [
		["Difficulté", ["Facile", "Normale", "Difficile"], 1, "Ajuste la difficulté des combats."],
		["Verrouillage des ennemis", ["Maintenir", "Basculer"], 0, "Choisissez comment garder un ennemi en cible."],
		["Sauvegarde automatique", SWITCH, 1, "Sauvegarde la progression aux points de contrôle."],
	],
	"Commandes": [
		["Configuration de la manette", ["Standard", "Alternative"], 0, "Choisissez la disposition des commandes."],
		["Vibrations", SWITCH, 1, "Active les vibrations de la manette."],
		["Zone morte des sticks", LEVELS, 2, "Ignore les petits mouvements involontaires des sticks."],
		["Sprint", ["Maintenir", "Basculer"], 0, "Maintenez la touche ou appuyez une fois pour courir."],
	],
	"Caméra": [
		["Vitesse de la caméra", ["Lente", "Normale", "Rapide"], 1, "Ajuste la vitesse de rotation de la caméra."],
		["Inverser l’axe vertical", SWITCH, 0, "Inverse les mouvements verticaux de la caméra."],
		["Inverser l’axe horizontal", SWITCH, 0, "Inverse les mouvements horizontaux de la caméra."],
		["Recentrage automatique", SWITCH, 1, "Replace la caméra derrière le personnage en mouvement."],
	],
	"Affichage": [
		["Mode d’affichage", ["Fenêtré", "Sans bordure", "Plein écran"], 2, "Choisissez le mode d’affichage du jeu."],
		["Résolution", ["1280 × 720", "1920 × 1080", "2560 × 1440", "3840 × 2160"], 1, "Définit les dimensions de l’image à l’écran."],
		["Fréquence de rafraîchissement", ["60 Hz", "120 Hz", "144 Hz"], 0, "Sélectionne la fréquence de l’écran."],
		["Synchronisation verticale", SWITCH, 1, "Réduit les déchirures de l’image."],
		["Limite d’images par seconde", ["30", "60", "90", "120", "Illimitée"], 1, "Limite la fréquence d’images pour réduire la consommation."],
		["Luminosité", LEVELS, 5, "Ajuste la luminosité de l’image."],
	],
	"Graphismes": [
		["Qualité globale", ["Faible", "Moyenne", "Élevée", "Ultra", "Personnalisée"], 2, "Applique un ensemble de réglages graphiques."],
		["Qualité des textures", ["Originale", "HD ×2", "Ultra HD ×4"], 1, "Les packs de textures se téléchargent dans Contenu additionnel."],
		["Qualité des ombres", QUALITY, 2, "Détermine le niveau de détail des ombres projetées par les personnages et le décor."],
		["Anticrénelage", ["Aucun", "FXAA", "TAA", "MSAA ×2", "MSAA ×4"], 2, "Lisse les contours des objets pour réduire les effets d’escalier."],
		["Occlusion ambiante", SWITCH, 1, "Renforce les ombres aux points de contact des objets."],
		["Qualité des reflets", QUALITY, 2, "Ajuste la précision des reflets sur les surfaces brillantes."],
		["Densité de la végétation", QUALITY, 2, "Modifie la quantité de végétation visible dans le décor."],
		["Distance d’affichage", QUALITY, 2, "Détermine à quelle distance les détails du décor restent visibles."],
		["Filtrage anisotrope", ["Aucun", "×2", "×4", "×8", "×16"], 3, "Améliore la netteté des textures vues en biais."],
		["Échelle de rendu", ["50 %", "67 %", "75 %", "85 %", "100 %"], 4, "Réduit la résolution interne sans modifier celle de l’interface."],
		["Éclairage volumétrique", SWITCH, 1, "Affiche les faisceaux de lumière dans la brume."],
		["Profondeur de champ", SWITCH, 1, "Estompe les éléments hors du plan de mise au point."],
		["Flou de mouvement", SWITCH, 0, "Ajoute un effet de flou lors des mouvements rapides."],
	],
	"Audio": [
		["Volume général", LEVELS, 8, "Règle le volume de tous les sons du jeu."],
		["Effets sonores", LEVELS, 5, "Règle le volume des effets sonores."],
		["Musique", LEVELS, 5, "Règle le volume de la musique."],
		["Voix", LEVELS, 5, "Règle le volume des voix et des cinématiques."],
		["Ambiance", LEVELS, 5, "Règle le volume des sons d’environnement."],
	],
	"Interface": [
		["Afficher l’interface", SWITCH, 1, "Affiche les jauges du personnage."],
		["Taille de l’interface", ["Petite", "Normale", "Grande"], 1, "Ajuste la taille des éléments de l’interface."],
		["Ordres du Majin", SWITCH, 1, "Affiche les ordres disponibles pour le Majin."],
		["Aide aux commandes", SWITCH, 1, "Affiche les touches des actions disponibles."],
	],
	"Langues": [
		["Langue du jeu", ["Automatique"] + LANGUAGES + ["Coréen"], 3, "Choisissez la langue des menus et des textes."],
		["Langue des voix", LANGUAGES, 0, "La version japonaise est incluse. Les autres voix se téléchargent dans Contenu additionnel."],
		["Sous-titres", SWITCH, 1, "Affiche les sous-titres pendant les dialogues."],
	],
	"Accessibilité": [
		["Taille des sous-titres", ["Petite", "Normale", "Grande"], 1, "Modifie la taille des sous-titres."],
		["Fond des sous-titres", ["Aucun", "Translucide", "Opaque"], 1, "Améliore la lisibilité des dialogues sur les fonds clairs."],
		["Contraste renforcé", SWITCH, 0, "Augmente le contraste de l’interface."],
		["Tremblements de caméra", SWITCH, 1, "Désactivez les secousses de la caméra pour plus de confort."],
	],
}
