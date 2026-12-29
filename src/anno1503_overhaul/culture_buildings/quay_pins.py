"""Reviewed outputs of the standalone Venetian water prototype only."""

# Paired with producer_ownership in new manifests. The older tables remain
# byte-exact for verifying copies built before the ownership correction.
PRODUCER_WATER = {
    (False, False): (183296, "3e607498d8fe3438bbfdea0eebf8570a23dbfde1cd0f43a876248c1c70dcb3a2"),
    (True, False): (185856, "e85ad367052dd070fce44c5ff5d607c882d05845c2a53eaeeb73a261ce44e680"),
    (False, True): (183808, "b7c048b4ef9ebf5b6e055333c3f19b50452528be6a8583487b7a317f937535ca"),
}

PHASE3_SET = {'Anlagen.addon': (208720660, 'dd6b68f0fdf77ad929f19fb6b112414df0681827e11a55753aadc96130d39505'),
 'Anlagen.classic': (195398982, '084a6ac48ab902cf50c1be26570a4906d57d5000a8ce7997aeb766f41e66e185'),
 'Anlagen.dat': (201347872, '9c6bbaf06d05861fab70dbb193498123153d426d4e0401701a4881298074851c'),
 'AnnoGame.dll': (183296, 'd67e70b1f8ed9a17fa3956a94b793f2f8f2d961277b978277ac33c7c8eee29cd'),
 'Languages/Nl/Texte.dat': (81856, '441ab0411a6756fa0f6c43828258ed7a2be632333bd0e4555ea442f86b694d03'),
 'Languages/Nl/ToolGfx/fenster.inc': (6269, '3e16f2bcead203033ffd5e9da1b4cd2b4f77fcc43356b9f676fc1633de6a84d0'),
 'Languages/Nl/ToolGfx/fenster.tex': (16100346, 'f0584c36b3e0ad0154adb3f40ad5b0a68a62398448ccd77b9135774c24ccd27d'),
 'Languages/Texte.dat': (81516, '077ca44f5e7e984f0a6f3098b07efc749313c9da99b9b2df6ed58d287315eb5f'),
 'Texte.dat': (81830, '0f0fc37d1c62b9e37e74ceff9907c63b9dc416c5704ccc227dc0ef4a00c323b0'),
 'ToolGfx/fenster.inc': (6383, '1fa0e5003a05655a072c6d47efc0ab3e006f9d9248fb18cc9953a5f4a1e35207'),
 'ToolGfx/fenster.tex': (16433627, '6afbfb4a79cc6541ad63ef788cc9292d4dbfda71d59f532aba8da79a1573c631'),
 'ToolGfx/fenster8.inc': (6269, '3e16f2bcead203033ffd5e9da1b4cd2b4f77fcc43356b9f676fc1633de6a84d0'),
 'ToolGfx/fenster8.tex': (10087130, '01a8cb41947a33bc8b5415dbd1425a411c963da3dbdebeaf59743266f0f079b4'),
 'View.dll': (935936, 'a570c93d2c2e8d7206dd0a3a7975064a4cbb8a546599bc266b3c80e925111640')}

# Only the raised bridge hint changes in the catalogue. The two versions
# are paired with distinct AnnoWelt outputs in the copy verifier.
WATERFRONT_SET = {
    **PHASE3_SET,
    "Texte.dat": (81834, "9a6cbb05cdae1c9c52bb52f2c27ae85d61c80505c3edb353cd25cf522e875f04"),
    "Languages/Texte.dat": (81519, "5ae210870713c29461214f246d53b1341607c82426a08f5aff95b6974fbc9a32"),
    "Languages/Nl/Texte.dat": (81853, "53b943f78189f961929807c48d124b2ba9ad994de8b3759370ec81de4fc613bb"),
}

# Turn the long survey sprite and its button to match the live footprint.
ALIGNED_SET = {
    **WATERFRONT_SET,
    "Anlagen.addon": (208720660, "c30614861015d6ba7358258a10ef33f349029d8d9c69f980ba2822ab8007204b"),
    "Anlagen.classic": (195398982, "dff24ca444eeccb919c6112cfcec9e5ab210ef036ad0b2524030b89a7a95ac16"),
    "Anlagen.dat": (201347872, "da413225cc064338258534ea41b9e7e6075d5e444ee7a81149716257e5b8d84c"),
    "Languages/Nl/ToolGfx/fenster.tex": (16100346, "724720ee328bd023693628e5fbfb2689c3dc49a7f6d8a7f9d8a69ef1243e4a7a"),
    "ToolGfx/fenster.tex": (16433627, "b75b84a4d9d045290ea85fadc29d9325db43bb55bf3bdb8707c412305df341a1"),
    "ToolGfx/fenster8.tex": (10087130, "4b00bbbf172be7cac37d5cdca10b92aca78d06ac7b26197944243971ef36646e"),
}

