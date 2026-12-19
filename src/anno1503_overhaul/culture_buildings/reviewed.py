"""Exact Culture profiles and language-specific text derived from stock files."""

from hashlib import sha256
from pathlib import Path

from ..filesystem import safe_child
from ..food_world_policy import FOOD_FILES
from . import menu
from .waterfront import GAME_OUTPUTS


_OUTPUTS = {False: {'Anlagen.addon': (206494787, '4462b3d877ebe0b5090d3ae4f298eca2dd29d5b190fc90a563f62da801bc398c'),
         'Anlagen.classic': (193173125, '74fdaaeebf7c4b7059ca7a0602a025f094d424e43e53bba4aa27bb920646b303'),
         'Anlagen.dat': (199121999, 'd7df757bbdea5aa716e771b4b6dc3fe60bfdb538635bc7e46652d484ad18dca1'),
         'AnnoGame.dll': GAME_OUTPUTS[False],
         'Languages/Nl/Texte.dat': (67083, 'e700dad146fab657232921ca678e489b7cf6135e09ad51552a85105d805f714d'),
         'Languages/Nl/ToolGfx/fenster.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'Languages/Nl/ToolGfx/fenster.tex': (14512728,
                                              '029eaae1403033e63d4394627e26247026bfa7ad383b85387a57bcd4b480ed62'),
         'Languages/Texte.dat': (66650, '4f61ad2d171ddf48595eb4157ec5dde9c7fe911ee0324d34289f1516735cee12'),
         'Texte.dat': (67398, '4d2fee1d88aa0db44f532a2bc83b17929f2c038aecd16a3aef1eededbaa762c3'),
         'ToolGfx/fenster.inc': (5769, '0dac2c41ff242cb4699235300717beb8b24bad28b9a28b13245f29cebeb6d709'),
         'ToolGfx/fenster.tex': (14846009, '66dd8596280c93531a04b733c446569d1efc24bc2d10a4abc66e8cedcb185352'),
         'ToolGfx/fenster8.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'ToolGfx/fenster8.tex': (9085460, 'c5c5bf146de95140e1f57f2f6446294e632f0c3fdd753c5e0d05e836dfd757ed'),
         'View.dll': (923136, '1b9dc2ebccd72a2490f696750c6a12bb41ac68f055482c1e0cf0e7b2cb483988')},
 True: {'Anlagen.addon': (206494787, 'fd4e31d19a10e128145d0d7087e3069c22a35a9de6950bfc9433321b14a5c37f'),
        'Anlagen.classic': (193173125, '5d370e86dd3da8f341d46d367f2b64ec57431fb6171d907649fae4f4cd52d1c1'),
        'Anlagen.dat': (199121999, '59b7c73b91f02f6dfeb54b0fa2177944870992b5dda1b66609638ce12141224e'),
        'AnnoGame.dll': GAME_OUTPUTS[True],
        'Languages/Nl/Texte.dat': (67113, '85f670a7a34c94cffc75a83506f1f1721d4190a4f9d25c5a9ed322b387e59316'),
        'Languages/Nl/ToolGfx/fenster.inc': (5715, '47054703d4ce3c3dbcffb6ca07a06b1defd82206043fbe746fbda6aea7d8fd07'),
        'Languages/Nl/ToolGfx/fenster.tex': (14540148,
                                             '7534e57092c3d6154022052c04ed632046dac83b859adaa68f8f9bb07529b413'),
        'Languages/Texte.dat': (66692, 'c96a67b37d392fb431e065cc931d8265d2ab3d0363aaf48429b9f9e2493ec701'),
        'Texte.dat': (67437, 'e0fd97da78082831dc6423b681e12a37f109bb8da9b3185669886fd5aab69fc6'),
        'ToolGfx/fenster.inc': (5829, 'dc898dbbc25a3cf8044308ced43f718b9d6809a2e5123bff61ee0590eaf6d49d'),
        'ToolGfx/fenster.tex': (14873429, '6aa867c8629f822ecb75b34f9cd495e8f36ca1d23579293848353e557869c6ef'),
        'ToolGfx/fenster8.inc': (5715, '47054703d4ce3c3dbcffb6ca07a06b1defd82206043fbe746fbda6aea7d8fd07'),
        'ToolGfx/fenster8.tex': (9102760, '12f93ab038cf334ad6557e5ebc406aaf555da4eb6c82c187c86e56f00199d6b5'),
        'View.dll': (1014784, '350e48fed4846328ef5a73df6aa5d50858ff27289556282d83c7a04faa540e06')}}


def locale_texts(source: Path, locales: tuple[str, ...], food_overhaul: bool):
    """Derive each additional text input from the player's verified original."""
    from ..vanilla import TEXT_BASELINES, verify_locale_text

    for locale in locales:
        if locale == "Nl":
            continue  # Both Dutch profiles already have exact input and output pins.
        path = Path("Languages", locale, "Texte.dat")
        with safe_child(source, path.as_posix(), exists=True).open("rb") as stream:
            original = stream.read(TEXT_BASELINES[locale][0] + 1)
        verify_locale_text(locale, original)
        effective = original
        if food_overhaul:
            from ..food_locales import localized_food_text
            effective = localized_food_text(locale, original)
        yield path, original, effective


def file_policy(food_overhaul: bool, *, source: Path | None = None) -> dict[str, dict]:
    """Expected journal from unmodified source bytes, never the staged results."""
    outputs = _OUTPUTS[food_overhaul]

    def pinned(name):
        size, digest = outputs[name]
        return dict(before_size=FOOD_FILES[name]['before_size'],
                    before_sha256=FOOD_FILES[name]['before_sha256'],
                    after_size=size, after_sha256=digest, offset=None)

    if source is None:
        return {name: pinned(name) for name in outputs}

    from ..vanilla import installed_locales
    from .culture_menu import _insert_labels, _selector
    from .full_cultures import categories

    locales = installed_locales(source)
    policy = {name: pinned(name) for name in outputs
              if not name.startswith("Languages/Nl/") or "Nl" in locales}
    for path, template in menu.atlas_paths(locales):
        if path != template:
            for suffix in (".inc", ".tex"):
                policy[path.with_suffix(suffix).as_posix()] = pinned(template.with_suffix(suffix).as_posix())
    selector = _selector(categories())
    for path, original, effective in locale_texts(source, locales, food_overhaul):
        after = _insert_labels(effective, path, selector)
        policy[path.as_posix()] = dict(before_size=len(original), before_sha256=sha256(original).hexdigest(),
                                      after_size=len(after), after_sha256=sha256(after).hexdigest(), offset=None)
    return policy
