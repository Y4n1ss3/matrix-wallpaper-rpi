# Pluie Matrix en fond d'écran – Raspberry Pi 500+

Fond d'écran animé façon « pluie numérique » de Matrix, pour Raspberry Pi OS (labwc / Wayland).
Colonnes de tailles différentes (effet de profondeur), couleur fixe ou arc-en-ciel animé.

## Principe

- `pcmanfm` garde le bureau (icônes, clic droit, glisser-déposer) avec un fond noir uni.
- `matrix_rain.py` affiche la pluie sur la couche `BOTTOM` de Wayland (gtk-layer-shell) :
  au-dessus du fond, sous les fenêtres et la barre des tâches, transparente et sans capture de clics.
- Limite connue : la pluie passe **devant** les icônes du bureau (elle est dessinée au-dessus de `pcmanfm`).
  Pour la rendre plus discrète, voir `paint_with_alpha` plus bas.

## Installation

1. Dépendances :

   ```bash
   sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1 fonts-noto-cjk
   ```

2. Copier `matrix_rain.py` dans votre dossier personnel (`~/matrix_rain.py`).

3. Fond du bureau en noir : clic droit sur le bureau → *Desktop Preferences* →
   mode « Fill with background color », couleur noire.

4. Test :

   ```bash
   python3 ~/matrix_rain.py &
   ```

## Lancement automatique au démarrage

Le fichier système `/etc/xdg/labwc/autostart` lance déjà le bureau et la barre des tâches.
Votre fichier ne doit contenir **que** la pluie (sinon vous aurez des barres en double) :

```bash
mkdir -p ~/.config/labwc
cat > ~/.config/labwc/autostart << 'EOF'
sleep 3
( while true; do python3 $HOME/matrix_rain.py; sleep 2; done ) &
EOF
```

La boucle relance le script quand il s'arrête. C'est voulu : à l'extinction de l'écran,
la fenêtre disparaît, le script quitte, puis il est relancé au réveil.

## Arrêter la pluie

```bash
pkill -f "while true"; pkill -f matrix_rain
```

(Si la boucle résiste : `sudo reboot`.)

## Réglages (en haut de `matrix_rain.py`)

| Variable | Rôle |
|---|---|
| `COULEUR` | `"arc-en-ciel"`, un nom (`"vert"`, `"rouge"`, `"bleu"`, `"violet"`, `"orange"`, `"blanc"`) ou un tuple RGB `(0.2, 0.9, 0.6)` |
| `TAILLES` / `POIDS` | tailles de caractères possibles et leur fréquence |
| `DENSITE` | nombre de colonnes (1 = normal, 2-3 = très dense) |
| `FPS` | fluidité (baisser à 20 si ça rame) |
| `FADE` | longueur des traînées (plus petit = plus longues) |
| `MIROIR` | katakana inversés comme dans le film (`True` / `False`) |
| `CHANGEMENT` | fréquence des caractères qui changent dans les traînées (0 = aucun, 1 = beaucoup) |
| `CYCLE` | arc-en-ciel : secondes pour un tour complet de couleurs |
| `SPREAD` | arc-en-ciel : écart de teinte gauche-droite (0 = même couleur partout) |

Appliquer un changement :

```bash
pkill -f "while true"; pkill -f matrix_rain
( while true; do python3 ~/matrix_rain.py; sleep 2; done ) &
```

### Rendre la pluie plus discrète (icônes plus lisibles)

À la toute fin de `on_draw`, ajoutez une opacité globale en remplaçant l'étape 3 par un
`cr.push_group()` / `cr.pop_group_to_source()` / `cr.paint_with_alpha(0.5)`, ou plus simplement
baissez les valeurs d'`alpha` dans `Drop.__init__`.

## Dépannage

- **Deux ou trois barres des tâches** : votre `~/.config/labwc/autostart` contient des lignes déjà
  lancées par le système. Gardez uniquement la pluie. Attention : `lwrespawn` relance la barre si on la
  tue ; `pkill -f lwrespawn` d'abord, ou redémarrez.
- **Pluie bloque les clics** : le script doit contenir `make_clickthrough` (déjà le cas).
- **Caractères en carrés** : `sudo apt install fonts-noto-cjk`, ou remplacez `CHARS` par des chiffres et lettres.
- **Pluie absente après extinction de l'écran** : vérifiez que l'autostart utilise bien la boucle
  `while true` ci-dessus ; sinon `pgrep -af matrix_rain` pour voir si le script tourne.
- **Saccades** : baissez `FPS` et/ou `DENSITE`, ou retirez les grandes `TAILLES`.
- **Session X11** (ancien Raspberry Pi OS) : ce script ne fonctionne que sous Wayland/labwc.

## Avertissements bénins

- `The directory '/home/.../Templates' doesn't exist` : `mkdir ~/Templates`.
- `pgrep: un motif ... plus long que 15 caractères` : vient de `lwrespawn`, sans conséquence.
