"""Exact Culture profiles and language-specific text derived from stock files."""

from hashlib import sha256
from pathlib import Path

from ..filesystem import safe_child
from ..food_world_policy import FOOD_FILES
from . import menu


_OUTPUTS = {False: {'Anlagen.addon': (205993224, '1f3a3aff84f3a85e0f54c09e8a71c1114a2b140b167de6e8261cd42a294bfab3'),
         'Anlagen.classic': (192671773, '8628f3a4acdc20f9d3025e6cb4cfa1420a002ec4ee50a92fe542f350f19a724c'),
         'Anlagen.dat': (198620436, '84173e715aaa70d95ff632dcfbdf527d3ed7f630f736f00f56c1e69c055369ea'),
         'Languages/Nl/Texte.dat': (57182, '7937c549c255cd8b20f4195c3af62ab04de224a24c17871f2af9c7b2ca4fecac'),
         'Languages/Nl/ToolGfx/fenster.inc': (5253, '8a56d557a1e58f066e266ea1a5d92dea27433544b66b738b80401a05917444ff'),
         'Languages/Nl/ToolGfx/fenster.tex': (13097856,
                                              '726a7411bef577e9590d5774e7f277e02d7daf99abc4facc34e3fede420fd59a'),
         'Languages/Texte.dat': (56422, '357dc64bab448c73ab68b0e8cd7c48c8288fc246d2f7f221bd2d4a38a2ac0569'),
         'Texte.dat': (57685, 'fd885cf38724082b6a03cbab10c5c0e95f37e009782d500b25d2b3a19c460b54'),
         'ToolGfx/fenster.inc': (5367, '623e97e4e15648da58aaef493e204c5a3990cdbe56c1b1a1c2e1d75affdaf937'),
         'ToolGfx/fenster.tex': (13431137, '5bb4e083e72b5d7c02a41094b7ff1a9582dbbb0be1915dffe523a3952b4d384f'),
         'ToolGfx/fenster8.inc': (5253, '8a56d557a1e58f066e266ea1a5d92dea27433544b66b738b80401a05917444ff'),
         'ToolGfx/fenster8.tex': (8192654, '6c2986f2e36606fb113fec4401c255b5d8dd02be2471ca90ec0e77a104ffdb89'),
         'View.dll': (918528, 'e85a225489fe6c2966e00ffb1de32cdd9bb9f467ae5eb68763e9462769a33403')},
 True: {'Anlagen.addon': (205993224, '36849695c7bb52cec82e13e598f76a88713ae8eef9fe495f311ae0d31dde77f5'),
        'Anlagen.classic': (192671773, 'efd3b43a3acdd269fdaf0d90e4da01d9672c4ebd06010a63106964b0b8c964d0'),
        'Anlagen.dat': (198620436, '32e09ed5fabd1105b9148667ade1a5b97e3c92697a00a9e38579d1ec58537e72'),
        'Languages/Nl/Texte.dat': (57212, '223129ef6d3b9c4b09835873a9df46c4ddcc8d48cd501fc3cc77ef676bde92f9'),
        'Languages/Nl/ToolGfx/fenster.inc': (5313, 'c8c4b19e2167cd3cafdc07c55381bc3b5a3076f31d47835d458c4d249160fdfc'),
        'Languages/Nl/ToolGfx/fenster.tex': (13125276,
                                             'd26b3355ab2c95deb1be99145a0b05e9ccec4f77f75ee47aae91dc376c67dfe4'),
        'Languages/Texte.dat': (56464, '27cd490413d61683abed6d34faec49112f50ad5e8231579399ff5930840b9902'),
        'Texte.dat': (57724, '9eb01a2b3b665498166979120b42c5f5414d14763f5ff9151ec151e8857897bb'),
        'ToolGfx/fenster.inc': (5427, '6a861b350a8944956939eb237100ac9e71dd92614d2dc30e45e12ee605fcfb92'),
        'ToolGfx/fenster.tex': (13458557, '8e4284af53f3bbd735f64403e3c4ebe72befa14e6f1b984984fe3c7f57c29e06'),
        'ToolGfx/fenster8.inc': (5313, 'c8c4b19e2167cd3cafdc07c55381bc3b5a3076f31d47835d458c4d249160fdfc'),
        'ToolGfx/fenster8.tex': (8209954, '54d441d79457d5aeb01c35715dffe324fdfcce628278421a49bbc465219c3536'),
        'View.dll': (1010688, '37558af57b6c91102adba7d5cd4a8f2ec31143939cc1e6f3c81decfc197ecac9')}}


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