# Long quay preview with a full-width graphics rectangle.
OUTLINED_SET = {
    **ALIGNED_SET,
    "Anlagen.addon": (208720660, "bc8969d5e6a9a775e5f81d3032831fb5be709f2a0fdcd77725b6d311c3915a25"),
    "Anlagen.classic": (195398982, "c5c24914b0713ef3b93540c5a8e9574d72ee6c26a9686741680466826ae6e34b"),
    "Anlagen.dat": (201347872, "b9ea19b0c3abb1236bdf38f37add175f624cc789becd469c4df2d6491309a30f"),
}

FLEXIBLE_SET = {
    **OUTLINED_SET,
    "Anlagen.addon": (211038437, "e0ca95164d2764b2bf9a44eedfd8e0fae3e381e8fcb0f3c740456f1f36af4a87"),
    "Anlagen.classic": (197716759, "8f3f3d6385fd9277463e520b62d6adb002e7bf9b818fd6c70ebdeaa1ea8b2514"),
    "Anlagen.dat": (203665649, "7772863800108d806942d25961a006863c91f90d4152c17afbf6fb59e6afe602"),
    "AnnoGame.dll": (183296, "231146366558b5029126c1c73880ebb43e64b511ab56cf41b81aeed12a4b4775"),
    "Languages/Nl/Texte.dat": (82190, "a9ceb5e162c824ad208f791f431ec9676de832fb697b0dfe2d1c9b56d8cf7bd1"),
    "Languages/Nl/ToolGfx/fenster.inc": (6269, "d8bb238006537bc71308865ca7517720089d43ba3445761e196d633d0546a536"),
    "Languages/Nl/ToolGfx/fenster.tex": (16133250, "548e57696695f63e058ebf6e1ad157da9aef8e3c198697f6bdc57c7dc5b597bd"),
    "Languages/Texte.dat": (81848, "9c3203dbefac0d3d54e7686efbf6b327908eecb620ac00454cff7e96e0c937c7"),
    "Texte.dat": (82163, "01af8eed88161d87dd38492956f9e218ab0d1d0ceb646bdbe558ea6f1ebe4452"),
    "ToolGfx/fenster.inc": (6383, "5b4278cf9c596d12f4f9a834da0ba02a010987641a13c4415d8bc242d7ac986e"),
    "ToolGfx/fenster.tex": (16466531, "0653b853e033b27e211890e9414701eaddd2eda6215eb56f4c9edd1e7ac1789f"),
    "ToolGfx/fenster8.inc": (6269, "d8bb238006537bc71308865ca7517720089d43ba3445761e196d633d0546a536"),
    "ToolGfx/fenster8.tex": (10107890, "7c830c7fec01377445f692194d379aeaffedc4fa1f615d29631fc8f3fc9a74dc"),
    "View.dll": (935936, "ae5b41e656ac3e93c4f925b53c921129aed2497159a8f787647304f49fd1f0ad"),
}

ISLAND_SET = {
    **FLEXIBLE_SET,
    "Texte.dat": (82125, "d4e1751927fd60383537f80c8060c0c3bd0830f2dba7656056579b0449717a14"),
    "Languages/Nl/Texte.dat": (82134, "433fea9d94f1a3d8f2d0c6209c4417e78155017116bbf4b61c00f99515bcd240"),
    "Languages/Texte.dat": (81828, "9b21bbe34667c0f88d84532ffd461bc9eeb28db5d8e9c87fcf1b3c0593adc2be"),
}

