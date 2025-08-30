# -*- coding: utf-8 -*-
"""
Jeu de Scrabble simplifié en Python + Pygame (2 joueurs en local OU vs Ordinateur)
------------------------------------------------------------------------------
Design amélioré : animations, sons (optionnels), zoom IA, pop/validation/error sounds.

Conserve les règles/UI/IA précédentes.
"""
import random
import sys
import time
import math
import os
import pygame
from pygame import Rect

# -------------------- Config générale --------------------
WIDTH, HEIGHT = 1100, 760
BOARD_SIZE = 15
TILE = 40
MARGIN = 10
BOARD_ORIGIN = (MARGIN, MARGIN)
PANEL_X = BOARD_ORIGIN[0] + BOARD_SIZE * TILE + 20
PANEL_W = WIDTH - PANEL_X - 10
CENTER = (7, 7)  # case centrale

FPS = 60

# Vérification dictionnaire (peut être togglée en jeu avec TAB)
DICT_CHECK = False

# -------------------- Distribution & scores (FR approximatif) --------------------
LETTER_DISTRIB = {
    'A': 9, 'B': 2, 'C': 2, 'D': 3, 'E': 15,
    'F': 2, 'G': 2, 'H': 2, 'I': 8, 'J': 1,
    'K': 1, 'L': 5, 'M': 3, 'N': 6, 'O': 6,
    'P': 2, 'Q': 1, 'R': 6, 'S': 6, 'T': 6,
    'U': 6, 'V': 2, 'W': 1, 'X': 1, 'Y': 1, 'Z': 1,
}
LETTER_POINTS = {
    'A': 1, 'B': 3, 'C': 3, 'D': 2, 'E': 1,
    'F': 4, 'G': 2, 'H': 4, 'I': 1, 'J': 8,
    'K': 10, 'L': 1, 'M': 2, 'N': 1, 'O': 1,
    'P': 3, 'Q': 8, 'R': 1, 'S': 1, 'T': 1,
    'U': 1, 'V': 4, 'W': 10, 'X': 10, 'Y': 10, 'Z': 10,
}

# -------------------- Dictionnaire interne (démo) --------------------
DICT_WORDS = set('''
BONJOUR SALUT TEST MOT JEU JEUX CODE PYTHON PYGAME SCRABBLE LETTRE MOTS JOUEUR SCORE
MAISON VOITURE VILLE ROUTE MER MERE PERE SOEUR FRERE AMI AMIE AMIS AMIES TABLE CHAISE
CLAVIER SOURIS ECRAN LIVRE EAU FEU TERRE AIR VENT LUNE SOLEIL ETOILE NUIT JOUR MATIN
APRES MIDI SOIR COEUR TETE MAIN PIED NEZ YEUX OREILLE BOUCHE
'''.split())

# -------------------- Bonus du plateau --------------------
BONUS_LAYOUT = [
    [4,0,0,1,0,0,0,4,0,0,0,1,0,0,4],
    [0,3,0,0,0,2,0,0,0,2,0,0,0,3,0],
    [0,0,3,0,0,1,0,0,0,1,0,0,3,0,0],
    [1,0,0,3,0,0,1,0,1,0,0,3,0,0,1],
    [0,0,0,0,3,0,0,1,0,0,3,0,0,0,0],
    [0,2,1,0,0,2,0,0,0,2,0,0,1,2,0],
    [0,0,0,1,0,0,1,0,1,0,0,1,0,0,0],
    [4,0,0,0,1,0,0,3,0,0,1,0,0,0,4],
    [0,0,0,1,0,0,1,0,1,0,0,1,0,0,0],
    [0,2,1,0,0,2,0,0,0,2,0,0,1,2,0],
    [0,0,0,0,3,0,0,1,0,0,3,0,0,0,0],
    [1,0,0,3,0,0,1,0,1,0,0,3,0,0,1],
    [0,0,3,0,0,1,0,0,0,1,0,0,3,0,0],
    [0,3,0,0,0,2,0,0,0,2,0,0,0,3,0],
    [4,0,0,1,0,0,0,4,0,0,0,1,0,0,4],
]

# -------------------- Objets & état --------------------
class Tile:
    def __init__(self, letter):
        self.letter = letter
        self.points = LETTER_POINTS[letter]
        self.selected = False  # pour échange

class Player:
    def __init__(self, name):
        self.name = name
        self.rack = []  # list[Tile]
        self.score = 0

class AIPlayer(Player):
    def __init__(self, name="Ordinateur"):
        super().__init__(name)

