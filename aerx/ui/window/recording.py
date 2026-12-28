"""Grabación de la emisora en curso (solo en modo radio).

La grabación va ligada a lo que suena: se detiene al parar la radio, al
cambiar de emisora o de modo y al cerrar la ventana. Los archivos van a
<Música>/ÆRx Grabaciones/<emisora>/.
"""

from pathlib import Path

from gi.repository import Gtk, Gdk, GLib, Adw

from aerx.core.recorder import StreamRecorder
from aerx.formatting import fmt_time
from aerx.i18n import _, ngettext

RECORDINGS_FOLDER = 'ÆRx Grabaciones'


def _fmt_secs(seconds: float) -> str:
    return fmt_time(int(seconds) * 1_000_000_000)


def recordings_dir() -> Path:
    music = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_MUSIC)
    return Path(music or Path.home() / 'Music') / RECORDINGS_FOLDER


class RecordingMixin:
    def _build_record_button(self) -> Gtk.Widget:
        btn = Gtk.Button()
        btn.add_css_class('flat')
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._record_icon = Gtk.Image.new_from_icon_name('m3-record-symbolic')
        box.append(self._record_icon)
        self._record_label = Gtk.Label()
        self._record_label.add_css_class('numeric')
        self._record_label.set_visible(False)
        box.append(self._record_label)
        btn.set_child(box)
        btn.connect('clicked', self._on_record_clicked)
        btn.set_visible(False)
        self._record_btn = btn
        self._sync_record_widgets()
        return btn

    def _sync_record_widgets(self):
        rec = self._recorder
        active = rec is not None
        if active:
            label = _fmt_secs(rec.elapsed)
            title = rec.current_title
            tip = (_('Detener la grabación\nGrabando: {title}').format(title=title) if title
                   else _('Detener la grabación'))
            self._record_label.set_text(label)
            self._record_btn.update_property(
                [Gtk.AccessibleProperty.LABEL], [_('Detener la grabación ({time})').format(time=label)])
            self._record_btn.add_css_class('error')
        else:
            tip = _('Grabar la emisora')
            self._record_btn.update_property([Gtk.AccessibleProperty.LABEL], [tip])
            self._record_btn.remove_css_class('error')
        self._record_label.set_visible(active)
        self._record_btn.set_tooltip_text(tip)

    def _on_record_clicked(self, _btn):
        if self._recorder is not None:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self):
        station = self._current_station
        if not (self._is_radio and self._radio_live and station):
            self._toast_overlay.add_toast(
                Adw.Toast(use_markup=False, title=_('Pon una emisora para poder grabarla')))
            return
        try:
            rec = StreamRecorder(station.get('url', ''), recordings_dir(),
                                 station.get('name', ''), self._on_recorder_event,
                                 split=self._config.get('record_split', True))
        except ValueError as e:
            self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=_('No se puede grabar: {error}').format(error=e)))
            return
        self._recorder = rec
        rec.start()
        self._record_tick_id = GLib.timeout_add_seconds(1, self._on_record_tick)
        self._sync_record_widgets()

    def _stop_recording(self, wait: float = 0):
        """Pide parar; el aviso con los archivos llega con el evento 'stopped'.
        `wait`: segundos a esperar a que se cierre el archivo (al salir)."""
        rec = self._recorder
        if rec is None:
            return
        self._recorder = None
        rec.stop(wait)
        if self._record_tick_id:
            GLib.source_remove(self._record_tick_id)
            self._record_tick_id = None
        self._sync_record_widgets()

    def _on_record_tick(self):
        if self._recorder is None:
            self._record_tick_id = None
            return GLib.SOURCE_REMOVE
        self._sync_record_widgets()
        return GLib.SOURCE_CONTINUE

    def _on_recorder_event(self, kind: str, info: dict):
        GLib.idle_add(self._handle_recorder_event, kind, info)

    def _handle_recorder_event(self, kind, info):
        if kind == 'error':
            self._toast_overlay.add_toast(
                Adw.Toast(use_markup=False, title=_('Grabación detenida: {message}').format(
                    message=info['message'])))
            self._stop_recording()
        elif kind == 'stopped':
            files = info['files']
            if files:
                n = len(files)
                toast = Adw.Toast(use_markup=False,
                    title=ngettext('Grabación guardada ({n} archivo, {duration})',
                                   'Grabación guardada ({n} archivos, {duration})', n).format(
                        n=n, duration=_fmt_secs(info['seconds'])))
                toast.set_button_label(_('Abrir carpeta'))
                folder = files[-1].parent
                toast.connect('button-clicked', lambda _t: self._open_folder(folder))
                self._toast_overlay.add_toast(toast)
        elif kind == 'track':
            self._sync_record_widgets()
        return GLib.SOURCE_REMOVE

    def _open_folder(self, folder: Path):
        Gtk.show_uri(self, folder.as_uri(), Gdk.CURRENT_TIME)