# The live demolition catalogue adds the free corner selector, ID 1491.
TRIM_SET = {
    "Anlagen.addon": (211039647, "b8dafde9891293bd5b014a2fc8676cb780ace433734c1816d0b0760b1dc919ce"),
    "Anlagen.classic": (197717969, "5be0fa86cc59501de4e48936f2b749b1fd75d606b34cb0e305d24466038dfb9d"),
    "Anlagen.dat": (203666859, "19782beee2b7e92ab0c5fd501447b1740cdc5c1902adc28308c1d55592c5a6cd"),
    "AnnoGame.dll": (183296, "231146366558b5029126c1c73880ebb43e64b511ab56cf41b81aeed12a4b4775"),
    "Languages/Nl/Texte.dat": (82214, "1af26f62eea34ab0cbeb364f1f1fdaa17d78b178e3c880089a443a647da0c253"),
    "Languages/Nl/ToolGfx/fenster.inc": (6269, "6c5d7f745b0b906e57ae184321df2c809513d861f9907e1d533120b2a134efc2"),
    "Languages/Nl/ToolGfx/fenster.tex": (16141476, "602c241e29d2be5845344a168ebd6d269dda0c254d167c5ac40478d4c342ba83"),
    "Languages/Texte.dat": (81890, "94329b38d659ad05780ac961f4bdd5951a5a4ed99ff2b27a53fd470f8ec22e01"),
    "Texte.dat": (82200, "1f56cb7d643429e324d296450b5a2be497e01173b33b033fdc8ad76b77b18871"),
    "ToolGfx/fenster.inc": (6383, "31a8cc3b80373c5c19eae0858e2de22478e6225819f30a3801b25c4e1b9b06c9"),
    "ToolGfx/fenster.tex": (16474757, "148ea75a8b04cef18423660a529cb7dcdf1af97e7a35649e693502fa464e27bf"),
    "ToolGfx/fenster8.inc": (6269, "6c5d7f745b0b906e57ae184321df2c809513d861f9907e1d533120b2a134efc2"),
    "ToolGfx/fenster8.tex": (10113080, "6f27f9c51e10e0cf6ce33484cf430ac8b67c7fe03de313e112fccfa9462feb3c"),
    "View.dll": (935936, "acdda295a3671fb79d42522f4a58cd07855e9f598a1186afe90858f2565832ad"),
}

# The custom quay and canal tools share the live corner selector's marker.
CANAL_SET = {
    "Anlagen.addon": (211042067, "52fd4ba1a99b8d984d62df917d3cfaa03757ae081977c627f7f37a78fb138daa"),
    "Anlagen.classic": (197720389, "f2bb430c6e386a52ff047c3414bed0fc655ac1db290bc82fdf87efd7dadeb076"),
    "Anlagen.dat": (203669279, "4286919684e039af7ea58fa9486b426445a8725c55018113740885137c721734"),
    "AnnoGame.dll": (183808, "b7c048b4ef9ebf5b6e055333c3f19b50452528be6a8583487b7a317f937535ca"),
    "Languages/Nl/Texte.dat": (82384, "51c4f80349dbd40c23953e7cde547ed73ce2b6479295bf05398a34774f825163"),
    "Languages/Nl/ToolGfx/fenster.inc": (6269, "63bb62980a9efc2cc8d6b7b66b7962d645b4eaa1c531683c263a5b99854c7ae7"),
    "Languages/Nl/ToolGfx/fenster.tex": (16157928, "c1a28a35c21f25a0549632ac1edff2bf46f9613fc96d79f70cd2d5e1741d11f8"),
    "Languages/Texte.dat": (82035, "03b8248919b8df067b974e24c302cb27dead91a58ee09c3440547249b2f6376f"),
    "Texte.dat": (82367, "d67aafb8fc3eacf7eeb823acc2f1bcefbf758c4c828d621600f78eca60d8c2b3"),
    "ToolGfx/fenster.inc": (6383, "62c22c203e9e48d887fad576541158593b6909b38382620fe1e9bbc0fb1198d9"),
    "ToolGfx/fenster.tex": (16491209, "eb9b53e8b8791194a9ab08eecc32cef6f4abeb16037ee05f0eeb942027a47c1f"),
    "ToolGfx/fenster8.inc": (6269, "63bb62980a9efc2cc8d6b7b66b7962d645b4eaa1c531683c263a5b99854c7ae7"),
    "ToolGfx/fenster8.tex": (10123460, "86d4b675b7925a4e0dd3233022090b7625bc27f97450e31f39c18f0eec083043"),
    "View.dll": (935936, "a89c3a0dd68e3d2b228e33146548d114fb104dc48b52f6628d3d0e3ebb00d285"),
}

