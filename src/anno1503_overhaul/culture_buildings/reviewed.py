"""Exact Culture profiles and language-specific text derived from stock files."""

from hashlib import sha256
from pathlib import Path

from ..filesystem import safe_child
from ..food_world_policy import FOOD_FILES
from . import menu
from .waterfront import GAME_OUTPUTS


_OUTPUTS = {False: {'Anlagen.addon': (206835201, 'a096b659484d67e6e9cf2666aeab725d349c54ab45ed62c3ac639d0cb2f1b5a8'),
         'Anlagen.classic': (193513523, '90be696f801474a2c1b69761f38d8846777aeb6990f8f66ece1839ce40263725'),
         'Anlagen.dat': (199462413, '0cc02d504281723ce90d8de60b7e08630e3b0c3a00e202fba989e2ada717f63b'),
         'AnnoGame.dll': GAME_OUTPUTS[False],
         'Languages/Nl/Texte.dat': (80922, '4ceff6b31990a6a612b7d9172cc23eb07d6eaba5f431a62c1e1c3c451b22fc01'),
         'Languages/Nl/ToolGfx/fenster.inc': (6239, 'f0b745ebc7174d35ec1b5b01db10da0fd53a5281f107e05d0737b21d82c878c1'),
         'Languages/Nl/ToolGfx/fenster.tex': (15993408,
                                              '821dbc4505e252e2ec87e5124571e7aa558502033ea036b07d14748ae68fec05'),
         'Languages/Texte.dat': (80584, 'cf7adaf9af4273fbceee6f360df0fa7e2ffe1e378a6784d765d4dd58effd51e2'),
         'Texte.dat': (80900, '90d25872395b4801e68f41ce429b687f2d42a77765d1ab0598327843213332a6'),
         'ToolGfx/fenster.inc': (6353, '77d8cc08d5a7c35752ba8ee8b5e87b6b8a4b68d0aaba70467ddf6f2a153875e7'),
         'ToolGfx/fenster.tex': (16326689, '81c1a712bd6974d92b23de4b9d3299acf108eeabc66f7cdb6e10430a9c54582c'),
         'ToolGfx/fenster8.inc': (6239, 'f0b745ebc7174d35ec1b5b01db10da0fd53a5281f107e05d0737b21d82c878c1'),
         'ToolGfx/fenster8.tex': (10019660, 'e03aef0d210bba7223f991336e22507f0b34a2e1f2b99bded8f52be2a667ecb8'),
         'View.dll': (934912, '1ce14a2bd118604bfbebc038dfcc50c1c6b384f8f303b96a1179a2e661ed76b7')},
 True: {'Anlagen.addon': (206835201, '3a2cb9836046f74cd2aa4c7f78c8302638b458f66d1ef794365e5e534f491b27'),
        'Anlagen.classic': (193513523, '310084ed8ee8afb13daab37992230987f9d295f193415d6b76ed5e1ffe0abdd9'),
        'Anlagen.dat': (199462413, 'fa7ce978b6921c8ff9e7e40ac395bd409b3a8c77bfba2a62924fe7139b550c29'),
        'AnnoGame.dll': GAME_OUTPUTS[True],
        'Languages/Nl/Texte.dat': (80952, 'e2661fc64c158290b84cdda47d8ca5431616da20900189f4bdc437c68ab4920d'),
        'Languages/Nl/ToolGfx/fenster.inc': (6299, 'dc20b42c4833d1ba8923bb70b523a242a531400c5f30228c212063db539443d3'),
        'Languages/Nl/ToolGfx/fenster.tex': (16020828,
                                             '66f8e4f3292792c629588eafdc5866222961a0f2cc0f501724e1dad413201600'),
        'Languages/Texte.dat': (80626, 'e465f22fc6b3ce0eda5f8f3715a154a9b7fe2d73f8e2535bbc2ef2bb07083f0d'),
        'Texte.dat': (80939, '205443a9e57ef59f1f5bc39282abd92a58deac247ff00af69cccd27d845c32c5'),
        'ToolGfx/fenster.inc': (6413, '428633520944569b9a985d80c4a5c246c9ec630d08a310371106d69d74e7b98c'),
        'ToolGfx/fenster.tex': (16354109, '7785bad01b260518e384e4a83c9b8b6778652dabf60df04b14398bc1a39cc0e5'),
        'ToolGfx/fenster8.inc': (6299, 'dc20b42c4833d1ba8923bb70b523a242a531400c5f30228c212063db539443d3'),
        'ToolGfx/fenster8.tex': (10036960, '2cccdff82ebf6c3f21ae8dd76472890bb55b04de46efa03e7282d88b3353b4a7'),
        'View.dll': (1026560, '95108d0b7af3b2761c129f2fb116f5c3ca832650efe8d2d522a15b2ce7fe76bb')}}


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


def file_policy(food_overhaul: bool, *, source: Path | None = None, venetian_water=False) -> dict[str, dict]:
    """Expected journal from unmodified source bytes, never the staged results."""
    outputs = _OUTPUTS[food_overhaul]
    if venetian_water:
        from .quay import water_categories
        from .quay_pins import WATER_OUTPUTS
        outputs = WATER_OUTPUTS[food_overhaul]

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
    selector = _selector(water_categories() if venetian_water else categories())
    for path, original, effective in locale_texts(source, locales, food_overhaul):
        after = _insert_labels(effective, path, selector)
        policy[path.as_posix()] = dict(before_size=len(original), before_sha256=sha256(original).hexdigest(),
                                      after_size=len(after), after_sha256=sha256(after).hexdigest(), offset=None)
    return policy
