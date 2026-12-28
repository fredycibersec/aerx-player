# Translations · Traducciones

ÆRx Player is written in Spanish; every other language is one `.po` file in
this folder. The app reads the `.po` files directly — no compiling, no
gettext tools needed — and the language selector in *Settings* lists every
file it finds here.

## Add a language

```sh
python3 tools/i18n.py new fr "Français"    # code + name of the language in itself
```

This creates `po/fr.po` with every text to translate. Open it with
[Poedit](https://poedit.net/), any `.po` editor or a plain text editor and
fill in the `msgstr` lines:

```po
msgid "Añadir a favoritos"
msgstr "Ajouter aux favoris"
```

- Keep the `{placeholders}` exactly as they are (you may move them).
- Texts with `msgid_plural` need one `msgstr[n]` per plural form. Check
  the `Plural-Forms` line in the header if your language doesn't use two.
- Put your name in `translator-credits` (one person per line); it is shown
  in *About*.
- A few entries are not sentences:
  - `decimal-separator`: your decimal separator (`.` in English, `,` in
    Spanish), used in playback speeds like «1,5×».
  - `%d/%m/%Y`, `%d/%m %H:%M`, `%H:%M`: date and time formats
    ([strftime codes](https://docs.python.org/3/library/datetime.html#format-codes));
    reorder them for your language (`%m/%d/%Y` in US English).
- Untranslated texts simply appear in Spanish, so a partial file is fine.

Try it without changing your settings:

```sh
AERX_LANGUAGE=fr python3 main.py
```

Then send the file in a pull request.

## When the code changes

Developers: mark new texts with `_('…')` (`ngettext()` for counts,
`.format(name=…)` instead of f-strings), then run

```sh
python3 tools/i18n.py update   # refreshes aerx-player.pot and every .po
python3 tools/i18n.py stats    # what is left in each language
```

`python3 tools/i18n.py check` runs in the tests: it fails if the `.pot` is
out of date or a translation breaks a `{placeholder}`.

---

**Resumen:** cada idioma es un `po/<código>.po`. Para crear uno:
`python3 tools/i18n.py new <código> "<nombre>"`, se traduce con Poedit o un
editor de texto y aparece solo en Ajustes → Idioma. Para probarlo:
`AERX_LANGUAGE=<código> python3 main.py`.
