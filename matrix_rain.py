#!/usr/bin/env python3
import colorsys
import math
import random
import time
from collections import deque
import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, GLib, GtkLayerShell

# ---------------- RÉGLAGES ----------------
# COULEUR : "arc-en-ciel", un nom de la palette ci-dessous, ou un tuple RGB (0 à 1)
COULEUR = "bleu"
# COULEUR = "vert"
# COULEUR = (0.0, 0.8, 0.25)

PALETTE = {
    "vert":   (0.0, 0.8, 0.25),
    "rouge":  (0.9, 0.1, 0.1),
    "bleu":   (0.0, 0.7, 1.0),
    "violet": (0.6, 0.2, 0.9),
    "orange": (1.0, 0.5, 0.0),
    "blanc":  (0.8, 0.8, 0.8),
}

KATAKANA = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ"
CHARS = KATAKANA + "0123456789"
TAILLES = [10, 12, 14, 18]   # tailles possibles des caractères
POIDS   = [3,  3,  3,  2]    # fréquence de chaque taille (même ordre)
DENSITE = 3    # nombre de pluies : 1 = une par colonne de 14 px, 2-3 = très dense
FPS = 24         # fluidité
FADE = 0.10      # longueur des traînées (plus petit = traînée plus longue)
CYCLE = 20       # arc-en-ciel : secondes pour un tour complet de couleurs
SPREAD = 1.0     # arc-en-ciel : écart de teinte gauche-droite (0 = même couleur partout)
MIROIR = True    # katakana inversés comme dans le film
CHANGEMENT = 0.2 # caractères qui changent dans les traînées (0 = aucun, 1 = beaucoup)
# ------------------------------------------

TMAX = max(TAILLES)
# âge (en images) au-delà duquel une lettre est trop pâle pour être modifiée
AGE_MAX = int(math.log(0.08) / math.log(1.0 - FADE))


def couleur_trainee(pos, t):
    """Couleur de la traînée à la position horizontale pos (0 à 1)."""
    if COULEUR == "arc-en-ciel":
        return colorsys.hsv_to_rgb((t + SPREAD * pos) % 1.0, 1.0, 0.9)
    return PALETTE[COULEUR] if isinstance(COULEUR, str) else COULEUR


def couleur_tete(pos, t):
    """Version plus claire pour la tête de colonne."""
    if COULEUR == "arc-en-ciel":
        return colorsys.hsv_to_rgb((t + SPREAD * pos) % 1.0, 0.25, 1.0)
    base = couleur_trainee(pos, t)
    return tuple(v + (1.0 - v) * 0.75 for v in base)


def ecrire(c, x, y, ch):
    """Écrit un caractère à (x, y), en miroir si c'est un katakana."""
    c.save()
    if MIROIR and ch in KATAKANA:
        c.translate(x + c.text_extents(ch).x_advance, y)
        c.scale(-1, 1)
    else:
        c.translate(x, y)
    c.move_to(0, 0)
    c.show_text(ch)
    c.restore()


