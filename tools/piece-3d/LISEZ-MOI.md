# La pièce Radthal en 3D (Blender 5.3)

`construire_piece.py` fabrique la pièce **entièrement par script**, sans aucun fichier externe :

- corps de la pièce bleu : 120 traits gravés au laser sur chaque face, le rebord et la tranche ;
- le « R » en relief, tracé à partir du dessin vectoriel du logo, avec un trait gravé autour (dehors et
  dans la boucle) et un trait gravé sur la lettre ; les traits sont de vrais creux, couleur titane au fond ;
- décor **instancié** (Geometry Nodes) : 42 perles et 6 cibles rouges ;
- matières réalistes procédurales (métal poli, titane) ;
- scène « héros » : sol miroir, brume lumineuse avec faisceau, halo turquoise, poussière, lumières de studio ;
- compositeur : bloom, étalonnage (ombres froides, hautes lumières chaudes), dispersion, vignette.

La gravure autour du R demande le module **shapely**, que Blender ne contient pas
(`python -m pip install shapely`, avec le Python de Blender).

## Le lancer dans Blender

1. Ouvrir Blender 5.3, onglet **Scripting**, **Ouvrir** ce fichier, puis **Exécuter le script**.
2. Dans la console Python de Blender :

```python
sc = build_scene("Radthal_Piece", mode="hero", res=1600, samples=128, cycles_device='GPU')
compose(sc, "hero")
```

Pour l'image de partage du site (`docs/piece/og.jpg`, 1200 × 630), avant le rendu avec `res=1200` :

```python
sc.render.resolution_x, sc.render.resolution_y = 1200, 630
sc.camera.data.lens = 70 * 453 / 677
sc.camera.data.shift_y = -27 / 1200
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

- `python rendre_tour.py DOSSIER` rend les 480 images (environ 40 minutes sans carte graphique).
  Les images déjà présentes dans DOSSIER sont gardées : après un changement de la pièce, prendre un dossier vide.
- `python assembler_video.py DOSSIER 1 120 ../../docs/piece/tour.mp4` fabrique la vidéo.
