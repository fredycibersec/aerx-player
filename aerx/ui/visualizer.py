"""Visualizador de espectro (Cairo) con sus modos de dibujo y el anillo ambiental."""


from gi.repository import (
    Gtk, GLib,
)

from aerx.i18n import _


# ── Spectrum visualizer ────────────────────────────────────────────────────────

class SpectrumVisualizer(Gtk.Overlay):
    """Multi-mode spectrum analyzer — six visual styles, cycle with the arrow button."""

    BANDS         = 40
    DISPLAY_BANDS = 26
    THRESHOLD     = -80.0
    DECAY         = 1.2
    HEIGHT        = 160
    HALO_TICKS    = 72   # marcas del anillo ambiental — denso, a diferencia de DISPLAY_BANDS
    SPECTROGRAM_HISTORY = 320   # nº máx. de columnas (frames) que guarda el spectrogram

    _MODES = ('gauss', 'bars', 'scope', 'classic', 'spectrogram', 'radial', 'mirror', 'vu', 'particles')
    _LABELS = {
        'gauss':       _('Onda suave'),
        'bars':        _('Barras agrupadas'),
        'scope':       _('Osciloscopio'),
        'classic':     _('Barras clásicas'),
        'spectrogram': _('Espectrograma'),
        'radial':      _('Radial'),
        'mirror':      _('Espejo'),
        'vu':          _('Vúmetro'),
        'particles':   _('Partículas'),
    }
    # El botón de ciclo solo recorre estos — 'radial' se retiró porque ahora
    # vive aparte como anillo ambiental fijo alrededor de la carátula (ver
    # ring_geometry más abajo), y mostrarlo también en el panel grande sería
    # redundante.
    CYCLE_MODES = tuple(m for m in _MODES if m != 'radial')

    def __init__(self, bottom_fade: bool = False, initial_mode: str = 'gauss',
                 ring_geometry: tuple[int, int] | None = None):
        super().__init__()
        self._mags   = [self.THRESHOLD] * self.BANDS
        self._peaks  = [self.THRESHOLD] * self.BANDS
        self._spec_history = []   # historial de frames para el modo "spectrogram"
        self._active = False
        self._mode   = self._MODES.index(initial_mode)
        # Si está activo, el dibujo se enmascara con un degradado vertical
        # de alfa (0% arriba → 50% abajo) — usado en el modo mini, donde el
        # espectrograma decorativo debe fundirse hacia arriba en vez de
        # cortar en seco.
        self._bottom_fade = bottom_fade
        # (hole_radius, ring_width): cuando se da, esta instancia se dibuja
        # como el anillo ambiental (_draw_radial_halo) en vez de cualquier
        # modo normal — pensado para rodear la carátula, con un hueco
        # central del radio de esta y un grosor de anillo fijo.
        self._ring_geometry = ring_geometry

        # Estado del modo "particles" (ondas concéntricas + partículas orbitales)
        self._waves          = []   # lista de dicts {'progress': 0..1, 'strength': 0..1}
        self._prev_bass      = 0.0
        self._wave_cooldown  = 0
        self._particle_phase = 0.0

        self._da = Gtk.DrawingArea()
        self._da.set_draw_func(self._draw)
        self.set_child(self._da)

        if ring_geometry:
            size = sum(ring_geometry) * 2
            self._da.set_size_request(size, size)
            self.set_size_request(size, size)
            self.set_hexpand(False)
        else:
            self._da.set_size_request(-1, self.HEIGHT)
            self._da.set_hexpand(True)
            self.set_size_request(-1, self.HEIGHT)
            self.set_hexpand(True)

        btn = Gtk.Button()
        btn.set_icon_name('m3-sync-symbolic')
        btn.add_css_class('circular')
        btn.add_css_class('flat')
        btn.set_halign(Gtk.Align.END)
        btn.set_valign(Gtk.Align.START)
        btn.set_margin_end(6)
        btn.set_margin_top(6)
        btn.set_opacity(0.55)
        btn.set_tooltip_text(self._mode_tip())
        btn.connect('clicked', self._on_cycle)
        self._cycle_btn = btn
        self.add_overlay(btn)
        if ring_geometry:
            # Anillo ambiental: siempre el mismo dibujo, sin selector de modo.
            btn.set_visible(False)

        # Animación (caída de picos, ondas, partículas) sincronizada con el
        # reloj de fotogramas de GTK en vez de un GLib.timeout_add(50) fijo:
        # el tick callback solo corre mientras el widget está mapeado (no
        # gasta nada con la ventana minimizada, en otra página o con el
        # mini-reproductor oculto) y se quita solo en cuanto no queda nada
        # que animar; push() lo vuelve a poner.
        self._tick_id      = None
        self._last_frame_us = None
        self._anim_accum   = 0.0
        # Espectrograma: superficie con las columnas ya pintadas, que se
        # desplaza en vez de redibujar SPECTROGRAM_HISTORY × BANDS
        # rectángulos en cada fotograma.
        self._spec_surface = None
        self._spec_surface_key = None   # (ancho, alto, escala)
        self._spec_new_frames = 0       # frames añadidos desde el último pintado
        self._ensure_ticking()

    def _ensure_ticking(self):
        if self._tick_id is None:
            self._last_frame_us = None
            self._anim_accum    = 0.0
            self._tick_id = self._da.add_tick_callback(self._on_frame)

    def _mode_tip(self) -> str:
        return _('Modo: {mode}').format(mode=self._LABELS[self._MODES[self._mode]])

    def _on_cycle(self, _btn):
        current = self._MODES[self._mode]
        pos = self.CYCLE_MODES.index(current) if current in self.CYCLE_MODES else -1
        next_name = self.CYCLE_MODES[(pos + 1) % len(self.CYCLE_MODES)]
        self._mode = self._MODES.index(next_name)
        self._cycle_btn.set_tooltip_text(self._mode_tip())
        self._da.queue_draw()
        self._ensure_ticking()

    def push(self, magnitudes: list):
        n = min(len(magnitudes), self.BANDS)
        self._active = True
        for i in range(n):
            v = max(self.THRESHOLD, float(magnitudes[i]))
            self._mags[i] = v
            if v > self._peaks[i]:
                self._peaks[i] = v

        if self._cycle_btn.get_visible():
            # Solo instancias donde el modo "spectrogram" es alcanzable
            # (botón de ciclo visible) acumulan historial — el anillo
            # ambiental y el mini-espectrograma tienen el ciclo oculto y su
            # modo fijo, así que guardarlo ahí sería trabajo tirado.
            self._spec_history.append(list(self._mags))
            if len(self._spec_history) > self.SPECTROGRAM_HISTORY:
                del self._spec_history[0]
            self._spec_new_frames += 1

        if self._MODES[self._mode] == 'particles':
            # Detección simple de golpe de graves: subida brusca en las bandas más bajas
            bass = sum(self._norm(self._mags[i]) for i in range(4)) / 4
            if (bass - self._prev_bass > 0.15 and bass > 0.35
                    and self._wave_cooldown <= 0):
                self._waves.append({'progress': 0.0, 'strength': bass})
                self._wave_cooldown = 0.3  # segundos, evita ráfagas de ondas
            self._prev_bass = bass

        if self._da.get_mapped():
            self._da.queue_draw()
        self._ensure_ticking()

    def reset(self):
        self._mags   = [self.THRESHOLD] * self.BANDS
        self._peaks  = [self.THRESHOLD] * self.BANDS
        self._spec_history = []
        self._spec_surface = None
        self._spec_new_frames = 0
        self._active = False
        self._waves  = []
        self._prev_bass     = 0.0
        self._wave_cooldown = 0
        self._da.queue_draw()

    # Paso de animación: ~30 fps como mucho, aunque la pantalla vaya a 60/144 Hz.
    ANIM_STEP = 1 / 30
    # Velocidades por segundo (antes eran por tick de 50 ms).
    DECAY_PER_S       = DECAY * 20    # dB/s de caída de los picos
    PARTICLE_SPEED    = 0.012 * 20    # rad/s de las partículas orbitales
    WAVE_SPEED        = 0.035 * 20    # progreso/s de las ondas

    def _on_frame(self, _widget, clock):
        now = clock.get_frame_time()
        if self._last_frame_us is None:
            self._last_frame_us = now
            return GLib.SOURCE_CONTINUE
        # Tope de 0,25 s: tras volver a mapearse no debe pegar un salto.
        self._anim_accum += min(0.25, (now - self._last_frame_us) / 1e6)
        self._last_frame_us = now
        if self._anim_accum < self.ANIM_STEP:
            return GLib.SOURCE_CONTINUE
        dt, self._anim_accum = self._anim_accum, 0.0

        changed = False
        decay = self.DECAY_PER_S * dt
        for i in range(self.BANDS):
            if self._peaks[i] > self._mags[i]:
                self._peaks[i] = max(self._mags[i], self._peaks[i] - decay)
                changed = True

        if self._MODES[self._mode] == 'particles':
            if self._wave_cooldown > 0:
                self._wave_cooldown -= dt
            if self._active:
                self._particle_phase = ((self._particle_phase + self.PARTICLE_SPEED * dt)
                                        % 6.283185307179586)
                changed = True  # partículas orbitales siguen moviéndose aunque no haya ondas
            if self._waves:
                still_alive = []
                for wave in self._waves:
                    wave['progress'] += self.WAVE_SPEED * dt
                    if wave['progress'] < 1.0:
                        still_alive.append(wave)
                self._waves = still_alive
                changed = True

        if changed:
            self._da.queue_draw()
            return GLib.SOURCE_CONTINUE
        # Nada que animar (pausa, silencio, fin de pista): se suelta el reloj
        # de fotogramas hasta el próximo push().
        self._tick_id = None
        return GLib.SOURCE_REMOVE

    def _norm(self, db: float) -> float:
        return max(0.0, min(1.0, (db - self.THRESHOLD) / -self.THRESHOLD))

    def _amp_color(self, t: float, alpha: float = 1.0):
        """t=0 (low) → green, t=0.5 → yellow, t=1 (high) → red."""
        if t < 0.5:
            s = t / 0.5
            r, g, b = s * 0.95, 0.88, 0.0
        else:
            s = (t - 0.5) / 0.5
            r, g, b = 0.95, 0.88 - s * 0.83, 0.0
        return (r, g, b, alpha)

    def _amp_grad(self, alpha, height, _cairo):
        """Gradiente vertical: y=0 (pico) → rojo, y=height (base) → verde."""
        pat = _cairo.LinearGradient(0, 0, 0, height)
        pat.add_color_stop_rgba(0.00, 0.95, 0.05, 0.0,  alpha)
        pat.add_color_stop_rgba(0.30, 1.00, 0.50, 0.0,  alpha)
        pat.add_color_stop_rgba(0.58, 0.92, 0.88, 0.0,  alpha)
        pat.add_color_stop_rgba(1.00, 0.05, 0.88, 0.05, alpha)
        return pat

    def _build_curve(self, pts, cr):
        if len(pts) < 2:
            return
        cr.move_to(*pts[0])
        for i in range(1, len(pts) - 1):
            mx = (pts[i][0] + pts[i + 1][0]) / 2
            my = (pts[i][1] + pts[i + 1][1]) / 2
            cr.curve_to(pts[i][0], pts[i][1], pts[i][0], pts[i][1], mx, my)
        cr.line_to(*pts[-1])

    def _rounded_bar(self, cr, x, y, w, h, r):
        import math
        r = min(r, w / 2, h / 2)
        if r < 0.5:
            cr.new_path()
            cr.rectangle(x, y, w, h)
            return
        cr.new_path()
        cr.move_to(x, y + h)
        cr.line_to(x, y + r)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.arc(x + w - r, y + r, r, 3 * math.pi / 2, 0)
        cr.line_to(x + w, y + h)
        cr.close_path()

    def _draw(self, _area, cr, width, height):
        import cairo as _cairo
        cr.set_operator(1)
        if not self._active:
            return
        if self._ring_geometry:
            self._draw_radial_halo(cr, width, height, _cairo)
            return
        if self._bottom_fade:
            cr.push_group()

        mode = self._MODES[self._mode]
        if   mode == 'gauss':   self._draw_gauss(cr, width, height, _cairo)
        elif mode == 'bars':    self._draw_bars(cr, width, height, _cairo)
        elif mode == 'scope':   self._draw_scope(cr, width, height, _cairo)
        elif mode == 'classic': self._draw_classic(cr, width, height, _cairo)
        elif mode == 'spectrogram': self._draw_spectrogram(cr, width, height, _cairo)
        elif mode == 'radial':  self._draw_radial(cr, width, height, _cairo)
        elif mode == 'mirror':  self._draw_mirror(cr, width, height, _cairo)
        elif mode == 'vu':        self._draw_vu(cr, width, height, _cairo)
        elif mode == 'particles': self._draw_particles(cr, width, height, _cairo)

        if self._bottom_fade:
            # Enmascara todo el dibujo con un degradado vertical de alfa:
            # 0% arriba (se funde con lo que haya detrás) → 50% abajo.
            cr.pop_group_to_source()
            cr.set_operator(_cairo.OPERATOR_OVER)
            grad = _cairo.LinearGradient(0, 0, 0, height)
            grad.add_color_stop_rgba(0.0, 0, 0, 0, 0.0)
            grad.add_color_stop_rgba(1.0, 0, 0, 0, 0.5)
            cr.mask(grad)

    # ── Modo 0: Gauss — campana suave simétrica ─────────────────────────────────

    def _draw_gauss(self, cr, width, height, _cairo):
        D = self.DISPLAY_BANDS
        mirror = list(range(D - 1, -1, -1)) + list(range(1, D))
        n      = len(mirror)
        draw_w = width * 0.88
        x_off  = (width - draw_w) / 2
        bw     = draw_w / n

        pts = []
        for i, bi in enumerate(mirror):
            norm = self._norm(self._mags[bi])
            pts.append((x_off + (i + 0.5) * bw, height - norm * (height - 4)))

        # Gradiente vertical: azul en base (baja energía) → rojo en pico (alta energía)
        cr.save()
        self._build_curve(pts, cr)
        cr.line_to(pts[-1][0], height)
        cr.line_to(pts[0][0],  height)
        cr.close_path()
        cr.set_source(self._amp_grad(0.22, height, _cairo))
        cr.fill()
        cr.restore()

        cr.save()
        self._build_curve(pts, cr)
        cr.set_source(self._amp_grad(0.14, height, _cairo))
        cr.set_line_width(14)
        cr.stroke()
        cr.restore()

        cr.save()
        self._build_curve(pts, cr)
        cr.set_source(self._amp_grad(0.92, height, _cairo))
        cr.set_line_width(2.0)
        cr.stroke()
        cr.restore()

        cr.save()
        self._build_curve(pts, cr)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.25)
        cr.set_line_width(0.8)
        cr.stroke()
        cr.restore()

        for i, bi in enumerate(mirror):
            norm = self._norm(self._peaks[bi])
            if norm < 0.03:
                continue
            rv, gv, bv, _ = self._amp_color(norm)
            x = x_off + (i + 0.5) * bw
            y = height - norm * (height - 4)
            cr.set_source_rgba(rv, gv, bv, 0.90)
            cr.rectangle(x - bw * 0.28, y - 1.5, bw * 0.56, 2.5)
            cr.fill()

    # ── Modo 1: Bars — barras anchas agrupadas ──────────────────────────────────

    def _draw_bars(self, cr, width, height, _cairo):
        D = self.DISPLAY_BANDS
        N = 10
        groups = []
        for g in range(N):
            lo = int(g * D / N)
            hi = max(int((g + 1) * D / N), lo + 1)
            avg  = sum(self._mags[lo:hi]) / (hi - lo)
            peak = max(self._peaks[lo:hi])
            groups.append((avg, peak))

        gap   = 5
        bar_w = (width - gap * (N + 1)) / N

        # Gradiente global vertical: se aplica a todas las barras (baja energía=azul, alta=rojo)
        ag = self._amp_grad(0.92, height, _cairo)

        for g, (avg_db, peak_db) in enumerate(groups):
            norm   = self._norm(avg_db)
            norm_p = self._norm(peak_db)

            x     = gap + g * (bar_w + gap)
            bar_h = norm * (height - 8)
            y     = height - bar_h

            if bar_h < 2:
                continue

            cr.save()
            self._rounded_bar(cr, x, y, bar_w, bar_h, 5)
            cr.set_source(ag)
            cr.fill()
            cr.restore()

            if norm_p > 0.04:
                py   = height - norm_p * (height - 8)
                rv, gv, bv, _ = self._amp_color(norm_p)
                cr.set_source_rgba(rv, gv, bv, 0.95)
                cr.rectangle(x, py - 2.5, bar_w, 3.5)
                cr.fill()

    # ── Modo 2: Scope — osciloscopio ────────────────────────────────────────────

    def _draw_scope(self, cr, width, height, _cairo):
        D  = self.DISPLAY_BANDS
        cy = height / 2

        import math as _math
        pts = [(0.0, cy)]
        for i in range(D):
            norm = self._norm(self._mags[i])
            x    = width * (i + 1) / (D + 1)
            # Onda suave con periodo de ~8 bandas — simula analizador de voz
            sign = _math.sin(_math.pi * i / 4.0)
            pts.append((x, cy + sign * norm * (height * 0.44)))
        pts.append((float(width), cy))

        # Línea de referencia central
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.07)
        cr.set_line_width(0.6)
        cr.move_to(0, cy)
        cr.line_to(width, cy)
        cr.stroke()

        # Gradiente vertical simétrico: verde en centro (reposo) → rojo en extremos (alta energía)
        line_grad = _cairo.LinearGradient(0, 0, 0, height)
        line_grad.add_color_stop_rgba(0.00, 0.95, 0.05, 0.0,  0.9)
        line_grad.add_color_stop_rgba(0.28, 1.00, 0.50, 0.0,  0.9)
        line_grad.add_color_stop_rgba(0.50, 0.05, 0.90, 0.05, 0.9)
        line_grad.add_color_stop_rgba(0.72, 1.00, 0.50, 0.0,  0.9)
        line_grad.add_color_stop_rgba(1.00, 0.95, 0.05, 0.0,  0.9)

        # Halo exterior
        cr.save()
        self._build_curve(pts, cr)
        glow = _cairo.LinearGradient(0, 0, 0, height)
        glow.add_color_stop_rgba(0.00, 0.95, 0.05, 0.0, 0.10)
        glow.add_color_stop_rgba(0.50, 0.05, 0.88, 0.05, 0.10)
        glow.add_color_stop_rgba(1.00, 0.95, 0.05, 0.0, 0.10)
        cr.set_source(glow)
        cr.set_line_width(12)
        cr.stroke()
        cr.restore()

        cr.save()
        self._build_curve(pts, cr)
        cr.set_source(line_grad)
        cr.set_line_width(2.0)
        cr.stroke()
        cr.restore()

        cr.save()
        self._build_curve(pts, cr)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.38)
        cr.set_line_width(0.6)
        cr.stroke()
        cr.restore()

    # ── Modo 3: Classic — barras finas individuales ─────────────────────────────

    def _draw_classic(self, cr, width, height, _cairo):
        D     = self.DISPLAY_BANDS
        gap   = 2
        bar_w = (width - gap * (D + 1)) / D

        # Gradiente global vertical aplicado a todas las barras
        ag = self._amp_grad(0.92, height, _cairo)

        for i in range(D):
            norm   = self._norm(self._mags[i])
            norm_p = self._norm(self._peaks[i])

            x     = gap + i * (bar_w + gap)
            bar_h = norm * (height - 4)
            y     = height - bar_h

            if bar_h < 1.5:
                continue

            cr.set_source(ag)
            cr.rectangle(x, y, bar_w, bar_h)
            cr.fill()

            cr.set_source_rgba(1.0, 1.0, 1.0, 0.22)
            cr.rectangle(x, y, bar_w, min(2.5, bar_h))
            cr.fill()

            if norm_p > 0.03:
                py = height - norm_p * (height - 4) - 2
                rv, gv, bv, _ = self._amp_color(norm_p)
                cr.set_source_rgba(rv, gv, bv, 0.95)
                cr.rectangle(x, py, bar_w, 2.5)
                cr.fill()

    # ── Modo: Spectrogram — cascada frecuencia (Y) / tiempo (X) ─────────────────

    def _draw_spectrogram(self, cr, width, height, _cairo):
        # Fondo oscuro: el estándar de un spectrogram "profesional" — las
        # bandas silenciosas se funden con él (alpha = amplitud, sin suelo
        # mínimo, a diferencia del anillo ambiental).
        cr.set_source_rgba(0.02, 0.02, 0.05, 0.92)
        cr.rectangle(0, 0, width, height)
        cr.fill()

        # Las columnas se pintan en una superficie propia que se reutiliza
        # entre fotogramas: cada frame nuevo solo desplaza lo ya pintado
        # col_w píxeles a la izquierda y añade sus columnas a la derecha.
        # Antes se rehacían hasta ~320×40 rectángulos en Python cada vez.
        col_w = self.SPECTROGRAM_COL_W
        scale = self._da.get_scale_factor()
        key   = (width, height, scale)
        n_new = self._spec_new_frames
        self._spec_new_frames = 0

        rebuild = (self._spec_surface is None or self._spec_surface_key != key
                   or n_new * col_w >= width)
        if rebuild:
            surf = self._new_spec_surface(width, height, scale, _cairo)
            n_cols = max(1, min(len(self._spec_history), int(width / col_w) + 1))
            self._paint_spec_columns(_cairo.Context(surf), self._spec_history[-n_cols:],
                                     width, height)
        elif n_new:
            surf = self._new_spec_surface(width, height, scale, _cairo)
            sc = _cairo.Context(surf)
            sc.set_source_surface(self._spec_surface, -n_new * col_w, 0)
            sc.paint()
            self._paint_spec_columns(sc, self._spec_history[-n_new:], width, height)
        else:
            surf = self._spec_surface
        self._spec_surface     = surf
        self._spec_surface_key = key

        cr.set_source_surface(surf, 0, 0)
        cr.paint()

    SPECTROGRAM_COL_W = 3

    @staticmethod
    def _new_spec_surface(width, height, scale, _cairo):
        surf = _cairo.ImageSurface(_cairo.FORMAT_ARGB32,
                                   max(1, int(width * scale)), max(1, int(height * scale)))
        surf.set_device_scale(scale, scale)
        return surf

    def _paint_spec_columns(self, cr, frames, width, height):
        """Pinta `frames` como las últimas columnas (las más a la derecha)."""
        col_w = self.SPECTROGRAM_COL_W
        row_h = height / self.BANDS
        x = width - len(frames) * col_w
        for frame in frames:
            for band in range(self.BANDS):
                norm = self._norm(frame[band])
                if norm >= 0.03:
                    r, g, b, _a = self._amp_color(norm)
                    cr.set_source_rgba(r, g, b, min(1.0, norm))
                    y = height - (band + 1) * row_h
                    # Ancho exacto: x es entero (ancho del widget y col_w
                    # enteros), así que no hay costuras que tapar en
                    # horizontal, y una rebaba hacia la columna siguiente
                    # se perdería al desplazar la superficie.
                    cr.rectangle(x, y - 0.5, col_w, row_h + 0.6)
                    cr.fill()
            x += col_w

    # ── Anillo ambiental (alrededor de la carátula) ─────────────────────────────
    # A diferencia del modo Radial normal: monocromo (blanco, sin la escala
    # verde→amarillo→rojo), sin relleno ni contorno — solo marcas radiales
    # finas y numerosas (HALO_TICKS), más densas que DISPLAY_BANDS.

    def _draw_radial_halo(self, cr, width, height, _cairo):
        import math
        cx, cy = width / 2, height / 2
        r_min, ring_width = self._ring_geometry
        D    = self.HALO_TICKS
        step = 2 * math.pi / D

        for i in range(D):
            band = int(i * self.BANDS / D) % self.BANDS
            norm = self._norm(self._mags[band]) ** 0.6
            length = ring_width * (0.16 + norm * 0.84)
            alpha  = 0.32 + norm * 0.63
            angle  = -math.pi / 2 + i * step
            x_in   = cx + r_min * math.cos(angle)
            y_in   = cy + r_min * math.sin(angle)
            x_out  = cx + (r_min + length) * math.cos(angle)
            y_out  = cy + (r_min + length) * math.sin(angle)

            cr.set_source_rgba(1.0, 1.0, 1.0, alpha)
            cr.set_line_width(1.2)
            cr.set_line_cap(_cairo.LineCap.ROUND)
            cr.move_to(x_in, y_in)
            cr.line_to(x_out, y_out)
            cr.stroke()

    # ── Modo 4: Radial — circular ────────────────────────────────────────────────

    def _draw_radial(self, cr, width, height, _cairo):
        import math
        D     = self.DISPLAY_BANDS
        cx    = width  / 2
        cy    = height / 2
        # Usar el espacio disponible completo (limitado por el lado más corto)
        r_max = min(width / 2, height / 2) * 0.92
        r_min = r_max * 0.18

        step  = 2 * math.pi / D
        outer = []
        for i in range(D):
            norm = self._norm(self._mags[i])
            # Curva de potencia: señales típicas (0.3-0.6) se ven grandes visualmente
            norm_v = norm ** 0.55
            r     = r_min + norm_v * (r_max - r_min)
            angle = -math.pi / 2 + i * step
            outer.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))

        # Polígono relleno con gradiente radial verde→rojo
        fill_grad = _cairo.RadialGradient(cx, cy, r_min * 0.5, cx, cy, r_max)
        fill_grad.add_color_stop_rgba(0.0,  0.05, 0.88, 0.05, 0.40)
        fill_grad.add_color_stop_rgba(0.50, 0.92, 0.88, 0.0,  0.25)
        fill_grad.add_color_stop_rgba(1.0,  0.95, 0.05, 0.0,  0.15)

        cr.save()
        cr.move_to(*outer[0])
        for pt in outer[1:]:
            cr.line_to(*pt)
        cr.close_path()
        cr.set_source(fill_grad)
        cr.fill()
        cr.restore()

        # Rayos coloreados por amplitud
        for i in range(D):
            norm  = self._norm(self._mags[i])
            norm_v = norm ** 0.55
            r     = r_min + norm_v * (r_max - r_min)
            angle = -math.pi / 2 + i * step
            rv, gv, bv, _ = self._amp_color(norm_v)
            x_out = cx + r      * math.cos(angle)
            y_out = cy + r      * math.sin(angle)
            x_in  = cx + r_min  * math.cos(angle)
            y_in  = cy + r_min  * math.sin(angle)

            cr.set_source_rgba(rv, gv, bv, 0.80)
            cr.set_line_width(1.6)
            cr.move_to(x_in, y_in)
            cr.line_to(x_out, y_out)
            cr.stroke()

            if norm_v > 0.15:
                cr.set_source_rgba(rv, gv, bv, 0.95)
                cr.arc(x_out, y_out, 2.5, 0, 2 * math.pi)
                cr.fill()

        # Contorno del polígono
        cr.save()
        cr.move_to(*outer[0])
        for pt in outer[1:]:
            cr.line_to(*pt)
        cr.close_path()
        out_grad = _cairo.RadialGradient(cx, cy, r_min, cx, cy, r_max)
        out_grad.add_color_stop_rgba(0.0,  0.05, 0.88, 0.05, 0.85)
        out_grad.add_color_stop_rgba(0.55, 0.95, 0.88, 0.0,  0.85)
        out_grad.add_color_stop_rgba(1.0,  0.95, 0.05, 0.0,  0.85)
        cr.set_source(out_grad)
        cr.set_line_width(1.5)
        cr.stroke()
        cr.restore()

        # Círculo central
        cr.set_source_rgba(0.05, 0.88, 0.05, 0.22)
        cr.arc(cx, cy, r_min, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(0.05, 0.88, 0.05, 0.60)
        cr.arc(cx, cy, r_min, 0, 2 * math.pi)
        cr.set_line_width(1.0)
        cr.stroke()

    # ── Modo 5: Mirror — espejo vertical ────────────────────────────────────────

    def _draw_mirror(self, cr, width, height, _cairo):
        D     = self.DISPLAY_BANDS
        gap   = 2
        bar_w = (width - gap * (D + 1)) / D
        cy    = height / 2

        for i in range(D):
            norm = self._norm(self._mags[i])

            x      = gap + i * (bar_w + gap)
            half_h = norm * (cy - 2)

            if half_h < 1.0:
                continue

            # Gradiente: verde en centro (reposo) → amarillo → rojo en punta (alta energía)
            rv, gv, bv, _ = self._amp_color(norm)

            # Barra superior (centro → arriba)
            pat_up = _cairo.LinearGradient(0, cy, 0, cy - half_h)
            pat_up.add_color_stop_rgba(0.0, 0.05, 0.88, 0.05, 0.55)
            pat_up.add_color_stop_rgba(0.5, 0.92, 0.88, 0.0,  0.78)
            pat_up.add_color_stop_rgba(1.0, rv,   gv,   bv,   0.95)
            cr.set_source(pat_up)
            cr.rectangle(x, cy - half_h, bar_w, half_h)
            cr.fill()

            # Barra inferior (centro → abajo): espejo idéntico
            pat_dn = _cairo.LinearGradient(0, cy, 0, cy + half_h)
            pat_dn.add_color_stop_rgba(0.0, 0.05, 0.88, 0.05, 0.55)
            pat_dn.add_color_stop_rgba(0.5, 0.92, 0.88, 0.0,  0.78)
            pat_dn.add_color_stop_rgba(1.0, rv,   gv,   bv,   0.90)
            cr.set_source(pat_dn)
            cr.rectangle(x, cy, bar_w, half_h)
            cr.fill()

            # Brillo en los extremos
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.22)
            cr.rectangle(x, cy - half_h, bar_w, min(2.0, half_h))
            cr.fill()
            cr.rectangle(x, cy + half_h - min(2.0, half_h), bar_w, min(2.0, half_h))
            cr.fill()

        # Línea divisoria central
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.10)
        cr.set_line_width(1.0)
        cr.move_to(0, cy)
        cr.line_to(width, cy)
        cr.stroke()

    # ── Modo 6: VU — vúmetro de doble canal (graves/agudos) con escala LED ─────

    def _draw_vu(self, cr, width, height, _cairo):
        D    = self.DISPLAY_BANDS
        half = D // 2
        low_norm  = sum(self._norm(self._mags[i])  for i in range(half))     / half
        high_norm = sum(self._norm(self._mags[i])  for i in range(half, D))  / (D - half)
        low_peak  = sum(self._norm(self._peaks[i]) for i in range(half))     / half
        high_peak = sum(self._norm(self._peaks[i]) for i in range(half, D))  / (D - half)

        SEGMENTS  = 22
        GAP_FRAC  = 0.24
        # Reservar espacio arriba-derecha para el botón de cambio de modo
        reserved_right = min(40, width * 0.15)
        usable_w  = max(width - reserved_right, width * 0.6)
        bar_gap   = usable_w * 0.10
        bar_w     = (usable_w - bar_gap * 3) / 2
        margin_v  = 6
        seg_h     = (height - margin_v * 2) / SEGMENTS
        led_r     = min(1.5, bar_w * 0.12)

        def draw_channel(x, norm, peak):
            lit = int(norm * SEGMENTS + 0.5)
            for s in range(SEGMENTS):
                t  = s / (SEGMENTS - 1)
                y  = height - margin_v - (s + 1) * seg_h
                on = s < lit
                rv, gv, bv, _ = self._amp_color(t)
                cr.set_source_rgba(rv, gv, bv, 0.95 if on else 0.14)
                self._rounded_bar(cr, x, y + seg_h * GAP_FRAC / 2,
                                   bar_w, seg_h * (1 - GAP_FRAC), led_r)
                cr.fill()

            peak_seg = int(peak * SEGMENTS)
            if peak_seg > 0:
                py = height - margin_v - peak_seg * seg_h
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.85)
                cr.rectangle(x, py - 2, bar_w, 2)
                cr.fill()

        draw_channel(bar_gap, low_norm, low_peak)
        draw_channel(bar_gap * 2 + bar_w, high_norm, high_peak)

    # ── Modo 7: Partículas — ondas concéntricas + partículas orbitales ─────────

    def _draw_particles(self, cr, width, height, _cairo):
        import math
        cx, cy = width / 2, height / 2
        r_max  = min(width, height) * 0.46
        D      = self.DISPLAY_BANDS

        overall = sum(self._norm(m) for m in self._mags[:D]) / D

        # Halo de fondo pulsante según energía general
        glow = _cairo.RadialGradient(cx, cy, 0, cx, cy, r_max * 0.9)
        glow.add_color_stop_rgba(0.0, 0.15, 0.55, 0.95, 0.20 * overall)
        glow.add_color_stop_rgba(1.0, 0.15, 0.55, 0.95, 0.0)
        cr.set_source(glow)
        cr.arc(cx, cy, r_max * 0.9, 0, 2 * math.pi)
        cr.fill()

        # Ondas concéntricas nacidas en golpes de graves — mezcladas con blanco
        # para que se distingan del racimo de partículas en vez de fundirse con él
        for wave in self._waves:
            progress = wave['progress']
            r     = progress * r_max
            alpha = (1.0 - progress) ** 0.6
            rv, gv, bv, _ = self._amp_color(min(1.0, wave['strength']))
            rv, gv, bv = (rv + 1.0) / 2, (gv + 1.0) / 2, (bv + 1.0) / 2
            cr.set_source_rgba(rv, gv, bv, alpha)
            cr.set_line_width(3.0 * (1.0 - progress) + 1.0)
            cr.arc(cx, cy, max(1.0, r), 0, 2 * math.pi)
            cr.stroke()

        # Partículas orbitales — una por banda, tamaño/brillo según su amplitud
        for i in range(D):
            norm  = self._norm(self._mags[i])
            angle = self._particle_phase + i * (2 * math.pi / D)
            r     = r_max * 0.25 + norm * r_max * 0.65
            x     = cx + r * math.cos(angle)
            y     = cy + r * math.sin(angle)
            rv, gv, bv, _ = self._amp_color(norm)
            size = 1.5 + norm * 4.5
            cr.set_source_rgba(rv, gv, bv, 0.55 + norm * 0.4)
            cr.arc(x, y, size, 0, 2 * math.pi)
            cr.fill()

        # Núcleo central pulsante
        core_r = r_max * 0.12 * (0.8 + overall * 0.6)
        core_grad = _cairo.RadialGradient(cx, cy, 0, cx, cy, max(1.0, core_r))
        core_grad.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.9)
        core_grad.add_color_stop_rgba(1.0, 0.2, 0.8, 0.6, 0.0)
        cr.set_source(core_grad)
        cr.arc(cx, cy, max(1.0, core_r), 0, 2 * math.pi)
        cr.fill()
