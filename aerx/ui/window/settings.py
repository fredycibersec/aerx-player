"""Ajustes, aviso de dependencias, actualizaciones y «Acerca de»."""

import logging
import threading

from gi.repository import (
    Gtk, Adw, GLib,
)

from aerx import APP_VERSION, KOFI_URL, i18n
from aerx.i18n import _, ngettext
from aerx.paths import IS_FLATPAK
from aerx.core import metadata as meta_mod
from aerx.core import netsafe, podcasts, update_check
from aerx.storage import save_config
from aerx.ui.common import a11y_label

log = logging.getLogger('aerx')


class SettingsMixin:
    # ── Preferencias ─────────────────────────────────────────────────────────────

    def _build_settings_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_start(24); box.set_margin_end(24)
        box.set_margin_top(20);   box.set_margin_bottom(16)

        title = Gtk.Label(label=_('Ajustes'))
        title.add_css_class('title-1')
        title.set_xalign(0)
        title.set_margin_bottom(20)
        box.append(title)

        theme_lbl = Gtk.Label(label=_('Tema'))
        theme_lbl.add_css_class('heading')
        theme_lbl.set_xalign(0)
        theme_lbl.set_margin_bottom(8)
        box.append(theme_lbl)

        theme_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        theme_box.add_css_class('linked')
        theme_box.set_halign(Gtk.Align.START)
        theme_box.set_margin_bottom(24)

        first_btn = None
        for mode, label_text in (('system', _('Sistema')), ('light', _('Claro')), ('dark', _('Oscuro'))):
            tbtn = Gtk.ToggleButton(label=label_text)
            if first_btn is None:
                first_btn = tbtn
            else:
                tbtn.set_group(first_btn)
            tbtn.set_active(self._theme_mode == mode)
            tbtn.connect('toggled', self._on_theme_mode_toggled, mode)
            theme_box.append(tbtn)
        box.append(theme_box)

        scheme_lbl = Gtk.Label(label=_('Esquema de color'))
        scheme_lbl.add_css_class('heading')
        scheme_lbl.set_xalign(0)
        scheme_lbl.set_margin_bottom(8)
        box.append(scheme_lbl)

        self._scheme_ids = list(self.COLOR_SCHEMES.keys())
        scheme_labels = Gtk.StringList.new([i18n._(self.COLOR_SCHEMES[sid]['label']) for sid in self._scheme_ids])
        scheme_dropdown = Gtk.DropDown(model=scheme_labels)
        scheme_dropdown.set_halign(Gtk.Align.START)
        try:
            scheme_dropdown.set_selected(self._scheme_ids.index(self._color_scheme))
        except ValueError:
            scheme_dropdown.set_selected(0)
        scheme_dropdown.connect('notify::selected', self._on_color_scheme_changed)
        box.append(scheme_dropdown)

        scheme_hint = Gtk.Label(
            label=_('Las paletas de temas de editor/terminal (Dracula, Nord, Catppuccin…) '
                    'tienen un aspecto fijo, independiente del ajuste Tema de arriba.'))
        scheme_hint.add_css_class('dim-label')
        scheme_hint.add_css_class('caption')
        scheme_hint.set_xalign(0)
        scheme_hint.set_wrap(True)
        scheme_hint.set_margin_top(6)
        scheme_hint.set_margin_bottom(24)
        box.append(scheme_hint)

        self._build_language_setting(box)

        general_lbl = Gtk.Label(label=_('General'))
        general_lbl.add_css_class('heading')
        general_lbl.set_xalign(0)
        general_lbl.set_margin_bottom(8)
        box.append(general_lbl)

        self._update_check_btn = Gtk.CheckButton(
            label=_('Buscar actualizaciones al iniciar la aplicación'))
        self._update_check_btn.set_active(self._check_updates_on_startup)
        self._update_check_btn.connect('toggled', self._on_settings_changed)
        box.append(self._update_check_btn)

        self._notif_check_btn = Gtk.CheckButton(label=_('Mostrar notificaciones de escritorio'))
        self._notif_check_btn.set_active(self._desktop_notifications)
        self._notif_check_btn.connect('toggled', self._on_settings_changed)
        box.append(self._notif_check_btn)

        self._record_split_btn = Gtk.CheckButton(
            label=_('Al grabar la radio, guardar cada canción en un archivo'))
        self._record_split_btn.set_tooltip_text(
            _('Solo si la emisora anuncia los títulos. Las grabaciones se '
              'guardan en la carpeta Música, en «ÆRx Grabaciones».'))
        self._record_split_btn.set_active(self._config.get('record_split', True))
        self._record_split_btn.connect('toggled', self._on_settings_changed)
        box.append(self._record_split_btn)

        keys_btn = Gtk.Button(label=_('Ver los atajos de teclado'))
        keys_btn.set_halign(Gtk.Align.START)
        keys_btn.set_margin_top(16)
        keys_btn.set_tooltip_text('Ctrl+?')
        keys_btn.connect('clicked', lambda _b: self._show_shortcuts())
        box.append(keys_btn)

        # Con desplazamiento: si no, cada opción nueva sube el alto mínimo de
        # toda la ventana y Adw acaba recortando la barra de controles.
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        scroll.set_child(box)
        return scroll

    def _build_language_setting(self, box):
        lang_lbl = Gtk.Label(label=_('Idioma'))
        lang_lbl.add_css_class('heading')
        lang_lbl.set_xalign(0)
        lang_lbl.set_margin_bottom(8)
        box.append(lang_lbl)

        # '' = el del sistema. Los demás salen de los po/*.po que haya: un
        # idioma nuevo aparece aquí sin tocar el código.
        self._lang_codes = [''] + [code for code, _name in i18n.available_languages()]
        names = [_('Automático (idioma del sistema)')] + [
            name for _code, name in i18n.available_languages()]
        dropdown = Gtk.DropDown(model=Gtk.StringList.new(names))
        dropdown.set_halign(Gtk.Align.START)
        a11y_label(dropdown, _('Idioma'))
        saved = self._config.get('language') or ''
        dropdown.set_selected(self._lang_codes.index(saved) if saved in self._lang_codes else 0)
        dropdown.connect('notify::selected', self._on_language_changed)
        box.append(dropdown)

        hint = Gtk.Label(label=_('El cambio de idioma se aplica al reiniciar la aplicación.'))
        hint.add_css_class('dim-label')
        hint.add_css_class('caption')
        hint.set_xalign(0)
        hint.set_wrap(True)
        hint.set_margin_top(6)
        hint.set_margin_bottom(24)
        box.append(hint)

    def _on_language_changed(self, dropdown, _pspec):
        code = self._lang_codes[dropdown.get_selected()]
        if code == (self._config.get('language') or ''):
            return
        if code:
            self._config['language'] = code
        else:
            self._config.pop('language', None)
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
        if i18n.resolve_language(code) == i18n.current_language():
            return
        toast = Adw.Toast(use_markup=False, title=_('El nuevo idioma se aplicará al reiniciar'))
        toast.set_button_label(_('Reiniciar'))
        toast.connect('button-clicked', lambda _t: self._restart_app())
        self._toast_overlay.add_toast(toast)

    def _on_settings_changed(self, _btn=None):
        self._check_updates_on_startup = self._update_check_btn.get_active()
        self._desktop_notifications    = self._notif_check_btn.get_active()
        self._config['check_updates_on_startup'] = self._check_updates_on_startup
        self._config['desktop_notifications']    = self._desktop_notifications
        self._config['record_split']             = self._record_split_btn.get_active()
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
    # ── Comprobación de actualizaciones al iniciar ──────────────────────────────

    def _warn_missing_dependencies(self):
        """Avisa de dependencias que faltan en vez de degradar en silencio:
        sin mutagen la lista local se queda sin carátulas ni etiquetas, y
        fue justo lo que pasó al actualizar de Python 3.12 a 3.14 con las
        dependencias instaladas por pip en ~/.local."""
        missing = []
        if not meta_mod.HAS_MUTAGEN:
            missing.append(_('python3-mutagen (etiquetas y carátulas de tus archivos)'))
        if not podcasts.HAS_DEFUSEDXML:
            missing.append(_('python3-defusedxml (lectura segura de feeds de podcasts)'))
        for dep in missing:
            log.warning('Falta la dependencia %s', dep)
        if missing:
            toast = Adw.Toast(use_markup=False, title=_('Faltan dependencias: {packages}').format(
                packages=', '.join(d.split(' ')[0] for d in missing)))
            toast.set_timeout(0)
            toast.set_button_label(_('Detalles'))
            toast.connect('button-clicked', lambda _t: self._show_missing_deps_dialog(missing))
            self._toast_overlay.add_toast(toast)
        return GLib.SOURCE_REMOVE
    def _show_missing_deps_dialog(self, missing: list):
        pkgs = ' '.join(d.split(' ')[0] for d in missing)
        dialog = Adw.MessageDialog(
            transient_for=self, heading=_('Faltan dependencias'),
            body=ngettext(
                'Algunas funciones están desactivadas porque falta este paquete:\n\n{packages}'
                '\n\nInstálalo con:\n{command}',
                'Algunas funciones están desactivadas porque faltan estos paquetes:\n\n{packages}'
                '\n\nInstálalos con:\n{command}', len(missing)).format(
                    packages='• ' + '\n• '.join(missing), command=f'sudo apt install {pkgs}'))
        dialog.add_response('ok', _('Aceptar'))
        dialog.present()
    def _check_updates_silently(self):
        update_check.check_latest(
            APP_VERSION,
            lambda info, err: GLib.idle_add(self._on_startup_update_result, info, err))
        return GLib.SOURCE_REMOVE
    def _on_startup_update_result(self, info, _error):
        if info and info.get('is_newer'):
            self._offer_update(info)
        return GLib.SOURCE_REMOVE
    # ── Acerca de ─────────────────────────────────────────────────────────────

    def _on_about(self, _btn):
        update_check.check_latest(APP_VERSION,
                                   lambda info, err: GLib.idle_add(self._present_about, info, err))
    def _present_about(self, update_info, _update_error):
        _icon_name = 'aerx-player'
        comments = (_('Radio y Audio, sin fronteras.') + '\n'
                    + _('Reproductor de radio online y archivos de audio locales')
                    + '\n\nMade with ❤ by SaruMan')

        if update_info and update_info.get('is_newer'):
            update_label = _('⬇ Descargar la nueva versión v{version}').format(
                version=update_info['version'])
            update_uri = update_info['page_url'] if IS_FLATPAK else update_info['download_url']
            # Con el .deb, además del enlace, el aviso con «Actualizar».
            self._offer_update(update_info)
        elif update_info:
            update_label = _('Buscar actualizaciones (tienes la última versión, v{version})').format(
                version=APP_VERSION)
            update_uri = update_info['page_url']
        else:
            update_label = _('Buscar actualizaciones')
            update_uri = update_check.RELEASES_PAGE_URL
        if not netsafe.is_trusted_release_url(update_uri, update_check.GITHUB_REPO):
            update_uri = update_check.RELEASES_PAGE_URL

        # Convención de gettext: cada .po pone aquí los nombres de quienes lo
        # tradujeron (una persona por línea); sin traducir no se muestra.
        credits = _('translator-credits')
        credits = '' if credits == 'translator-credits' else credits

        if hasattr(Adw, 'AboutDialog'):
            about = Adw.AboutDialog()
            about.set_application_name('ÆRx Player')
            about.set_version(APP_VERSION)
            about.set_developer_name('SaruMan')
            about.set_license_type(Gtk.License.GPL_3_0)
            about.set_comments(comments)
            if credits:
                about.set_translator_credits(credits)
            about.set_application_icon(_icon_name)
            about.add_link(update_label, update_uri)
            about.add_link(_('☕ Apóyame en Ko-fi'), KOFI_URL)
            about.present(self)
        else:
            about = Adw.AboutWindow(transient_for=self)
            about.set_application_name('ÆRx Player')
            about.set_version(APP_VERSION)
            about.set_developer_name('SaruMan')
            about.set_license_type(Gtk.License.GPL_3_0)
            about.set_comments(comments)
            if credits:
                about.set_translator_credits(credits)
            about.set_application_icon(_icon_name)
            about.add_link(update_label, update_uri)
            about.add_link(_('☕ Apóyame en Ko-fi'), KOFI_URL)
            about.present()
        return GLib.SOURCE_REMOVE
