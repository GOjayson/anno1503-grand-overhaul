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
        ('1ce14a2bd118604bfbebc038dfcc50c1c6b384f8f303b96a1179a2e661ed76b7',
         'cffcb678919308b8f53732172a1422c4191e90835a479b3ec054600fe5af37b9', 936448),
        ('0c00580b7f13380651e5c7adad5b789fb492f7cc0102067da0d3601e83c43fe2',
         '3d00e9ee0a10b26aafb500700f65ee4595b2f6c5de482788219b5d71569d0bf0', 1030656),
        ('102e05562456ac8bd956f221497b61b84690a838fb5a8816c5356470dbfe3afa',
         '51fbdc446fbe73d6976fe7575f43595b5dac43af7cb61a28b47e70fe4967c6b4', 1080320),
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
        ('77d8cc08d5a7c35752ba8ee8b5e87b6b8a4b68d0aaba70467ddf6f2a153875e7',
         'cb4a8e6a6f0ff896b065209952be26f97991b8ea1d325e668a48abd8e4799f0a', 6371),
        ('4fca0474a9623a9bdf475995466dd867365db49828bf4e402da576fcdf55e6af',
         'a1d5ac82625f643c13fa41fbf78245f4421e081007b708b60087848ce4c940be', 5126),
        ('0f8ac611b41fc870b7710b5f72eeca0d260e6ce8babb0cb9dc70a620e0296ae6',
         '290fa189a7bb036c00bf4a17efbdd5175be6ed5826b37e4cd22a620628062fd6', 6433),
    ),
    'ToolGfx/fenster.tex': (
        ('8cc32a5e92594d0f915e72329349bb2b915eb5e4ba75afcc22a86da4ef4732b8',
         '83d0baeb3210b97b464c30907bfd364f068764a6a51661d2e73c99037be345a6', 11988995),
        ('81c1a712bd6974d92b23de4b9d3299acf108eeabc66f7cdb6e10430a9c54582c',
         'e192159e28f3566b3861034f4c616c1509220b19b15f7ccb122001360a6ae589', 16348775),
        ('0a681168e5a9073699c5e8819e0ed1d853dafa3d6e1e5c797896cc5e159bd553',
         'aa95d4200324d938c2c8e13fd28a2d0708d0909ea308ada90a3551dccdb87e88', 12027383),
        ('518bf2ab38c5216cc812c75f99bcf68f9712c8f565078671db37f8d7d2083ef0',
         '9ee951c19a919b94b56f8d1d3d139e7e635127acc6a2894dd930c9ecbd7d7a8a', 16387163),
    ),
    'ToolGfx/fenster8.inc': (
        ('634341be7c876af8b27d673ded2d5d57ca4511d1f11452b384b5a7b40499220a',
         '6349936b77ee4e81ce2ed5a2591c788174d62922aa6d82f827b1711aedad4749', 4950),
        ('f0b745ebc7174d35ec1b5b01db10da0fd53a5281f107e05d0737b21d82c878c1',
         '67bbb46aaeca0751bc5a9d75b86ac7bfde28d12db79d092c8aad18973c8f6def', 6257),
        ('90a251165356f3be8eee9c10922e799a5a27c3c687f4ab2780075e81436d5aba',
         '594c7469441628dcb83b33fffed4566eb1ed73120ef30fcc89f031e547a72989', 5010),
        ('6a14b7dd277cd419e9ad7192bc231ed41656a6e71cfe02ddf499894d045a5609',
         '00ac6fcbe13c38fa45e22630db08c88247dc935b4f18ef101845134ae0de3449', 6317),
    ),
    'ToolGfx/fenster8.tex': (
        ('f0b97e0c83f5e4fd36c2d3f21555bcbfe1b04eaa05b1e372eb17c8e0597438ec',
         '103824ae98de606c659433e652c403d17e9fb078b7a6e217d5434a1d01db784e', 7283528),
        ('e03aef0d210bba7223f991336e22507f0b34a2e1f2b99bded8f52be2a667ecb8',
         'f1118c931bbf54677bfb01b36c3395547836445013b134cefd63ec5522a108a7', 10034480),
        ('dd6a72a96da72de6a9ac943719a168a7ae5ccb631d0970f5bb728a32f900c833',
         '1d9620668f4db3dcb02da2486186268b631046e3d60c7b59908e0d846aa1906a', 7307748),
        ('5a5eae6448af25244b11400c29b520409f8f33618719766445cc41961d2df427',
         '42de6c674c77158e9562bbef1ee5e73b91ede5021e0755d751942da8f5ca9641', 10058700),
    ),
    'Languages/Nl/ToolGfx/fenster.tex': (
        ('2135e79aa74e906ef25d10cf79ac98fdbd70ab40f23c851685d1ef1a4c5ca777',
         '0108f82d1d9bbca3f134e6ac3070c32e29493bf11bbb049e130fdf522db81d0a', 11655714),
        ('821dbc4505e252e2ec87e5124571e7aa558502033ea036b07d14748ae68fec05',
         'b41686001abe949768111095f0a710afa1d5db8c3f1ebb993ce6c512af9f6103', 16015494),
        ('fa5321dce023c4460db3f7cc58d62d53dd1e4120f7cc3e4688bf8b81f99c85fb',
         'b9a38bb503f1c1c955ab07865deaf7dda5890eabfa3e2f7228ee8ec8da5354bd', 11694102),
        ('fad1c4377c002056cd8a376c1c1ba25edaed39518251c2ba71768aefbf78e125',
         '46803270d412675a65dec515b1d20842f66430e04f836adf2be912301573d04a', 16053882),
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