CITY_SET = {
    "Anlagen.addon": (211102968, "fef134075656943fa293e8fc6fa6f228cae159bedf35dade8c308101cf5a2931"),
    "Anlagen.classic": (197781290, "4c941c597a983910610be6c7559ebf74d0f8647afa38ff0e2f1976bd3fd7c5e8"),
    "Anlagen.dat": (203730180, "f23a3ba1d150a73d1b31c469f7f0dab7a1551daff06886df8228a1421df989c4"),
    "AnnoGame.dll": (183808, "b7c048b4ef9ebf5b6e055333c3f19b50452528be6a8583487b7a317f937535ca"),
    "Languages/Nl/Texte.dat": (83778, "e5f8a06310604f8b920af9002b841d5b72c8e4f80eeedd51f246813e7c79f13c"),
    "Languages/Nl/ToolGfx/fenster.inc": (6359, "32a16e354206d611e58c6be102a2fd06f305c337d07e214851002aaa23a06a47"),
    "Languages/Nl/ToolGfx/fenster.tex": (16305996, "44ac4dcd5739456b689b333eece72559c6884854e03ef1925fc86d04daba113f"),
    "Languages/Texte.dat": (83394, "86062961b70ea3fab256f825299a4be14776ae95ececb66e73cb1d3470948a9e"),
    "Texte.dat": (83788, "da0917856159e0a1c7ddb8a0972a7ff93c3cb35ce858d0cbb646fe1069bf3fd2"),
    "ToolGfx/fenster.inc": (6473, "d9affafee534a0c7cdfe0637c05318f303022e27864680a3c9a80f9ee5ef1aad"),
    "ToolGfx/fenster.tex": (16639277, "b4fea08bcc50ae9c3ea93964406dae9338da8b345a1573be4fa23525d313ab13"),
    "ToolGfx/fenster8.inc": (6359, "32a16e354206d611e58c6be102a2fd06f305c337d07e214851002aaa23a06a47"),
    "ToolGfx/fenster8.tex": (10216880, "8e3c0524c4352826b2d35c2ce0789e92c66c931d3c1c72ef1ad55ddfa0eb3d40"),
    "View.dll": (937472, "3355ee7e5a4bc1bbdcb279abc366b8ecdb6ba39f1c24b3a29d17eed5c16a95a3"),
}

# The live district catalogue adds the seven corner tools and two submenus.
DISTRICT_SET = {
    "Anlagen.addon": (211066121, "b18d3a90f0c1a026e76c55b79c6969727cecface183b62a4ffc932a6982178b0"),
    "Anlagen.classic": (197744443, "1d62b083d6073c015d8c8855fc66731d648f8f3958999f4b7a7be8441e844277"),
    "Anlagen.dat": (203693333, "946e2e43e236fea9d763f5401a05d82e908ff282cc41cc504a184bfab9509e54"),
    "AnnoGame.dll": (183808, "b7c048b4ef9ebf5b6e055333c3f19b50452528be6a8583487b7a317f937535ca"),
    "Languages/Nl/Texte.dat": (84843, "c719cafadf114fde5489d97ad5bf84165ccd62cbb753e35ba009f9e640f06abb"),
    "Languages/Nl/ToolGfx/fenster.inc": (6329, "2f2d526ba4bbc47956c309c1f3db32ca9440723ef5accb7c5b2fb4f2ae4e15e6"),
    "Languages/Nl/ToolGfx/fenster.tex": (16626810, "5bb46612e28880bb1fde4179e72a0b0ece85c68b7b0abacb841ce56c07ecb21f"),
    "Languages/Texte.dat": (84503, "005e35efa631c16e8e2226c1d68014659e97802bdcfc5038fdb3388e16693766"),
    "Texte.dat": (84814, "d5ce7d1f187ef58ac3d46b23da639f8f5b7d365001b55931738cf92198ecfdb8"),
    "ToolGfx/fenster.inc": (6443, "a0edaf51bf3e57596ef6f96ab2b1aaf1d881167ad27b383280db22940f2072b8"),
    "ToolGfx/fenster.tex": (16960091, "0b0f49a28e5b6dc8423aa7516b54cae20dd604e8850da978149762bbf3f79c64"),
    "ToolGfx/fenster8.inc": (6329, "2f2d526ba4bbc47956c309c1f3db32ca9440723ef5accb7c5b2fb4f2ae4e15e6"),
    "ToolGfx/fenster8.tex": (10419290, "dd4b9b30582da33e04cd18b18b94ec54ebeec78934e7125426b2139f850a2e71"),
    "View.dll": (936960, "1902c9fa0722c0e0baf88ad641ea5820f6c50ba743c28255ef00476e3adf56ad"),
}