class Drop:
    """Une pluie : sa propre taille, vitesse et luminosité."""
    def __init__(self, w):
        self.size = random.choices(TAILLES, POIDS)[0]
        self.alpha = 0.35 + 0.65 * self.size / TMAX       # petit = terne (loin)
        self.speed = 0.35 + 0.65 * self.size / TMAX       # petit = lent
        self.trail = deque()  # lettres récentes : [x, y, caractère, image de naissance]
        self.respawn(w, initial=True)

    def respawn(self, w, initial=False):
        self.x = random.randrange(w // self.size + 1) * self.size
        self.y = random.randint(-60, 0) if initial else random.randint(-20, 0)
        self.acc = 0.0
        self.ch = random.choice(CHARS)


class Rain(Gtk.Window):
    def __init__(self):
        super().__init__()

        # Fenêtre transparente
        self.set_app_paintable(True)
        self.set_visual(self.get_screen().get_rgba_visual())
        css = Gtk.CssProvider()
        css.load_from_data(b"window { background: transparent; }")
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        # Couche BOTTOM : au-dessus du fond (pcmanfm), sous les fenêtres et le panneau
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                     GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_exclusive_zone(self, 0)   # respecte la barre des tâches
        try:
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        except AttributeError:
            pass

        # Les clics traversent la fenêtre
        self.connect("map", self.make_clickthrough)
        self.connect("size-allocate", self.make_clickthrough)

        self.surf = None
        self.drops = []
        self.frame = 0
        self.area = Gtk.DrawingArea()
        self.area.connect("draw", self.on_draw)
        self.add(self.area)
        GLib.timeout_add(1000 // FPS, self.tick)
        self.connect("unmap", lambda *a: Gtk.main_quit())
        Gdk.Display.get_default().connect("monitor-removed", lambda *a: Gtk.main_quit())

    def make_clickthrough(self, *args):
        self.input_shape_combine_region(cairo.Region())

    def tick(self):
        self.area.queue_draw()
        return True

    def setup(self, w, h):
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)  # masque des traînées
        self.drops = [Drop(w) for _ in range(int(w / 14 * DENSITE))]

    def changer_lettre(self, c, d):
        """Remplace parfois une lettre de la traînée, sans changer sa luminosité."""
        while d.trail and self.frame - d.trail[0][3] > AGE_MAX:
            d.trail.popleft()
        if not d.trail or random.random() >= CHANGEMENT:
            return
        lettre = random.choice(d.trail)
        x, y, ancien, naissance = lettre
        lettre[2] = random.choice(CHARS)
        c.set_font_size(d.size)
        c.set_operator(cairo.OPERATOR_DEST_OUT)   # efface l'ancienne
        c.set_source_rgba(1, 1, 1, 1)
        ecrire(c, x, y, ancien)
        c.set_operator(cairo.OPERATOR_OVER)
        c.set_source_rgba(1, 1, 1, d.alpha * (1.0 - FADE) ** (self.frame - naissance))
        ecrire(c, x, y, lettre[2])

    def on_draw(self, widget, cr):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        if self.surf is None or self.surf.get_width() != w or self.surf.get_height() != h:
            self.setup(w, h)

        # 1) Mise à jour du masque (lettres blanches, estompées peu à peu)
        c = cairo.Context(self.surf)
        c.set_operator(cairo.OPERATOR_DEST_OUT)
        c.paint_with_alpha(FADE)
        c.set_operator(cairo.OPERATOR_OVER)
        c.select_font_face("Noto Sans CJK JP")

        self.frame += 1
        for d in self.drops:
            d.acc += d.speed
            if d.acc >= 1.0:
                d.acc -= 1.0
                if d.y >= 0:                        # l'ancienne tête rejoint la traînée
                    c.set_font_size(d.size)
                    c.set_source_rgba(1, 1, 1, d.alpha)
                    ecrire(c, d.x, (d.y + 1) * d.size, d.ch)
                    d.trail.append([d.x, (d.y + 1) * d.size, d.ch, self.frame])
                d.y += 1
                d.ch = random.choice(CHARS)
                if (d.y + 1) * d.size > h and random.random() > 0.975:
                    d.respawn(w)
            self.changer_lettre(c, d)

        # 2) Coloration du masque avec un dégradé qui défile
        t = (time.time() / CYCLE) % 1.0
        grad = cairo.LinearGradient(0, 0, w, 0)
        n = 16
        for k in range(n + 1):
            pos = k / n
            grad.add_color_stop_rgb(pos, *couleur_trainee(pos, t))

        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_source(grad)
        cr.mask_surface(self.surf, 0, 0)

        # 3) Têtes de colonnes, en couleur claire
        cr.select_font_face("Noto Sans CJK JP")
        for d in self.drops:
            if d.y >= 0:
                r, g, b = couleur_tete(d.x / w, t)
                cr.set_font_size(d.size)
                cr.set_source_rgba(r, g, b, d.alpha)
                ecrire(cr, d.x, (d.y + 1) * d.size, d.ch)


win = Rain()
win.show_all()
Gtk.main()
