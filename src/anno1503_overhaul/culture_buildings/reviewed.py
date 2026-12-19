"""Exact Culture profiles and language-specific text derived from stock files."""

from hashlib import sha256
from pathlib import Path

from ..filesystem import safe_child
from ..food_world_policy import FOOD_FILES
from . import menu
from .waterfront import GAME_OUTPUTS


_OUTPUTS = {False: {'AnnoGame.dll': GAME_OUTPUTS[False],
         'Anlagen.addon': (206241631, '566e85e4d6e34899afd5f7e473d2844cb99adccfb5e8f29a93641befd0cadba9'),
         'Anlagen.classic': (192920113, '32b47e163c9aaaf0a5ba2e9e9bb08a7b437669f382cf86cb327b087c83e9ca5a'),
         'Anlagen.dat': (198868843, 'e35e2799af023d0f28a4b702c6f20fb25f726f40b55a94043ba5a1d3d7991c83'),
         'Languages/Nl/Texte.dat': (64469, 'f71b96003b97ee1d5643dad7aa1191ec731bb11e1199e0656cc178f3d9d18385'),
         'Languages/Nl/ToolGfx/fenster.inc': (5655, 'e6bc9a739981233d4416264545e39b1b69e2c8d3b45c4814306b17b6bc71ff77'),
         'Languages/Nl/ToolGfx/fenster.tex': (14208366,
                                              '8fd4adcc2e4d9e6a054e1327bc1f145c3902fb4f17a8d2a25f5b8dc53b5427cf'),
         'Languages/Texte.dat': (63928, '6deebda462e2f4fd3a59c243013dec1dbd3cd2b194c1e71d62ec196e26f05630'),
         'Texte.dat': (65233, 'fd3b205791fb9bff93a0d51bbf235efa24ab7f44c42bd20a6b3128f1badb4246'),
         'ToolGfx/fenster.inc': (5769, '6a5817ba6836f3d50f70cb88a7675243b66eb328fca1d1da1b5d459309be9a39'),
         'ToolGfx/fenster.tex': (14541647, '73a36f5d282120ebf3f8ad98a37aa00f6918427692b57822bec8c79027d4787b'),
         'ToolGfx/fenster8.inc': (5655, 'e6bc9a739981233d4416264545e39b1b69e2c8d3b45c4814306b17b6bc71ff77'),
         'ToolGfx/fenster8.tex': (8893430, 'e13adffa61a5025d3fbc4575dbc5e9f4f4fb51ffe45f99534653680f388f8756'),
         'View.dll': (922624, '2309d9e78baa16a72de2bd86e86e7d8eb5a23f7ecf4f55feab9a65d437c117ea')},
 True: {'AnnoGame.dll': GAME_OUTPUTS[True],
        'Anlagen.addon': (206241631, 'f5104a2efd7f5893616c8f6600ff587f4fc044fd7a2a48bb98374201cb5d35b2'),
        'Anlagen.classic': (192920113, 'aaafd784f71f0656506eeb05e1b6ef68c6e3686fcdd8fa89cd52b6782c20039d'),
        'Anlagen.dat': (198868843, '6283c8aca4cd459ea59ec3868a8799723501b371589d1607512cfcaf0ef628d0'),
        'Languages/Nl/Texte.dat': (64499, '8f4e5d2ba2ce0c94fce7a60d9473f21e2879fd8d590c366edf8eeeb8dfb57081'),
        'Languages/Nl/ToolGfx/fenster.inc': (5715, 'f3ec85cea56bf25116179530e6213b964719a264b727fb827b76062728934ced'),
        'Languages/Nl/ToolGfx/fenster.tex': (14235786,
                                             'a92d1382cbb91ad08c864768e57844c50e35b8ea95b80540524e9a415ae0a243'),
        'Languages/Texte.dat': (63970, '3ad5eddbed2e0dcaaff55d2a4cb454c965857007ddae0917b6bfe516d8038769'),
        'Texte.dat': (65272, 'a5f54bed6ed207ef7413ea49b9d895a92e50d02d741315a2842154f2491f405d'),
        'ToolGfx/fenster.inc': (5829, '5042d9cbeae700fd19d262e310c89337f840c20895568ef5c1e3a768dde23ff7'),
        'ToolGfx/fenster.tex': (14569067, '327ccadcf2dd4ee3b5645134653e66dfbf0aabc6d32cd0ab63ff3acc1bcf7692'),
        'ToolGfx/fenster8.inc': (5715, 'f3ec85cea56bf25116179530e6213b964719a264b727fb827b76062728934ced'),
        'ToolGfx/fenster8.tex': (8910730, '4c3e64957f828a3313af2b1c20c26e00c460275192f5e3d3eeabb01c2ce556df'),
        'View.dll': (1014272, '3ea7c3e0d7686cecbd7539127ced2c1d5feac50ced5554940ad73d28e9cb9609')}}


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