class Game:
    def __init__(self, vs_ai=False):
        pygame.init()
        try:
            pygame.mixer.init()
        except Exception:
            pass
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Scrabble - FR (amélioré)")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(None, 28)
        self.small = pygame.font.SysFont(None, 22)
        self.big = pygame.font.SysFont(None, 36)

        # load sounds (optional files)
        self.snd_pop = self._safe_load_sound('sounds/pop.wav')
        self.snd_ding = self._safe_load_sound('sounds/ding.wav')
        self.snd_error = self._safe_load_sound('sounds/error.wav')

        # Mode
        self.vs_ai = vs_ai

        # État du jeu
        self.board = [[None for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
        self.sack = self._init_sack()
        if self.vs_ai:
            self.players = [Player("Joueur 1"), AIPlayer("Ordinateur")]
        else:
            self.players = [Player("Joueur 1"), Player("Joueur 2")]
        self.current = 0
        self.turn_tiles = {}  # (r,c) -> Tile posée ce tour
        self.first_move_done = False
        self.info = "Bienvenue ! Glissez vos lettres. TAB: dict ON/OFF"
        self.running = True
        self.ai_pending = False

        # UI elements & animations
        self.buttons = self._build_buttons()
        self.animations = []  # 'drop', 'score', 'zoom'
        self.flash_cells = []  # (r,c,t0)
        self.fade_alpha = 255
        self.error_shake_until = 0

        # Tirage initial
        for p in self.players:
            self.draw_to_seven(p)

        # Si l'IA commence (cas rare)
        if self.vs_ai and isinstance(self.players[self.current], AIPlayer):
            self.ai_pending = True

    def _safe_load_sound(self, path):
        try:
            if os.path.exists(path):
                return pygame.mixer.Sound(path)
        except Exception:
            pass
        return None

    def _init_sack(self):
        arr = []
        for ch, n in LETTER_DISTRIB.items():
            arr += [ch] * n
        random.shuffle(arr)
        return arr

    def draw_to_seven(self, player):
        while len(player.rack) < 7 and self.sack:
            player.rack.append(Tile(self.sack.pop()))

    # -------------------- UI helpers --------------------
    def _build_buttons(self):
        bx = PANEL_X + 20
        by = 140
        bw, bh = PANEL_W - 40, 40
        gap = 10
        labels = ["Valider (Entrée)", "Annuler", "Passer", "Échanger"]
        btns = []
        for i, lab in enumerate(labels):
            rect = Rect(bx, by + i*(bh+gap), bw, bh)
            btns.append((rect, lab))
        return btns

    def draw_board(self):
        # fond
        self.screen.fill((245, 242, 235))
        # grille + bonus
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                x = BOARD_ORIGIN[0] + c*TILE
                y = BOARD_ORIGIN[1] + r*TILE
                rect = Rect(x, y, TILE, TILE)
                bonus = BONUS_LAYOUT[r][c]
                color = (230, 222, 211)
                label = None
                if bonus == 1:
                    color, label = (200, 220, 255), 'DL'
                elif bonus == 2:
                    color, label = (160, 200, 255), 'TL'
                elif bonus == 3:
                    color, label = (255, 200, 200), 'DW'
                elif bonus == 4:
                    color, label = (255, 140, 140), 'TW'
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, (120, 100, 80), rect, 1)
                if label:
                    txt = self.small.render(label, True, (60,40,30))
                    self.screen.blit(txt, txt.get_rect(center=rect.center))

        # centre
        cx = BOARD_ORIGIN[0] + CENTER[1]*TILE
        cy = BOARD_ORIGIN[1] + CENTER[0]*TILE
        pygame.draw.rect(self.screen, (255, 230, 160), Rect(cx, cy, TILE, TILE), 3)

        # lettres déjà posées
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                tile = self.board[r][c]
                if tile:
                    self._draw_tile_at(tile, r, c, placed=True)

        # lettres du tour (par dessus) - mais on gère les animations de "drop"
        anim_tiles = {a['tile'] for a in self.animations if a.get('type') == 'drop'}
        for (r,c), tile in self.turn_tiles.items():
            if tile in anim_tiles:
                continue
            self._draw_tile_at(tile, r, c, placed=False)

        # draw active animations over board
        for a in list(self.animations):
            if a.get('type') == 'drop':
                self._draw_anim_drop(a)
            if a.get('type') == 'zoom':
                self._draw_anim_zoom(a)

        # flash des cellules validées
        if self.flash_cells:
            self._draw_flash_cells()

    def _draw_tile_at(self, tile, r, c, placed, scale=1.0):
        size = int((TILE-4) * scale)
        x = BOARD_ORIGIN[0] + c*TILE + (TILE-4 - size)//2 + 2
        y = BOARD_ORIGIN[1] + r*TILE + (TILE-4 - size)//2 + 2
        rect = Rect(x, y, size, size)
        col = (250, 245, 225) if placed else (255, 255, 240)
        pygame.draw.rect(self.screen, col, rect, border_radius=6)
        pygame.draw.rect(self.screen, (100,80,60), rect, 2, border_radius=6)
        text = self.font.render(tile.letter, True, (30,20,10))
        self.screen.blit(text, text.get_rect(center=(rect.centerx, rect.centery-4)))
        pts = self.small.render(str(tile.points), True, (40,30,20))
        self.screen.blit(pts, (rect.right-16, rect.bottom-18))

    def _draw_anim_drop(self, a):
        now = time.time()
        t0 = a['start']
        dur = a.get('dur', 0.20)
        progress = min(1.0, (now - t0) / dur)
        sx, sy = a.get('start_pos', (0,0))
        tr, tc = a['to_cell']
        tx = BOARD_ORIGIN[0] + tc*TILE + 2
        ty = BOARD_ORIGIN[1] + tr*TILE + 2
        e = 1 - (1-progress)**3
        cx = sx + (tx - sx) * e
        cy = sy + (ty - sy) * e
        rect = Rect(int(cx), int(cy), TILE-4, TILE-4)
        pygame.draw.rect(self.screen, (255,255,240), rect, border_radius=6)
        pygame.draw.rect(self.screen, (100,80,60), rect, 2, border_radius=6)
        txt = self.font.render(a['tile'].letter, True, (30,20,10))
        self.screen.blit(txt, txt.get_rect(center=rect.center))
        # play pop sound once when finished
        if progress >= 1.0:
            if not a.get('played'):
                if self.snd_pop:
                    try:
                        self.snd_pop.play()
                    except Exception:
                        pass
                a['played'] = True
            if (tr,tc) not in self.turn_tiles and self.board[tr][tc] is None:
                self.turn_tiles[(tr,tc)] = a['tile']
            try:
                self.animations.remove(a)
            except ValueError:
                pass

    def _draw_anim_score(self, a):
        now = time.time()
        t0 = a['start']
        dur = a.get('dur', 1.0)
        elapsed = now - t0
        if elapsed > dur:
            try:
                self.animations.remove(a)
            except ValueError:
                pass
            return
        progress = elapsed / dur
        x, y = a.get('pos', (PANEL_X + PANEL_W//2, 100))
        oy = -int(40 * progress)
        surf = self.big.render(a.get('text', ''), True, (20,160,20))
        shadow = self.big.render(a.get('text', ''), True, (0,0,0))
        self.screen.blit(shadow, shadow.get_rect(center=(x+2, y+oy+2)))
        self.screen.blit(surf, surf.get_rect(center=(x, y + oy)))

    def _draw_anim_zoom(self, a):
        # zoom animation over a set of cells (used for IA celebration)
        now = time.time()
        t0 = a['start']
        dur = a.get('dur', 0.7)
        elapsed = now - t0
        if elapsed > dur:
            try:
                self.animations.remove(a)
            except ValueError:
                pass
            return
        progress = elapsed / dur
        # ease in-out
        p = 0.5 - 0.5*math.cos(min(1, progress) * math.pi)
        scale = 1.0 + 0.25 * p
        for (r,c) in a.get('cells', []):
            self._draw_tile_at(self.board[r][c], r, c, placed=True, scale=scale)

    def _draw_flash_cells(self):
        t = time.time()
        for (r,c,t0) in list(self.flash_cells):
            elapsed = t - t0
            if elapsed > 0.6:
                self.flash_cells.remove((r,c,t0))
                continue
            alpha = int(180 * (1 - elapsed/0.6))
            x = BOARD_ORIGIN[0] + c*TILE
            y = BOARD_ORIGIN[1] + r*TILE
            s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
            s.fill((255, 255, 0, alpha))
            self.screen.blit(s, (x, y))

    def draw_panel(self):
        shake_dx = 0
        now = time.time()
        if now < self.error_shake_until:
            amt = (self.error_shake_until - now) * 20
            shake_dx = int(6 * math.sin(now*40) * max(0, min(1, amt)))
        panel_rect = Rect(PANEL_X + shake_dx, 0, PANEL_W, HEIGHT)
        pygame.draw.rect(self.screen, (235,230,225), panel_rect)
        pygame.draw.line(self.screen, (120,100,80), (panel_rect.x,0),(panel_rect.x,HEIGHT), 2)
        pl = self.players[self.current]
        title_surf = self.big.render(f"{pl.name}", True, (20,20,20))
        glow_rect = Rect(panel_rect.x+12, 14, PANEL_W-44, 42)
        pygame.draw.rect(self.screen, (250,245,235), glow_rect, border_radius=6)
        pygame.draw.rect(self.screen, (220,200,180), glow_rect, 1, border_radius=6)
        self.screen.blit(title_surf, (panel_rect.x+20, 20))
        sc1 = self.font.render(f"Score J1: {self.players[0].score}", True, (20,20,20))
        sc2 = self.font.render(f"Score J2: {self.players[1].score}", True, (20,20,20))
        self.screen.blit(sc1, (panel_rect.x+20, 60))
        self.screen.blit(sc2, (panel_rect.x+20, 85))

        info = self.small.render(self.info, True, (30,30,30))
        self.screen.blit(info, (panel_rect.x+20, 115))

        mouse_pos = pygame.mouse.get_pos()
        for rect, lab in self.buttons:
            r = Rect(rect.x + shake_dx, rect.y, rect.w, rect.h)
            hovered = r.collidepoint(mouse_pos)
            base_col = (255,255,255)
            if hovered:
                t = time.time()
                h = 12 + int(8*math.sin(t*4))
                fill = (255-h, 255-h//2, 255)
            else:
                fill = base_col
            pygame.draw.rect(self.screen, fill, r, border_radius=8)
            pygame.draw.rect(self.screen, (120,100,80), r, 2, border_radius=8)
            txt = self.font.render(lab, True, (20,20,20))
            self.screen.blit(txt, txt.get_rect(center=r.center))

        dd = "ON" if DICT_CHECK else "OFF"
        ddcol = (10,120,10) if DICT_CHECK else (150,50,50)
        ddtext = self.font.render(f"Dictionnaire: {dd}  (TAB)", True, ddcol)
        self.screen.blit(ddtext, (panel_rect.x+20, 340))

        left = self.font.render(f"Lettres restantes: {len(self.sack)}", True, (20,20,20))
        self.screen.blit(left, (panel_rect.x+20, 370))

        self.draw_rack(self.players[self.current], offset_x=shake_dx)

    def draw_rack(self, player, offset_x=0):
        rack_rect = Rect(PANEL_X+20 + offset_x, 410, PANEL_W-40, 110)
        pygame.draw.rect(self.screen, (244,240,235), rack_rect, border_radius=8)
        pygame.draw.rect(self.screen, (120,100,80), rack_rect, 2, border_radius=8)
        start_x = rack_rect.x + 12
        y = rack_rect.y + rack_rect.h//2
        gap = (rack_rect.w - 24 - 7*(TILE)) // 6
        self.rack_positions = []
        for i, tile in enumerate(player.rack):
            x = start_x + i*(TILE + gap)
            r = Rect(x, y - TILE//2, TILE, TILE)
            self.rack_positions.append((r, tile))
            self._draw_rack_tile(r, tile)

    def _draw_rack_tile(self, rect, tile):
        base = (255, 255, 240) if not tile.selected else (220, 240, 255)
        pulse = 1.0
        if tile.selected:
            pulse = 1.0 + 0.03*math.sin(time.time()*10)
        pr = Rect(rect.x, rect.y, int(rect.w*pulse), int(rect.h*pulse))
        pr.center = rect.center
        pygame.draw.rect(self.screen, base, pr, border_radius=8)
        pygame.draw.rect(self.screen, (100,80,60), pr, 2, border_radius=8)
        text = self.font.render(tile.letter, True, (30,20,10))
        self.screen.blit(text, text.get_rect(center=(pr.centerx, pr.centery-4)))
        pts = self.small.render(str(tile.points), True, (40,30,20))
        self.screen.blit(pts, (pr.right-16, pr.bottom-18))

    # -------------------- Placement & validation --------------------
    def board_cell_from_pos(self, pos):
        x, y = pos
        bx, by = BOARD_ORIGIN
        if bx <= x < bx + BOARD_SIZE*TILE and by <= y < by + BOARD_SIZE*TILE:
            c = (x - bx)//TILE
            r = (y - by)//TILE
            return int(r), int(c)
        return None

    def click_on_button(self, pos):
        for i,(rect,_) in enumerate(self.buttons):
            if rect.collidepoint(pos):
                return i
        return None

    def start_drag(self, pos):
        pl = self.players[self.current]
        for rect, tile in self.rack_positions:
            if rect.collidepoint(pos):
                self.dragging = tile
                self.drag_offset = (rect.x - pos[0], rect.y - pos[1])
                return
        self.dragging = None

    def place_drag(self, pos):
        if not self.dragging:
            return
        cell = self.board_cell_from_pos(pos)
        pl = self.players[self.current]
        if cell:
            r, c = cell
            if (r,c) not in self.turn_tiles and self.board[r][c] is None:
                tile = self.dragging
                try:
                    pl.rack.remove(tile)
                except ValueError:
                    pass
                anim = {
                    'type': 'drop',
                    'tile': tile,
                    'start_pos': pygame.mouse.get_pos(),
                    'to_cell': (r, c),
                    'start': time.time(),
                    'dur': 0.20,
                }
                self.animations.append(anim)
        self.dragging = None

    def right_click(self, pos):
        cell = self.board_cell_from_pos(pos)
        if cell and cell in self.turn_tiles:
            tile = self.turn_tiles.pop(cell)
            self.players[self.current].rack.append(tile)

    def _fail(self, message):
        self.info = message
        self.error_shake_until = time.time() + 0.35
        if self.snd_error:
            try:
                self.snd_error.play()
            except Exception:
                pass

    def cancel_turn(self):
        pl = self.players[self.current]
        for tile in self.turn_tiles.values():
            pl.rack.append(tile)
        self.turn_tiles.clear()

    def pass_turn(self):
        self.cancel_turn()
        self.current = 1 - self.current
        self.info = "Tour passé."
        if self.vs_ai and isinstance(self.players[self.current], AIPlayer):
            self.ai_pending = True

    def exchange_selected(self):
        pl = self.players[self.current]
        selected = [t for t in pl.rack if t.selected]
        if not selected:
            self._fail("Sélectionnez des tuiles à échanger (clic).")
            return
        if not self.sack:
            self._fail("Sac vide: échange impossible.")
            return
        for t in selected:
            pl.rack.remove(t)
            self.sack.insert(0, t.letter)
        random.shuffle(self.sack)
        self.draw_to_seven(pl)
        self.current = 1 - self.current
        self.info = "Échange effectué, tour suivant."
        if self.vs_ai and isinstance(self.players[self.current], AIPlayer):
            self.ai_pending = True

    def validate_move(self):
        global DICT_CHECK
        if not self.turn_tiles:
            self._fail("Aucune tuile posée.")
            return
        coords = sorted(self.turn_tiles.keys())
        rows = {r for r,c in coords}
        cols = {c for r,c in coords}
        same_row = len(rows) == 1
        same_col = len(cols) == 1
        if not (same_row or same_col):
            self._fail("Les tuiles doivent être sur une même ligne ou colonne.")
            return
        if same_row:
            r = next(iter(rows))
            cmin, cmax = min(cols), max(cols)
            for c in range(cmin, cmax+1):
                if self.board[r][c] is None and (r,c) not in self.turn_tiles:
                    self._fail("Le mot doit être contigu (pas de trou).")
                    return
        else:
            c = next(iter(cols))
            rmin, rmax = min(rows), max(rows)
            for r in range(rmin, rmax+1):
                if self.board[r][c] is None and (r,c) not in self.turn_tiles:
                    self._fail("Le mot doit être contigu (pas de trou).")
                    return
        touching_existing = False
        for (r,c) in coords:
            for dr,dc in [(1,0),(-1,0),(0,1),(0,-1)]:
                rr, cc = r+dr, c+dc
                if 0 <= rr < BOARD_SIZE and 0 <= cc < BOARD_SIZE and self.board[rr][cc] is not None:
                    touching_existing = True
                    break
            if touching_existing:
                break
        if not self.first_move_done:
            if CENTER not in coords:
                self._fail("Premier coup: couvrir la case centrale.")
                return
            touching_existing = True
        if not touching_existing:
            self._fail("Le mot doit toucher une lettre existante.")
            return

        words = []
        score_total = 0

        def collect_word(r, c, dr, dc):
            sr, sc = r, c
            while 0 <= sr-dr < BOARD_SIZE and 0 <= sc-dc < BOARD_SIZE and (self.board[sr-dr][sc-dc] or (sr-dr, sc-dc) in self.turn_tiles):
                sr -= dr; sc -= dc
            letters = []
            positions = []
            rr, cc = sr, sc
            while 0 <= rr < BOARD_SIZE and 0 <= cc < BOARD_SIZE and (self.board[rr][cc] or (rr,cc) in self.turn_tiles):
                tile = self.turn_tiles.get((rr,cc)) or self.board[rr][cc]
                letters.append(tile.letter)
                positions.append((rr,cc))
                rr += dr; cc += dc
            return ''.join(letters), positions

        if same_row:
            r = next(iter(rows))
            main_c = min(cols)
            word, pos = collect_word(r, main_c, 0, 1)
            if len(word) < 2 and self.first_move_done:
                self._fail("Mot trop court.")
                return
            words.append((word, pos))
            for (rr,cc) in coords:
                w, p = collect_word(rr, cc, 1, 0)
                if len(w) > 1:
                    words.append((w, p))
        else:
            c = next(iter(cols))
            main_r = min(rows)
            word, pos = collect_word(main_r, c, 1, 0)
            if len(word) < 2 and self.first_move_done:
                self._fail("Mot trop court.")
                return
            words.append((word, pos))
            for (rr,cc) in coords:
                w, p = collect_word(rr, cc, 0, 1)
                if len(w) > 1:
                    words.append((w, p))

        if DICT_CHECK:
            for w,_ in words:
                if w.upper() not in DICT_WORDS:
                    self._fail(f"Mot invalide: {w} (TAB pour désactiver)")
                    return

        def score_word(w, positions):
            total = 0
            word_mult = 1
            for (rr,cc), ch in zip(positions, w):
                tile = self.turn_tiles.get((rr,cc)) or self.board[rr][cc]
                base = LETTER_POINTS[tile.letter]
                if (rr,cc) in self.turn_tiles:
                    bonus = BONUS_LAYOUT[rr][cc]
                    if bonus == 1: base *= 2
                    elif bonus == 2: base *= 3
                    elif bonus == 3: word_mult *= 2
                    elif bonus == 4: word_mult *= 3
                total += base
            return total * word_mult

        for w,pos in words:
            score_total += score_word(w, pos)

        if len(self.turn_tiles) == 7:
            score_total += 50

        # Appliquer
        self.players[self.current].score += score_total
        last_cells = []
        for (r,c), t in self.turn_tiles.items():
            self.board[r][c] = t
            last_cells.append((r,c))
        self.turn_tiles.clear()

        # Animations & son
        self.animations.append({'type': 'score','text': f'+{score_total}','pos': (PANEL_X + PANEL_W//2, 100),'start': time.time(),'dur': 1.0})
        self.flash_cells = [(r,c,time.time()) for (r,c) in last_cells]
        # play ding
        if self.snd_ding:
            try:
                self.snd_ding.play()
            except Exception:
                pass
        # schedule zoom on last cells (celebration)
        if last_cells:
            self.animations.append({'type':'zoom','cells': last_cells,'start': time.time(),'dur': 0.7})

        self.first_move_done = True
        self.info = f"Coup validé. +{score_total} points"

        # Repioche, changement de joueur
        pl = self.players[self.current]
        self.draw_to_seven(pl)
        if not self.sack and len(pl.rack) == 0:
            self.end_game()
            return
        self.current = 1 - self.current
        if self.vs_ai and isinstance(self.players[self.current], AIPlayer):
            self.ai_pending = True

    def end_game(self):
        rest = [sum(t.points for t in p.rack) for p in self.players]
        self.players[0].score -= rest[0]
        self.players[1].score -= rest[1]
        if len(self.players[0].rack) == 0:
            self.players[0].score += rest[1]
        if len(self.players[1].rack) == 0:
            self.players[1].score += rest[0]
        self.info = "Partie terminée ! Cliquez pour quitter."
        self.running = False

    def reset(self):
        """Reset game state to start a new game with same players/mode."""
        # clear board
        self.board = [[None for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
        # refill sack and reset players' racks and scores
        self.sack = self._init_sack()
        for p in self.players:
            p.rack = []
            p.score = 0
        self.turn_tiles = {}
        self.first_move_done = False
        self.info = "Nouvelle partie. Glissez vos lettres."
        self.running = True
        self.ai_pending = False
        # draw new racks
        for p in self.players:
            self.draw_to_seven(p)

    # -------------------- IA : tentative de coup --------------------
    def ai_take_turn(self):
        ai = self.players[self.current]
        def try_place_word(word, r, c, dr, dc):
            pool = {}
            for t in ai.rack:
                pool.setdefault(t.letter, []).append(t)
            to_place = {}
            rr, cc = r, c
            for ch in word:
                if not (0 <= rr < BOARD_SIZE and 0 <= cc < BOARD_SIZE):
                    return False
                board_tile = self.board[rr][cc]
                if board_tile is not None:
                    if board_tile.letter != ch:
                        return False
                else:
                    if ch not in pool or not pool[ch]:
                        return False
                    to_place[(rr,cc)] = pool[ch].pop()
                rr += dr; cc += dc
            if not to_place:
                return False
            self.turn_tiles.clear()
            for (rr,cc), tile in to_place.items():
                self.turn_tiles[(rr,cc)] = tile
                ai.rack.remove(tile)
            prev_info = self.info
            self.validate_move()
            success = self.info.startswith("Coup validé")
            if not success:
                for tile in to_place.values():
                    ai.rack.append(tile)
                self.turn_tiles.clear()
                self.info = prev_info
                return False
            return True

        candidates = sorted(list(DICT_WORDS), key=lambda w: -len(w))

        if not self.first_move_done:
            for w in candidates:
                L = len(w)
                for i in range(L):
                    c0 = CENTER[1] - i
                    r0 = CENTER[0]
                    if 0 <= c0 and c0 + L <= BOARD_SIZE:
                        if try_place_word(w, r0, c0, 0, 1):
                            self.ai_pending = False
                            return
                for i in range(L):
                    r0 = CENTER[0] - i
                    c0 = CENTER[1]
                    if 0 <= r0 and r0 + L <= BOARD_SIZE:
                        if try_place_word(w, r0, c0, 1, 0):
                            self.ai_pending = False
                            return
        else:
            anchors = set()
            for r in range(BOARD_SIZE):
                for c in range(BOARD_SIZE):
                    if self.board[r][c] is not None:
                        for dr,dc in [(1,0),(-1,0),(0,1),(0,-1)]:
                            rr,cc = r+dr, c+dc
                            if 0 <= rr < BOARD_SIZE and 0 <= cc < BOARD_SIZE and self.board[rr][cc] is None:
                                anchors.add((rr,cc))
            for w in candidates:
                L = len(w)
                for r in range(BOARD_SIZE):
                    for c in range(BOARD_SIZE - L + 1):
                        cells = [(r, c+i) for i in range(L)]
                        if not any(cell in anchors for cell in cells):
                            continue
                        if try_place_word(w, r, c, 0, 1):
                            self.ai_pending = False
                            return
                for c in range(BOARD_SIZE):
                    for r in range(BOARD_SIZE - L + 1):
                        cells = [(r+i, c) for i in range(L)]
                        if not any(cell in anchors for cell in cells):
                            continue
                        if try_place_word(w, r, c, 1, 0):
                            self.ai_pending = False
                            return
        if self.sack and len(ai.rack) >= 2:
            for t in ai.rack[:2]:
                t.selected = True
            self.exchange_selected()
            for t in self.players[self.current].rack:
                t.selected = False
            self.ai_pending = False
            return
        self.pass_turn()
        self.ai_pending = False

    # -------------------- Boucle principale --------------------
    def run(self):
        self.dragging = None
        while True:
            self.clock.tick(FPS)

            # Tour de l'IA ?
            if self.vs_ai and isinstance(self.players[self.current], AIPlayer) and self.ai_pending and self.running:
                # small delay to let animations/sounds be visible
                time.sleep(0.25)
                self.ai_take_turn()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                elif event.type == pygame.KEYDOWN:
                    # When game over, allow quick restart/quit via keys
                    if not self.running:
                        if event.key == pygame.K_r:
                            self.reset()
                        elif event.key == pygame.K_q or event.key == pygame.K_ESCAPE:
                            pygame.quit(); sys.exit()
                        continue
                    if event.key == pygame.K_RETURN:
                        self.validate_move()
                    elif event.key == pygame.K_ESCAPE:
                        pygame.quit(); sys.exit()
                    elif event.key == pygame.K_BACKSPACE:
                        self.cancel_turn()
                        self.info = "Coup annulé (tuiles remontées)."
                    elif event.key == pygame.K_TAB:
                        global DICT_CHECK
                        DICT_CHECK = not DICT_CHECK
                        self.info = f"Dictionnaire: {'ON' if DICT_CHECK else 'OFF'}"
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if not self.running:
                            # game over UI: check restart/quit buttons
                            rx = WIDTH//2 - 140
                            ry = HEIGHT//2 - 40
                            rw = 280
                            rh = 48
                            restart_rect = Rect(rx, ry, rw, rh)
                            quit_rect = Rect(rx, ry + 84, rw, rh)
                            if restart_rect.collidepoint(event.pos):
                                self.reset()
                                continue
                            if quit_rect.collidepoint(event.pos):
                                pygame.quit(); sys.exit()
                            # otherwise ignore clicks while game over
                            continue
                        btn = self.click_on_button(event.pos)
                        if btn is not None:
                            if btn == 0: self.validate_move()
                            elif btn == 1: self.cancel_turn(); self.info = "Coup annulé."
                            elif btn == 2: self.pass_turn()
                            elif btn == 3: self.exchange_selected()
                        else:
                            toggled = False
                            pl = self.players[self.current]
                            for rect, tile in getattr(self, 'rack_positions', []):
                                if rect.collidepoint(event.pos):
                                    mods = pygame.key.get_mods()
                                    if mods & pygame.KMOD_SHIFT:
                                        tile.selected = not tile.selected
                                        toggled = True
                                    else:
                                        self.start_drag(event.pos)
                                    break
                            if not toggled and not self.dragging:
                                self.start_drag(event.pos)
                    elif event.button == 3:
                        self.right_click(event.pos)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.place_drag(event.pos)
                elif event.type == pygame.MOUSEMOTION and self.dragging:
                    pass

            # Rendu
            self.draw_board()
            self.draw_panel()

            # Ombre de drag
            if self.dragging:
                mx, my = pygame.mouse.get_pos()
                x = mx + (self.drag_offset[0] if hasattr(self, 'drag_offset') else -TILE//2)
                y = my + (self.drag_offset[1] if hasattr(self, 'drag_offset') else -TILE//2)
                rect = Rect(x, y, TILE, TILE)
                pygame.draw.rect(self.screen, (255,255,220), rect, border_radius=8)
                pygame.draw.rect(self.screen, (120,100,80), rect, 2, border_radius=8)
                text = self.font.render(self.dragging.letter, True, (30,20,10))
                self.screen.blit(text, text.get_rect(center=(rect.centerx, rect.centery-4)))
                pts = self.small.render(str(self.dragging.points), True, (40,30,20))
                self.screen.blit(pts, (rect.right-16, rect.bottom-18))

            # draw score animations (above UI)
            for a in list(self.animations):
                if a.get('type') == 'score':
                    self._draw_anim_score(a)

            # Fade-in overlay au lancement
            if self.fade_alpha > 0:
                overlay = pygame.Surface((WIDTH, HEIGHT))
                overlay.fill((0,0,0))
                overlay.set_alpha(self.fade_alpha)
                self.screen.blit(overlay, (0,0))
                self.fade_alpha = max(0, self.fade_alpha - 18)

            # Game over overlay (when running == False)
            if not self.running:
                s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                s.fill((0,0,0,160))
                self.screen.blit(s, (0,0))
                title = self.big.render("Partie terminée", True, (255,255,255))
                self.screen.blit(title, title.get_rect(center=(WIDTH//2, HEIGHT//2 - 140)))
                # scores
                sc1 = self.font.render(f"{self.players[0].name}: {self.players[0].score}", True, (255,255,255))
                sc2 = self.font.render(f"{self.players[1].name}: {self.players[1].score}", True, (255,255,255))
                self.screen.blit(sc1, sc1.get_rect(center=(WIDTH//2, HEIGHT//2 - 80)))
                self.screen.blit(sc2, sc2.get_rect(center=(WIDTH//2, HEIGHT//2 - 50)))
                # buttons
                rx = WIDTH//2 - 140
                ry = HEIGHT//2 - 40
                rw = 280
                rh = 48
                restart_rect = Rect(rx, ry, rw, rh)
                quit_rect = Rect(rx, ry + 84, rw, rh)
                pygame.draw.rect(self.screen, (240,240,240), restart_rect, border_radius=10)
                pygame.draw.rect(self.screen, (240,240,240), quit_rect, border_radius=10)
                pygame.draw.rect(self.screen, (120,100,80), restart_rect, 2, border_radius=10)
                pygame.draw.rect(self.screen, (120,100,80), quit_rect, 2, border_radius=10)
                rtxt = self.font.render("Recommencer (R)", True, (20,20,20))
                qtxt = self.font.render("Quitter (Q)", True, (20,20,20))
                self.screen.blit(rtxt, rtxt.get_rect(center=restart_rect.center))
                self.screen.blit(qtxt, qtxt.get_rect(center=quit_rect.center))
            pygame.display.flip()

# -------------------- Menu graphique (avant la partie) --------------------
def choose_mode_ui():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Scrabble - Choix du mode")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont(None, 42)
    small = pygame.font.SysFont(None, 28)

    # try to load background image
    bg_img = None
    try:
        bg_path = os.path.join(os.path.dirname(__file__), 'bg.jpg')
        if os.path.exists(bg_path):
            bg_img = pygame.image.load(bg_path).convert()
            bg_img = pygame.transform.smoothscale(bg_img, (WIDTH, HEIGHT))
    except Exception:
        bg_img = None

    # try to play background music looping
    music_playing = False
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        music_path = os.path.join(os.path.dirname(__file__), 'bg.mp3')
        if os.path.exists(music_path):
            pygame.mixer.music.load(music_path)
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play(-1)
            music_playing = True
    except Exception:
        music_playing = False

    # scrolling intro text
    def show_intro():
        intro_lines = [
            "Bienvenue au Scrabble simplifié !",
            "- Glissez les tuiles depuis votre chevalet pour les poser.",
            "- Appuyez sur ENTER pour valider votre coup.",
            "- BACKSPACE annule le coup (les tuiles remontent).",
            "- Maintenez SHIFT + clic pour sélectionner une tuile à échanger.",
            "- Clic droit: retourner une tuile posée ce tour au chevalet.",
            "- Utilisez les cases multiplicatrices pour maximiser vos points.",
            "Bonne partie ! Cliquez ou appuyez pour passer ce message.",
        ]

        title_surf = font.render("Comment jouer", True, (250,250,250))
        line_surfs = [small.render(l, True, (235,235,235)) for l in intro_lines]
        spacing = 44
        total_h = spacing * (len(line_surfs) + 2)
        y = HEIGHT + 20
        speed = 40.0

        running_intro = True
        while running_intro:
            dt = clock.tick(60)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN or (ev.type == pygame.MOUSEBUTTONDOWN):
                    running_intro = False

            # draw background
            if bg_img:
                screen.blit(bg_img, (0,0))
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((0,0,0,120))
                screen.blit(overlay, (0,0))
            else:
                screen.fill((30,30,36))

            tx = title_surf.get_rect(center=(WIDTH//2, int(y - spacing)))
            screen.blit(title_surf, tx)
            for i, surf in enumerate(line_surfs):
                yy = int(y + i * spacing)
                surf_rect = surf.get_rect(center=(WIDTH//2, yy))
                screen.blit(surf, surf_rect)

            pygame.display.flip()
            y -= speed * (dt / 1000.0)
            if y + total_h < -20:
                running_intro = False

    # show intro then clear events
    show_intro()
    try:
        pygame.event.clear()
    except Exception:
        pass

    btn1 = Rect(WIDTH//2 - 200, HEIGHT//2 - 80, 400, 60)
    btn2 = Rect(WIDTH//2 - 200, HEIGHT//2 + 20, 400, 60)
    fade_alpha = 255
    hover_progress = [0.0, 0.0]

    while True:
        dt = clock.tick(60)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if btn1.collidepoint(event.pos):
                    return False
                if btn2.collidepoint(event.pos):
                    return True

        # draw background
        if bg_img:
            screen.blit(bg_img, (0,0))
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0,0,0,90))
            screen.blit(overlay, (0,0))
        else:
            screen.fill((245,242,235))

        title = font.render("SCRABBLE (simplifié)", True, (250,250,250) if bg_img else (20,20,20))
        screen.blit(title, title.get_rect(center=(WIDTH//2, HEIGHT//2 - 150)))
        tip = small.render("Choisissez un mode de jeu :", True, (250,250,250) if bg_img else (40,40,40))
        screen.blit(tip, tip.get_rect(center=(WIDTH//2, HEIGHT//2 - 110)))

        for i, (rect, label) in enumerate([(btn1, "Deux joueurs locaux"), (btn2, "Joueur vs Ordinateur")]):
            mpos = pygame.mouse.get_pos()
            hovered = rect.collidepoint(mpos)
            target = 1.0 if hovered else 0.0
            speed_h = min(1.0, dt / 120.0)
            hover_progress[i] += (target - hover_progress[i]) * speed_h
            p = hover_progress[i]
            base_col = (255,255,255)
            hover_col = (245,250,255)
            col = (
                int(base_col[0] + (hover_col[0]-base_col[0]) * p),
                int(base_col[1] + (hover_col[1]-base_col[1]) * p),
                int(base_col[2] + (hover_col[2]-base_col[2]) * p),
            )
            scale = 1.0 + 0.06 * p
            lift = int(-8 * p)
            w = int(rect.width * scale)
            h = int(rect.height * scale)
            new_rect = Rect(0,0,w,h)
            new_rect.center = (rect.centerx, rect.centery + lift)
            if p > 0.01:
                shadow_surf = pygame.Surface((new_rect.width, new_rect.height), pygame.SRCALPHA)
                shadow_alpha = int(90 * p)
                pygame.draw.rect(shadow_surf, (0,0,0, shadow_alpha), shadow_surf.get_rect(), border_radius=12)
                screen.blit(shadow_surf, (new_rect.x, new_rect.y + int(6 * p)))
            pygame.draw.rect(screen, col, new_rect, border_radius=12)
            pygame.draw.rect(screen, (120,100,80), new_rect, 2, border_radius=12)
            txt = small.render(label, True, (20,20,20) if not bg_img else (20,20,20))
            screen.blit(txt, txt.get_rect(center=new_rect.center))

        if fade_alpha > 0:
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.fill((0,0,0))
            overlay.set_alpha(fade_alpha)
            screen.blit(overlay, (0,0))
            fade_alpha = max(0, fade_alpha - 18)

        pygame.display.flip()


if __name__ == '__main__':
    vs_ai = choose_mode_ui()
    Game(vs_ai=vs_ai).run()