WATER_OUTPUTS = {False: {'Anlagen.addon': (207442304, '6d7db78a1812b952699ede9aaef6c575017480c531d98e4051828b8dfed5ca90'),
         'Anlagen.classic': (194120626, '21b76b1e498ffcb42877822f4541cf380ea11262a15c920859a6e5dbcd6438b5'),
         'Anlagen.dat': (200069516, '2dd119178a51674e3a1f81fc70a77010ccd0c989d868bb04eb34e52de32071aa'),
         'AnnoGame.dll': (183296, 'cb04d7c40360e481a047fe2034e9f95949474eb8d6dbea542c7373c65f717b42'),
         'Languages/Nl/Texte.dat': (81103, 'a326acb69a75a35fc06aec48182abbd054575320e97289fb96aa4b84c8fcc09b'),
         'Languages/Nl/ToolGfx/fenster.inc': (6239, '69daa505d128bdab8cd642dd9b7c173d08a14cca2ed258087fdb8193296a369c'),
         'Languages/Nl/ToolGfx/fenster.tex': (16009860, 'b0b13196de1783c04dfbf2093461a30512f37b579a50d620ea5a1bed52d1d4be'),
         'Languages/Texte.dat': (80755, '644eb97e81374c838827285e5f0ea6547dc06c1e42b1a01033ed3d20d5eff711'),
         'Texte.dat': (81087, 'ec485791250c495f9f898f04a294892abec62e1e508d01586e961328cd6d319e'),
         'ToolGfx/fenster.inc': (6353, 'b704c3e5ab3ef2f0eea26e3a80030693f24dfcb51cfd586994c451a928834ab6'),
         'ToolGfx/fenster.tex': (16343141, 'dfc3c7045968ddb62bb2ac1adfa69265e50c7664fb0d3d4177d4b9478e1afbb6'),
         'ToolGfx/fenster8.inc': (6239, '69daa505d128bdab8cd642dd9b7c173d08a14cca2ed258087fdb8193296a369c'),
         'ToolGfx/fenster8.tex': (10030040, '2518d69fd324c4ba64cc41a302a3c1fafb7a7d99ce34c86ea6a51d54e99e7c03'),
         'View.dll': (935424, 'b35c6081a3d75926857bfe24c757e293c9fcdc7c1c704c41c29a5a9f62bdc118')},
 True: {'Anlagen.addon': (207442304, '6177d80fd955dc66139dbf7d56e29424bef789648f6e1df9af1512967002d1b3'),
        'Anlagen.classic': (194120626, '0f967d5b6fb35785ea004f051b49bff1968f34f74adc5caed91543eea817e073'),
        'Anlagen.dat': (200069516, 'afe2fb16257f7e8d16384d7e3728859264e57a39b1cac43998942f937e8e065c'),
        'AnnoGame.dll': (185856, 'a9c5b78e68829b3908dba06a6597a4a1bf3ef6a8b312e8f1ced8d59ce6f01d53'),
        'Languages/Nl/Texte.dat': (81133, 'aec9a72aaba63bd677ac9f3796f84d4faa82bec8c1d8c0485b73d2d7e9a50c19'),
        'Languages/Nl/ToolGfx/fenster.inc': (6299, '85fe2842e52dac9401b704745be00ab2496f6685bd5724de64c8f95b0daa7c47'),
        'Languages/Nl/ToolGfx/fenster.tex': (16037280, '7c6fbd16a48577d1e68992c411d220bf6e236d8674d3315e0683be63d1cb2cfa'),
        'Languages/Texte.dat': (80797, '7ee989144dc1da6f7704d3c51f34b0bdffe732261b6d56a887b09f503dbf860f'),
        'Texte.dat': (81126, 'bf8365e00629b89a3c52edbef022db948974e72c2ab72465f9aff0f6bed93b26'),
        'ToolGfx/fenster.inc': (6413, 'c7ea6a8a2844e5935378c08ec2f2ce52f4e60437f187bf9849585530adf38866'),
        'ToolGfx/fenster.tex': (16370561, '672a1fddaf35ec31de5810e1da2725db871405d613053c530eac7f90331b1f11'),
        'ToolGfx/fenster8.inc': (6299, '85fe2842e52dac9401b704745be00ab2496f6685bd5724de64c8f95b0daa7c47'),
        'ToolGfx/fenster8.tex': (10047340, 'f300e142d64ee695b9844ccb5b829ca1c4195ddb8aafc06f6a3c4d40445ab33d'),
        'View.dll': (1027072, 'e8690917e981fa3663863f4702ae829eed360244902ba4912ee2693deb48d669')}}

