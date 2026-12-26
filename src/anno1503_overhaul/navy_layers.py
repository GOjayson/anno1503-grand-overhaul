"""Add Navy to the verified outputs of the other installer recipes.

Each row binds an exact input to its Navy derivative. The caller must
independently select the original profile before looking up its derivative.
The installer journals only the final bytes against the original game.
"""
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path

from . import navy_atlas, navy_native
from .vanilla import VANILLA_UI_HASHES


# (input SHA-256, output SHA-256, output size)
# View and UI: stock, Culture, Food with drinks, both.
# Scene: stock, multiplayer. World: stock, drinks, guarded drinks, then
# the same three after the LAN imports. All language packs share the
# fenster8 index and the Dutch full-resolution localized texture template.
_IMAGES = {
    'View.dll': (
        ('ed1c13167d6fc9fd220f074da52bb63d396b6a11b722c48a44a2babd8c6f4aef',
         '5fa3a5d883a417f90cf7ceb5ee1f74c4a814c65937071ba28667803ea497ab93', 887296),
        ('1f8bc342de6aaba2bc88d3e59a5925b515926d97ee162bcfddbb60f85c888367',
         '5340e0954023367f2354a93c63b1cb3845817896f04101027f7702d8d6e90a50', 927744),
        ('0c00580b7f13380651e5c7adad5b789fb492f7cc0102067da0d3601e83c43fe2',
         '3d00e9ee0a10b26aafb500700f65ee4595b2f6c5de482788219b5d71569d0bf0', 1030656),
        ('6cf330f2e9867d679e476058935b03098ab3d03b838226fdbc0861281f421e3b',
         'a07ce92c7cad73ee3d652c3357d6e0c951b1c8d17a59ccc22959d6ddad5baadd', 1072128),
    ),
    'AnnoScene.dll': (
        ('f7d0685cf6156ff25c518f2f558863b351d7738280467e48dd585a1fefa9537a',
         '14e8aa3d0e6416650f199818a1a1c81a3c82dce096455d3efeded1616284605f', 331264),
        ('e4e7c6eeb4a22af97aabccc026b202cc448e0ed9a215c2ae88a7c49e1ef29580',
         '7e7d2ab1088e0721423f9d42e7e231c48943a42bb550c04d388a146204b2325b', 337920),
    ),
    'AnnoWelt.dll': (
        ('95951b5712848cd005f009115fafddb10e2c79ae5cf79501753a9938503ae4dc',
         'bae553a902b07c048361d8eb12241058653585fd9fe167c7d59b5608343badfa', 1306624),
        ('d35bb918ade309e54114804af8fdac36f43f276ab916e64acde8f4b23b0b5887',
         'dd76587c21f14871758b147b1a36668c9b51b32f2c9698affb247505b48b4312', 1467392),
        ('6e43167fcc23081e75cba009aa6383ca19c925d18c07d34cbe7a89cae30d1c6f',
         '10ce11d1e71760986ccbf16fd8dd4f6517752948b3fb5d20a3556e4e2f9af172', 1467392),
        ('9a45d92cfe16c3b25f14cb64461afb3d42303f666991b12308fec7e886238bea',
         'a7e4570854dabb33834d2d29eae90c57738fe29cb8a4cbac451f7a453f8ec6ca', 1313280),
        ('5f5b7f8b02d2e8971a92ed731b2824d25303e6989600a1ee847661ac8e364ced',
         '6bccee627a0f5cbf5668ed9904b5b49f169d5678581d195c1096b63b9b306620', 1468416),
        ('f21e47cfeb2296cb3f93e171f4949440f282f994b710832f83a41143b875dcb9',
         '3f1eeaea1c2beb72aa88acad1b5beac8e9216db8f926aa84e739acf6c2f815da', 1468416),
    ),
    'ToolGfx/fenster.inc': (
        ('e223b51dce9c5f693d21a40cdb0a28a824a8cbf84b147de62ee2730ce469a4c0',
         'c484dfa927c0b819889b2a5c5ad012ed56aacf2b05a6ff276b9a3dd7b1b27871', 5064),
        ('0dac2c41ff242cb4699235300717beb8b24bad28b9a28b13245f29cebeb6d709',
         'cf04978c1edc5004e22ff0775661f2ce1f935cef5b335ab68f56c9ff7c5d1bf3', 5787),
        ('4fca0474a9623a9bdf475995466dd867365db49828bf4e402da576fcdf55e6af',
         'a1d5ac82625f643c13fa41fbf78245f4421e081007b708b60087848ce4c940be', 5126),
        ('3b5edb9417dc4577dd4a8b8d3dda87c2d190ec8ad2fbdc2a9121a06d5b834267',
         'f2c1b863d24683ca3848aa482160023083e93134d478a523b5ee63e2bba51459', 5849),
    ),
    'ToolGfx/fenster.tex': (
        ('8cc32a5e92594d0f915e72329349bb2b915eb5e4ba75afcc22a86da4ef4732b8',
         '83d0baeb3210b97b464c30907bfd364f068764a6a51661d2e73c99037be345a6', 11988995),
        ('66dd8596280c93531a04b733c446569d1efc24bc2d10a4abc66e8cedcb185352',
         '488e5497817a07688eb1ea3209f4f51e60317668786172ebcb539ec571188078', 14868095),
        ('0a681168e5a9073699c5e8819e0ed1d853dafa3d6e1e5c797896cc5e159bd553',
         'aa95d4200324d938c2c8e13fd28a2d0708d0909ea308ada90a3551dccdb87e88', 12027383),
        ('07245bf587fa3634915b589a795fac38cac08619c63a5a5b33807fcc147cbd2b',
         '434e25555f07cb7ecc3abb61746a02dc9a7b1dc337da0a31bde21b00b40daaca', 14906483),
    ),
    'ToolGfx/fenster8.inc': (
        ('634341be7c876af8b27d673ded2d5d57ca4511d1f11452b384b5a7b40499220a',
         '6349936b77ee4e81ce2ed5a2591c788174d62922aa6d82f827b1711aedad4749', 4950),
        ('22327321da3614b76fb5d5d7e576264f476a49d9e1cb6d996310cef80de921cb',
         'f285f1ba873c99b056f79410575127cdb9d882db7e0abc1fd8686d6632acabc5', 5673),
        ('90a251165356f3be8eee9c10922e799a5a27c3c687f4ab2780075e81436d5aba',
         '594c7469441628dcb83b33fffed4566eb1ed73120ef30fcc89f031e547a72989', 5010),
        ('91beb009ea4c43c4cc0a6d8bfff1816a6bd234052d1e13cce115d3603bf7b868',
         '4251aafe635216cec24c13fa03d6d85fd54eda9915045ab547257ff23dff0691', 5733),
    ),
    'ToolGfx/fenster8.tex': (
        ('f0b97e0c83f5e4fd36c2d3f21555bcbfe1b04eaa05b1e372eb17c8e0597438ec',
         '103824ae98de606c659433e652c403d17e9fb078b7a6e217d5434a1d01db784e', 7283528),
        ('c5c5bf146de95140e1f57f2f6446294e632f0c3fdd753c5e0d05e836dfd757ed',
         '769120768b748e9a84208fcd78f164d9bcc1a1cb25db2d9dd794e1916687675c', 9100280),
        ('dd6a72a96da72de6a9ac943719a168a7ae5ccb631d0970f5bb728a32f900c833',
         '1d9620668f4db3dcb02da2486186268b631046e3d60c7b59908e0d846aa1906a', 7307748),
        ('e5d15e8fcc56e30d52bf410b3ac504bac2f7e5c5af397a511ccf2e9feba14492',
         '66671207b06bf291dd20920e34083a4a9c66e558cf864228d0fcbfe958bb44a7', 9124500),
    ),
    'Languages/Nl/ToolGfx/fenster.tex': (
        ('2135e79aa74e906ef25d10cf79ac98fdbd70ab40f23c851685d1ef1a4c5ca777',
         '0108f82d1d9bbca3f134e6ac3070c32e29493bf11bbb049e130fdf522db81d0a', 11655714),
        ('029eaae1403033e63d4394627e26247026bfa7ad383b85387a57bcd4b480ed62',
         'f8222b20b110b721fa962163d67afcc2f0917d6b64e3b4b1327281484fe76935', 14534814),
        ('fa5321dce023c4460db3f7cc58d62d53dd1e4120f7cc3e4688bf8b81f99c85fb',
         'b9a38bb503f1c1c955ab07865deaf7dda5890eabfa3e2f7228ee8ec8da5354bd', 11694102),
        ('17f7bcb756833b4f9df5774d375a9209c21e153736f9f23433d758c1d64f8984',
         'befc366bd6674a669b8075dc834cac88473e91cd780c2825e5cb6ee2e1181c74', 14573202),
    ),
}


