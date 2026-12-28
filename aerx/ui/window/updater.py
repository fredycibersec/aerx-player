"""Actualizar la instalación .deb desde la propia app.

Descarga y verifica en un hilo (aerx.core.updater), instala con pkexec
(que pide la contraseña de administrador) y ofrece reiniciar. Si la
instalación no es un .deb (código fuente o Flatpak) o falta pkexec, el aviso
sigue abriendo la descarga en el navegador como hasta ahora.
"""

import logging
import shutil
import tempfile
import threading
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from aerx.core import netsafe, update_check, updater
from aerx.i18n import _
from aerx.paths import IS_FLATPAK

log = logging.getLogger('aerx')


class UpdaterMixin:
    def _self_update_available(self) -> bool:
        if self._install_kind is None:
            self._install_kind = updater.install_kind(is_flatpak=IS_FLATPAK)
        return updater.can_self_update(self._install_kind)

    def _offer_update(self, info, title=None):
        """Aviso persistente de versión nueva: «Actualizar» si la app puede
        instalarla sola; si no, «Descargar» abre la release en el navegador."""
        if self._update_toast is not None or self._update_busy:
            return
        toast = Adw.Toast(use_markup=False, title=title or _('Nueva versión disponible: v{version}').format(
            version=info['version']))
        toast.set_timeout(0)
        if self._self_update_available() and info.get('deb_url') and info.get('sums_url'):
            toast.set_button_label(_('Actualizar'))
            toast.connect('button-clicked', lambda _t: self._start_update(info))
        else:
            # En Flatpak no sirve el .deb: se abre la página de la release.
            url = info.get('page_url') if IS_FLATPAK else info.get('download_url')
            if not netsafe.is_trusted_release_url(url, update_check.GITHUB_REPO):
                url = update_check.RELEASES_PAGE_URL
            toast.set_button_label(_('Descargar'))
            toast.connect('button-clicked',
                          lambda _t: Gtk.show_uri(self, url, Gdk.CURRENT_TIME))
        toast.connect('dismissed', lambda _t: setattr(self, '_update_toast', None))
        self._update_toast = toast
        self._toast_overlay.add_toast(toast)

    def _show_update_toast(self, toast):
        # Un solo aviso del actualizador a la vez: Adw los muestra de uno en
        # uno, y uno sin caducidad (p. ej. un error) taparía los siguientes.
        if self._update_progress_toast is not None:
            self._update_progress_toast.dismiss()
        self._update_progress_toast = toast
        self._toast_overlay.add_toast(toast)

    def _update_status(self, title, timeout=0):
        toast = Adw.Toast(use_markup=False, title=title)
        toast.set_timeout(timeout)
        self._show_update_toast(toast)

    def _start_update(self, info):
        if self._update_busy:
            return
        self._update_busy = True
        if self._update_toast is not None:
            self._update_toast.dismiss()
        self._update_status(_('Descargando ÆRx Player v{version}…').format(version=info['version']))
        tmp = Path(tempfile.mkdtemp(prefix='aerx-update-'))
        last = [-1]

        def progress(done, total):
            pct = done * 100 // total if total else -1
            if pct >= 0 and pct // 10 != last[0]:
                last[0] = pct // 10
                GLib.idle_add(self._update_progress_label, info['version'], pct)

        def work():
            try:
                path = updater.download_update(info, tmp, update_check.GITHUB_REPO,
                                               progress=progress)
            except Exception as exc:
                log.warning('Actualización: %s', exc)
                shutil.rmtree(tmp, ignore_errors=True)
                GLib.idle_add(self._update_failed, str(exc), info)
                return
            GLib.idle_add(self._install_update, path, info)

        threading.Thread(target=work, daemon=True).start()

    def _update_progress_label(self, version, pct):
        if self._update_busy and self._update_progress_toast is not None:
            self._update_progress_toast.set_title(
                _('Descargando ÆRx Player v{version}… {percent} %').format(
                    version=version, percent=pct))
        return GLib.SOURCE_REMOVE

    def _install_update(self, path, info):
        self._update_status(_('Instalando la actualización…'))
        try:
            proc = Gio.Subprocess.new(updater.install_command(path),
                                      Gio.SubprocessFlags.STDERR_PIPE)
        except GLib.Error as exc:
            shutil.rmtree(path.parent, ignore_errors=True)
            self._update_failed(exc.message, info)
            return GLib.SOURCE_REMOVE
        proc.communicate_utf8_async(None, None, self._on_install_done, (path, info))
        return GLib.SOURCE_REMOVE

    def _on_install_done(self, proc, result, data):
        path, info = data
        try:
            _ok, _out, err = proc.communicate_utf8_finish(result)
        except GLib.Error as exc:
            err = exc.message
        shutil.rmtree(path.parent, ignore_errors=True)
        status = proc.get_exit_status() if proc.get_if_exited() else -1
        if status == 0:
            self._update_done(info)
        elif status in updater.PKEXEC_CANCELLED:
            # Se vuelve a ofrecer, para poder reintentarlo.
            self._update_busy = False
            if self._update_progress_toast is not None:
                self._update_progress_toast.dismiss()
                self._update_progress_toast = None
            self._offer_update(info, title=_('Actualización cancelada. Puedes reintentarlo'))
        else:
            lines = [ln for ln in (err or '').splitlines() if ln.strip()]
            self._update_failed(lines[-1] if lines else _('apt-get terminó con el código {status}').format(status=status), info)

    def _update_failed(self, message, info):
        self._update_busy = False
        toast = Adw.Toast(use_markup=False, title=_('No se pudo actualizar: {message}').format(message=message))
        toast.set_timeout(0)
        url = info.get('page_url')
        if netsafe.is_trusted_release_url(url, update_check.GITHUB_REPO):
            toast.set_button_label(_('Abrir la descarga'))
            toast.connect('button-clicked',
                          lambda _t: Gtk.show_uri(self, url, Gdk.CURRENT_TIME))
        self._show_update_toast(toast)
        return GLib.SOURCE_REMOVE

    def _update_done(self, info):
        self._update_busy = False
        toast = Adw.Toast(use_markup=False, title=_('ÆRx Player v{version} instalado').format(version=info['version']))
        toast.set_timeout(0)
        toast.set_button_label(_('Reiniciar'))
        toast.connect('button-clicked', lambda _t: self._restart_app())
        self._show_update_toast(toast)

    def _restart_app(self):
        app = self.get_application()
        if app is not None:
            app.restart_requested = True
        # close() pasa por _on_close_request: para la grabación, guarda caché…
        self.close()
        if app is not None:
            app.quit()
