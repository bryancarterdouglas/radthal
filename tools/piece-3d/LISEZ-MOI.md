# La pièce Radthal en 3D (Blender 5.3)

`construire_piece.py` fabrique la pièce **entièrement par script**, sans aucun fichier externe :

- corps de la pièce (rebord bleu avec 120 rainures argentées, face sombre en retrait) ;
- le « R » en relief, tracé à partir du dessin vectoriel du logo ;
- décor **instancié** (Geometry Nodes) : 60 fils longs, 60 fils courts, 42 perles, 6 cibles rouges ;
- matières réalistes procédurales (émail vernis, titane brossé, usure des bords) ;
- scène « héros » : sol miroir, brume lumineuse avec faisceau, halo turquoise, poussière, lumières de studio ;
- compositeur : bloom, étalonnage (ombres froides, hautes lumières chaudes), dispersion, vignette.

## Le lancer dans Blender

1. Ouvrir Blender 5.3, onglet **Scripting**, **Ouvrir** ce fichier, puis **Exécuter le script**.
2. Dans la console Python de Blender :

```python
sc = build_scene("Radthal_Piece", mode="hero", res=1600, samples=128, cycles_device='GPU')
compose(sc, "hero")
```

Pour la pièce seule sur fond transparent (utilisée pour le tour de pièce du site) : `mode="sprite"`.
Tout est créé dans une **scène à part** ; rien n'est supprimé de ce qui existe déjà.

## Contrôle de forme

`flat_variant(sc)` met la pièce de face, en couleurs unies, pour la comparer au logo `docs/logo-radthal.png` :
silhouette identique, accord global 0,89, cibles rouges 0,95.

## La pièce qui tourne sur le site

Le site montre un demi-tour rendu par Blender, à 120 images par seconde, dans `docs/piece/tour.mp4`
(moitié gauche : la couleur, moitié droite : la transparence). `docs/piece/poster.webp` est la première
image : elle s'affiche avant la vidéo, ou quand la vidéo n'est pas possible.

- `python rendre_tour.py DOSSIER` rend les 480 images (plus d'une heure sans carte graphique).
- `python assembler_video.py DOSSIER 1 120 ../../docs/piece/tour.mp4` fabrique la vidéo.
