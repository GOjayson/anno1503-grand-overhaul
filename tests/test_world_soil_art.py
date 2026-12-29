"""Exercise the solo HUD artwork loader in a temporary process, without Anno."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from anno1503_overhaul.world_atlas import atlas_source
from test_world_options_menu import native_compiler

ROOT = Path(__file__).resolve().parents[1]
DRIVER = r'''
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "soil_art.inc"
int main(void){
 uint32_t data[3][900];
 unsigned char bad[1080]={0};
 memset(data,0x55,sizeof data);
 bad[1025]=31;
 if(wsSoilTile(bad,sizeof bad,0,1024,1080,30,data[0])||
    wsSoilTile(bad,sizeof bad,0,1024,1081,30,data[0])||
    wsSoilTile(bad,sizeof bad,57,1024,1080,30,data[0]))return 1;
 if(!wsSoilArt(data)){
  for(int j=0;j<3;j++)for(int i=0;i<900;i++)if(data[j][i]!=0x55555555u)return 2;
  puts("unavailable");return 0;
 }
 for(int j=0;j<3;j++){
  for(int i=0;i<900;i++){
   uint32_t c=data[j][i];
   if(c>0xffffff)return 3;
   printf("%02x%02x%02x00",c&255,(c>>8)&255,c>>16);
  }
  puts("");
 }
 return 0;
}
'''


@unittest.skipUnless(os.name == 'nt', 'The native HUD uses the Windows game directory')
class SoilArtwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix='anno-soil-art-')
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.exe = cls.root / 'hud.exe'
        cls.gfx = cls.root / 'ToolGfx'
        cls.gfx.mkdir()
        (cls.root / 'soil_art.inc').write_bytes(atlas_source('soil_art.inc'))
        (cls.root / 'hud.c').write_text(DRIVER, encoding='ascii')
        subprocess.run([*native_compiler(), '-std=c11', '-O2', '-Werror', '-Wall',
                        'hud.c', '-o', str(cls.exe), '-lbcrypt'], cwd=cls.root, check=True, timeout=100)

    def read_icons(self):
        result = subprocess.run([str(self.exe)], cwd=self.gfx, check=True, capture_output=True,
                                text=True, timeout=10)
        return result.stdout.splitlines()

    def test_absent_or_short_file_does_not_change_pixels(self):
        f = self.gfx / 'statusbaraddon.tex'
        self.addCleanup(f.unlink, missing_ok=True)
        self.assertEqual(self.read_icons(), ['unavailable'])
        f.write_bytes(b'ANNO')
        self.assertEqual(self.read_icons(), ['unavailable'])

    def test_native_frames_and_changed_file(self):
        source = ROOT / '.local/game-copies/World Settings/ToolGfx'
        files = ['statusbaraddon.tex', 'Kartoffelfeld.tex']
        if not all((source / name).is_file() for name in files):
            self.skipTest('Optional licensed History Edition inputs are unavailable')
        for name in files:
            path = self.gfx / name
            self.addCleanup(path.unlink, missing_ok=True)
            path.write_bytes((source / name).read_bytes())
        self.assertEqual([sha256(bytes.fromhex(tile)).hexdigest() for tile in self.read_icons()], [
            '52e7f5ceb38fe317f2073a45304ec50656ff50975b057f16764bfde6f594ea3c',
            'baedcfcb9588ab4985c67d3d048973a2d1bf6d709100526a32eaefbcd7c068e8',
            '92033ef7956d829b6f6326af609722554b86f6dd3cf05276c4795dd78c716132',
        ])
        damaged = bytearray(path.read_bytes())
        damaged[-2] ^= 1
        path.write_bytes(damaged)
        self.assertEqual(self.read_icons(), ['unavailable'])