def _rows(name: str):
    if name.startswith('Languages/') and name in VANILLA_UI_HASHES:
        name = 'ToolGfx/fenster8.inc' if name.endswith('.inc') else 'Languages/Nl/ToolGfx/fenster.tex'
    return _IMAGES.get(name, ())


def output_pin(name: str, before_sha256: str) -> tuple[str, int]:
    """Return the reviewed final digest and length for one exact staged file."""
    for before, after, size in _rows(name):
        if before == before_sha256:
            return after, size
    raise ValueError('Unreviewed Navy input for ' + name)


def _checked(name, result, pin):
    if (sha256(result).hexdigest(), len(result)) != pin:
        raise ValueError('Unexpected Navy output for ' + name)
    return result


def compose(name: str, data: bytes) -> bytes:
    """Link the captain runtime after the other native layers have been built."""
    if name not in navy_native.IMPORTS or not isinstance(data, bytes):
        raise ValueError('Expected a reviewed game module for Navy.')
    pin = output_pin(name, sha256(data).hexdigest())
    return _checked(name, navy_native._transform_reviewed(name, data), pin)


def atlases(folder: Path, read: Callable[[str], bytes]) -> dict[str, bytes]:
    """Append the panel once per unique pair and verify every installed sheet."""
    from .navy_badges import frames

    sprites = list(frames())
    generated, cache = {}, {}
    profile = None
    for name in navy_atlas.names(folder):
        if not name.endswith('.inc'):
            continue
        pair = (name, name[:-4] + '.tex')
        inputs = tuple(read(path) for path in pair)
        key = tuple(sha256(data).hexdigest() for data in inputs)
        if profile is None:
            profile = next((i for i, row in enumerate(_rows(name)) if row[0] == key[0]), None)
        if profile is None or any(_rows(path)[profile][0] != pin for path, pin in zip(pair, key)):
            raise ValueError('Mixed or unknown Navy atlas inputs for ' + name)
        if key not in cache:
            outputs = navy_atlas._append(*inputs, sprites)
            cache[key] = tuple(_checked(path, result, output_pin(path, before))
                               for path, result, before in zip(pair, outputs, key, strict=True))
        generated.update(zip(pair, cache[key]))
    return generated
