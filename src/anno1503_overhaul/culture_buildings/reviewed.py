"""Exact Culture profiles and language-specific text derived from stock files."""

from hashlib import sha256
from pathlib import Path

from ..filesystem import safe_child
from ..food_world_policy import FOOD_FILES
from . import menu
from .waterfront import GAME_OUTPUTS


_OUTPUTS = {False: {'Anlagen.addon': (206660408, 'd552a5f5663840becf9c7b1ff89e9204be85f4690cfa467af7c57a8a558d5417'),
         'Anlagen.classic': (193338746, 'fddcc4bdcc3df2be2ca0c5b9509e95f51eafac091dbb0d5629b99fb7c1661bb1'),
         'Anlagen.dat': (199287620, '07dbcca59055583382f98c8d6a88205800a83454ec66aabbe05609d7b72d2935'),
         'AnnoGame.dll': GAME_OUTPUTS[False],
         'Languages/Nl/Texte.dat': (68585, '044d83a25b4c5142e1e8506c7f9365927bd0770686fb91cef3dad70a15be5232'),
         'Languages/Nl/ToolGfx/fenster.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'Languages/Nl/ToolGfx/fenster.tex': (14512728,
                                              '029eaae1403033e63d4394627e26247026bfa7ad383b85387a57bcd4b480ed62'),
         'Languages/Texte.dat': (68200, 'e92339f893435601721fb1107b96624f1708c3b8310f33a67306c989fa3c360e'),
         'Texte.dat': (69090, '0e3898091414ca975250174fe563798f77bfa991694a379f1f67d684428d25ab'),
         'ToolGfx/fenster.inc': (5769, '0dac2c41ff242cb4699235300717beb8b24bad28b9a28b13245f29cebeb6d709'),
         'ToolGfx/fenster.tex': (14846009, '66dd8596280c93531a04b733c446569d1efc24bc2d10a4abc66e8cedcb185352'),
         'ToolGfx/fenster8.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'ToolGfx/fenster8.tex': (9085460, 'c5c5bf146de95140e1f57f2f6446294e632f0c3fdd753c5e0d05e836dfd757ed'),
         'View.dll': (926208, '1f8bc342de6aaba2bc88d3e59a5925b515926d97ee162bcfddbb60f85c888367')},
 True: {'Anlagen.addon': (206660408, '097272d2b8945d469fb7d62bb86a44033aef00d272b224a46e8b09faec31f4f2'),
        'Anlagen.classic': (193338746, '94bcefffb0f71f105cb0f50cdb975913960211257ab4788fef148c67f72dea6d'),
        'Anlagen.dat': (199287620, '2cebe1b11afc76be79318423726b6dac9fd708bbb06b84cd1662856a861a16ab'),
        'AnnoGame.dll': GAME_OUTPUTS[True],
        'Languages/Nl/Texte.dat': (68615, '85e5182112e611674caa2ec58ffa6335d6f45f565afe2625cc2a86592685b3f7'),
        'Languages/Nl/ToolGfx/fenster.inc': (5715, '47054703d4ce3c3dbcffb6ca07a06b1defd82206043fbe746fbda6aea7d8fd07'),
        'Languages/Nl/ToolGfx/fenster.tex': (14540148,
                                             '7534e57092c3d6154022052c04ed632046dac83b859adaa68f8f9bb07529b413'),
        'Languages/Texte.dat': (68242, 'bb68b33284c39a7f3d4f00feea84573537b04ac0103a5da3342f668e7ab45072'),
        'Texte.dat': (69129, '8c35a5be5902fa5d735de73d4c6e0b31e9fb9bd397939bbe6d721531824ba2c9'),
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