FIRST_ARCH_SET = {
    **CITY_SET,
    "Anlagen.addon": (211530686, "675a7ea269f5052ad36a0e372534bfa237cbb3fc2d88392e31fb1d67f77ed374"),
    "Anlagen.classic": (198209008, "dbfdb4f5550e93ab9975565a547f5b365f91a783b06f54ded37e7ebb4beda9d2"),
    "Anlagen.dat": (204157898, "8e0d1ca78e282ba71c4d102c942fc00dfac992d4d743f9bceadfeeed281321f2"),
}

DETAILED_ARCH_SET = {
    **CITY_SET,
    "Anlagen.addon": (211456193, "29942932ee834cf41b6079201a95785fb0f26f74c9c64116341babb9e25c05ae"),
    "Anlagen.classic": (198134515, "db492fbd15e3c128a960a5ccb2a1e225e558dc99b6431707969cde30df8d714b"),
    "Anlagen.dat": (204083405, "b5fe9adcd50d30fbcb8e3699ed683411cb1cb3512842d125dc30c1e6de715d49"),
}

ELEVATED_SET = {
    **CITY_SET,
    "Anlagen.addon": (211472178, "28cf86ea1b853b381695a31ccec8b13989007f24f07c095221aa98f8d576ac63"),
    "Anlagen.classic": (198150500, "ae65328d7a32df643905aae0e927fc16901e8e01b6b05b269caddbfa2afdbbd1"),
    "Anlagen.dat": (204099390, "d639e48a119cda08dd3f14fa94e397845c9a831d0923d006e3d78c7b296d5e66"),
}

ARCH_SET = {
    **CITY_SET,
    "Anlagen.addon": (211472178, "7da0ff1c1cee514bf09fb7bec314336d5140a2620a5ad47e3eca01708c70c444"),
    "Anlagen.classic": (198150500, "47c0a68bbf52cccb0a4ff0b9c7ce9e97f385ab857bbf739088ddedefe5beaf9f"),
    "Anlagen.dat": (204099390, "a129657ee9b0491ace85f2618d5a3402cd7ea9c6f4e254ce2b13f044290bef21"),
}

FRONTAGE_SET = {
    **ARCH_SET,
    "Anlagen.addon": (213193174, "ae1a21de31fc7b6f007ad109c08365e03c5d705ba540eb109863147b4f371a19"),
    "Anlagen.classic": (199871496, "f8010fb81dcd7a83556cac773368df859c037d2af5202f99bdd8af13c69dd312"),
    "Anlagen.dat": (205820386, "e42a245e46af81b40b5e5872f76b1e68e72956398ea6e255790a0a0af1ca0bce"),
    "Languages/Nl/Texte.dat": (84047, "60f91a36ed20a99e276f075c831953b79a6b80f9c05216e6edd803f760a97ebf"),
    "Languages/Nl/ToolGfx/fenster.inc": (6359, "93a1f95cea2679e0d9148bf07bc485f102d30f27eeb977738cb5857989783b4c"),
    "Languages/Nl/ToolGfx/fenster.tex": (16330674, "0253f7a38cb13556d3453080723e20b9f49abf0034fcd9c68ebf774d7fd70909"),
    "Languages/Texte.dat": (83633, "74ccdecee377e6dbca7ebea376c4606d682d960a5de3f07dfe1b7244837bb645"),
    "Texte.dat": (84034, "3d359077bbe18e955f59f256663b30641a2aa17e15e96cef8dac520ff0fc28a5"),
    "ToolGfx/fenster.inc": (6473, "5b2f6ddf20739ab99f2266d126e974d1bcd3c8bb2844b2eef443c0ce40e90e3f"),
    "ToolGfx/fenster.tex": (16663955, "4b61220251e6d7e0a0bdfc223a6bcd5f43d5b4e7a21af30af6b3bce419ac32a4"),
    "ToolGfx/fenster8.inc": (6359, "93a1f95cea2679e0d9148bf07bc485f102d30f27eeb977738cb5857989783b4c"),
    "ToolGfx/fenster8.tex": (10232450, "7e601e60c9b3d451d09886191f5974dd20eb93d36d394a168a0503cae3875270"),
    "View.dll": (937472, "cf101167e063b73e54b5243c1a23fed3f0cd645197678f890d166abc37b76812"),
}
