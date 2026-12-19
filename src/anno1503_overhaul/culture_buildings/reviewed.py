"""Exact Culture profiles and language-specific text derived from stock files."""

from hashlib import sha256
from pathlib import Path

from ..filesystem import safe_child
from ..food_world_policy import FOOD_FILES
from . import menu
from .waterfront import GAME_OUTPUTS


_OUTPUTS = {False: {'Anlagen.addon': (206506049, '5ae08727bdb2f238111aad7c274c55326f0c739bd5c2c28dbec47b1f27293c3f'),
         'Anlagen.classic': (193184387, '5c7385ca17b6a977dc2ea9d66578c5eb327c178e927e98f04d5ff53bd02360cf'),
         'Anlagen.dat': (199133261, '1ede348bb0a076f7873136939cbda47692518126f9151a9f6bb2f9ee767860e0'),
         'AnnoGame.dll': GAME_OUTPUTS[False],
         'Languages/Nl/Texte.dat': (67270, '90404281410c56384be697c1cab9dbabbc45e0466acf21d547724645a37fc7cc'),
         'Languages/Nl/ToolGfx/fenster.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'Languages/Nl/ToolGfx/fenster.tex': (14512728,
                                              '029eaae1403033e63d4394627e26247026bfa7ad383b85387a57bcd4b480ed62'),
         'Languages/Texte.dat': (66850, 'b3b5a2b4ee84ae81502af7aaee7526e439b513f03a6334eef3fabcb94babb7e4'),
         'Texte.dat': (67595, '499f2e1b09d51c1dfcab3bdeeeac8531dc5949be1e9885f936744d9a55546248'),
         'ToolGfx/fenster.inc': (5769, '0dac2c41ff242cb4699235300717beb8b24bad28b9a28b13245f29cebeb6d709'),
         'ToolGfx/fenster.tex': (14846009, '66dd8596280c93531a04b733c446569d1efc24bc2d10a4abc66e8cedcb185352'),
         'ToolGfx/fenster8.inc': (5655, '22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb'),
         'ToolGfx/fenster8.tex': (9085460, 'c5c5bf146de95140e1f57f2f6446294e632f0c3fdd753c5e0d05e836dfd757ed'),
         'View.dll': (923136, 'a02d2d92af512b33a0124d76297761e780f764b8103310bb56133d60a89184dc')},
 True: {'Anlagen.addon': (206506049, 'a19a78176be0e7bfc46f714bb099b36db693aca30c7ee19e965d7528614d045e'),
        'Anlagen.classic': (193184387, '57e2cb0a6ea7437dbd4c5204364cadb8877ca3fc5a5826831c769875cc5ba761'),
        'Anlagen.dat': (199133261, '60b35e8e95b01a5dcb3e39ba66bdff705feddddbc90dc21c71fee361d647daae'),
        'AnnoGame.dll': GAME_OUTPUTS[True],
        'Languages/Nl/Texte.dat': (67300, '2fc6f439da191fc4d1f04873f2f471d2e212b4c922955bf7b82a873c6a656e28'),
        'Languages/Nl/ToolGfx/fenster.inc': (5715, '47054703d4ce3c3dbcffb6ca07a06b1defd82206043fbe746fbda6aea7d8fd07'),
        'Languages/Nl/ToolGfx/fenster.tex': (14540148,
                                             '7534e57092c3d6154022052c04ed632046dac83b859adaa68f8f9bb07529b413'),
        'Languages/Texte.dat': (66892, '0ddbf581b785d31c1026cd11ad17d027f504af59ae772330a5b9397c5155e33b'),
        'Texte.dat': (67634, '1d16a82808551248ac79310a6a86ee3331e3d4c8b247bfba51077a6d2f246673'),
        'ToolGfx/fenster.inc': (5829, 'dc898dbbc25a3cf8044308ced43f718b9d6809a2e5123bff61ee0590eaf6d49d'),
        'ToolGfx/fenster.tex': (14873429, '6aa867c8629f822ecb75b34f9cd495e8f36ca1d23579293848353e557869c6ef'),
        'ToolGfx/fenster8.inc': (5715, '47054703d4ce3c3dbcffb6ca07a06b1defd82206043fbe746fbda6aea7d8fd07'),
        'ToolGfx/fenster8.tex': (9102760, '12f93ab038cf334ad6557e5ebc406aaf555da4eb6c82c187c86e56f00199d6b5'),
        'View.dll': (1014784, '786ed4a07bf9652f893f29613e1673844bb79b4718443995376be1a1749b0f6c')}}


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
