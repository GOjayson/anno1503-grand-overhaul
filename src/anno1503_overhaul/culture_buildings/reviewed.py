"""Exact Culture profiles and language-specific text derived from stock files."""

from hashlib import sha256
from pathlib import Path

from ..filesystem import safe_child
from ..food_world_policy import FOOD_FILES
from . import menu
from .waterfront import GAME_OUTPUTS


_OUTPUTS = {False: {'Anlagen.addon': (206663984, '307ad0b3028d735ac1f9a34df26d97e8168c414aed8678f5e992429fa9df6467'),
         'Anlagen.classic': (193342322, 'fd72fc6b66ee54f7c6253125b382a99c3f4da6471c369aea284011f7b6bb24fc'),
         'Anlagen.dat': (199291196, 'a68867b34fbf7da0836dce6703b2c6c28abb6835770e483b8ea4259143ff628e'),
         'AnnoGame.dll': GAME_OUTPUTS[False],
         'Languages/Nl/Texte.dat': (68314, '8cafaf00453b0daaf4a3ecf61728985c340e6be452c55cca75e09eea9db89cd2'),
         'Languages/Nl/ToolGfx/fenster.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'Languages/Nl/ToolGfx/fenster.tex': (14512728,
                                              '029eaae1403033e63d4394627e26247026bfa7ad383b85387a57bcd4b480ed62'),
         'Languages/Texte.dat': (67970, '4c3b9a3897ff3dbb2207daf493c0ade6b484da2195fb4c5f074e41761bd4cbec'),
         'Texte.dat': (68662, '50f8941614f2cfbaaca7702e4c12112dd390cbb1fa5bf5224c46b2331fbdb099'),
         'ToolGfx/fenster.inc': (5769, '0dac2c41ff242cb4699235300717beb8b24bad28b9a28b13245f29cebeb6d709'),
         'ToolGfx/fenster.tex': (14846009, '66dd8596280c93531a04b733c446569d1efc24bc2d10a4abc66e8cedcb185352'),
         'ToolGfx/fenster8.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'ToolGfx/fenster8.tex': (9085460, 'c5c5bf146de95140e1f57f2f6446294e632f0c3fdd753c5e0d05e836dfd757ed'),
         'View.dll': (926208, '1f8bc342de6aaba2bc88d3e59a5925b515926d97ee162bcfddbb60f85c888367')},
 True: {'Anlagen.addon': (206663984, 'b92821862ca0cf30d00b4208bac86adda712fca2b4ca65902a97a101874e58e3'),
        'Anlagen.classic': (193342322, 'ffe2d453955e30ebb091384354d62e71cec28839045228b17e78a18d9843f1ce'),
        'Anlagen.dat': (199291196, 'a1106db9bbb085e241cee30215c563df90325f425f85e91d7f7d29dbeaa9d295'),
        'AnnoGame.dll': GAME_OUTPUTS[True],
        'Languages/Nl/Texte.dat': (68344, '9fca0f83f2e443fca8749b6117848766b861cf349d39089ab916b6911a680dad'),
        'Languages/Nl/ToolGfx/fenster.inc': (5715, '47054703d4ce3c3dbcffb6ca07a06b1defd82206043fbe746fbda6aea7d8fd07'),
        'Languages/Nl/ToolGfx/fenster.tex': (14540148,
                                             '7534e57092c3d6154022052c04ed632046dac83b859adaa68f8f9bb07529b413'),
        'Languages/Texte.dat': (68012, '21600e5994dc3ade718877b48911d9a47f1faced18d96b1fa224f543a9bd6001'),
        'Texte.dat': (68701, '647fb7454ddbc2fcd51aa99111b12077da7e2b1ed425abae975c9b3381a9986c'),
        'ToolGfx/fenster.inc': (5829, 'dc898dbbc25a3cf8044308ced43f718b9d6809a2e5123bff61ee0590eaf6d49d'),
        'ToolGfx/fenster.tex': (14873429, '6aa867c8629f822ecb75b34f9cd495e8f36ca1d23579293848353e557869c6ef'),
        'ToolGfx/fenster8.inc': (5715, '47054703d4ce3c3dbcffb6ca07a06b1defd82206043fbe746fbda6aea7d8fd07'),
        'ToolGfx/fenster8.tex': (9102760, '12f93ab038cf334ad6557e5ebc406aaf555da4eb6c82c187c86e56f00199d6b5'),
        'View.dll': (1018368, '34019fef0b956bc4a406023f76d811f25f893094a3b88eaff21df7aa4873d336')}}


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
