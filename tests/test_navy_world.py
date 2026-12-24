"""The optional combined runtime must never change the normal World chart."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from navy_fixture import fixture_compiler

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul import navy_world as nw
from anno1503_overhaul.filesystem import COPY_MARKER
from anno1503_overhaul.world_options import PRIVATE, authored, generator_id


def sources():
    return {PRIVATE + name: authored(name) for name in (
        'start_visibility_runtime.inc', 'start_visibility_vision.inc',
        'start_visibility_chart.h', 'start_visibility_chart.inc', 'start_visibility_map_refresh.inc')}


class NavyWorldTests(unittest.TestCase):
    def test_existing_copy_and_unreviewed_runtime_stop_before_cloning(self):
        with tempfile.TemporaryDirectory() as name, patch.object(nw.navy, 'build') as clone:
            root = Path(name)
            with patch.object(nw, '_candidate', return_value=(b'unknown', b'', {}, {})) as compile_profile:
                with self.assertRaisesRegex(ValueError, 'new folder'):
                    nw.build(root, root)
                compile_profile.assert_not_called()
                with self.assertRaisesRegex(ValueError, 'Unreviewed Navy'):
                    nw.build(root, root / 'combined')
                clone.assert_not_called()

    def test_only_new_copy_receives_private_files_and_verified_marker(self):
        def clone(source, folder, compiler):
            folder.mkdir()
            marker = dict(schema=1, managed_copy=True, source_root=str(source),
                          copy_root=str(folder), phase='installed', navy=nw.navy.VERSION)
            (folder / COPY_MARKER).write_text(json.dumps(marker))
            return folder

        payload = (b'runtime', b'plan', {'assets/WorldSettingsIslands/map.scp': b'island'},
                   {'CompLogic.dll': b'policy'})
        with tempfile.TemporaryDirectory() as name, patch.object(nw.navy, 'build', clone), \
                patch.object(nw, '_candidate', return_value=payload), \
                patch.object(nw, 'RUNTIME_SHA256', nw.base._sha(payload[0])), \
                patch.object(nw, 'verify', side_effect=lambda folder: folder):
            stock, combined = Path(name).resolve() / 'reference', Path(name).resolve() / 'combined'
            stock.mkdir()
            self.assertEqual(nw.build(stock, combined), combined)
            self.assertEqual(list(stock.iterdir()), [])
            marker = nw.read_copy_marker(combined)
            self.assertEqual((marker['phase'], marker['navy_world']), ('installed', nw.navy.VERSION))
            self.assertEqual((combined / nw.PACKAGE / nw.RUNTIME).read_bytes(), b'runtime')
            self.assertEqual((combined / nw.PACKAGE / nw.PLAN).read_bytes(), b'plan')
            self.assertEqual((combined / 'WorldSettingsAI/CompLogic.dll').read_bytes(), b'policy')
            self.assertEqual((combined / 'WorldSettingsIslands/map.scp').read_bytes(), b'island')
            self.assertEqual((combined / nw.PACKAGE / nw.SPEC).read_bytes(), nw._specification(payload[2]))

    def test_navy_host_keeps_stock_plan_and_private_ai(self):
        spec = json.loads(nw._specification({}))
        self.assertNotEqual(nw.DEFAULT, nw.navy.DEFAULT)
        self.assertEqual(spec['expanded_engine_plan_sha256'], nw.base.WORLD_ONLY_ENGINE_PLAN_SHA256)
        self.assertEqual(spec['expanded_engine_patch_count'], 173)
        self.assertEqual(spec['private_native_sha256'],
                         {'WorldSettingsAI/' + k: v for k, v in nw.beta_inputs._CURRENT_AI.items()})
        self.assertEqual(set(nw.navy.IMPORTS), {'View.dll', 'AnnoScene.dll', 'AnnoWelt.dll'})
        for name, digest in nw.navy.EXPECTED.items():
            self.assertEqual(spec['native_sha256'][name], digest)
            self.assertNotEqual(nw.base.STOCK_SHA256.get(name), digest)
        self.assertEqual(spec['native_sha256']['AnnoDisplay.dll'], nw.options.DISPLAY_SHA256)

    def test_combined_native_preimages(self):
        stock = nw.navy.DEFAULT.with_name('Grand Overhaul')
        if not all((stock / name).is_file() for name in nw._host()):
            self.skipTest('The optional stock HE reference copy is unavailable.')
        original = nw._original_sources()
        assets, ai, proofs = nw._payloads(stock)
        with tempfile.TemporaryDirectory() as name:
            work = Path(name)
            nw._write(work, assets)
            files, proof = nw.options._derive_sources_exact('world-only', original, stock,
                asset_root=work / 'assets', activity_inputs=(ai, proofs))
            nw.options.stage_endless_routes(files)
            nw._verify_host(stock, work / 'host', original, files, proof)
            for name, digest in nw.navy.EXPECTED.items():
                self.assertIn(nw.base._c_digest(digest), files[nw.PINS])
                if name in nw.navy.IMPORTS:
                    self.assertNotIn(nw.base._c_digest(nw.base.STOCK_SHA256[name]), files[nw.PINS])

    def test_isolated_ship_only_chart(self):
        files = sources()
        original = dict(files)
        nw._chart_sources(files)
        self.assertEqual(original, sources())
        self.assertEqual(generator_id(), nw.options.PINNED_GENERATOR)
        chart = files[PRIVATE + 'start_visibility_chart.inc']
        self.assertEqual(chart.count(b'c->vision[n].radius)'), 2)
        vision = files[PRIVATE + 'start_visibility_vision.inc']
        self.assertIn(b'if(c->view.map==0)', vision)
        self.assertEqual(vision.count(b'wsNavyChartRadius(object)'), 1)
        self.assertIn(b'WSVisibilityVisionSource source={.radius=WS_VISIBILITY_SIGHT_RADIUS}', vision)
        self.assertIn(b's->top=s->bottom=z;s->radius=WS_VISIBILITY_SIGHT_RADIUS;', vision)
        self.assertIn(b'#define WS_VISIBILITY_SIGHT_RADIUS 48.0f', files[PRIVATE + 'start_visibility_runtime.inc'])
        self.assertIn(b's->radius*s->radius', vision)
        self.assertIn(b's->radius*s->radius', chart)
        self.assertIn(b'(s->left-s->radius)', chart)
        self.assertIn(b'(s->bottom+s->radius)', chart)
        self.assertEqual(files[PRIVATE + 'start_visibility_map_refresh.inc'].count(b's->radius'), 4)
        with self.assertRaises(nw.base.RuntimeBuildError):
            nw._chart_sources(files)

    def test_chart_radii_persistence_and_strict_sight(self):
        cc = fixture_compiler()
        files = sources()
        nw._chart_sources(files)
        vision = files[PRIVATE + 'start_visibility_vision.inc']
        sight = vision[vision.index(b'static int wsVisibilityInSight('):
                       vision.index(b'static const WSVisibilityIsland*wsVisibilityIslandAt(')]
        chart = files[PRIVATE + 'start_visibility_chart.inc']
        sight += chart[chart.index(b'static int wsChartSeenBox('):chart.index(b'static int wsChartFigureShape(')]
        refresh = files[PRIVATE + 'start_visibility_map_refresh.inc']
        sight += refresh[refresh.index(b'static int32_t wsVisibilityClampCoordinate('):
                         refresh.index(b'static int wsVisibilityMapMemoMatches(')]
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            for item in ('start_visibility_chart.h', 'navy_observer.inc'):
                (folder / item).write_bytes(files[PRIVATE + item])
            (folder / 'sight.inc').write_bytes(sight)
            (folder / 'check.c').write_text(FIXTURE)
            exe = folder / 'check.exe'
            subprocess.run([*cc, '-std=c11', '-O2', '-Werror', '-Wall', '-Wextra',
                            'check.c', '-o', exe], cwd=folder, check=True, timeout=120)
            subprocess.run([exe], cwd=folder, check=True, timeout=30)


FIXTURE = r"""
#undef NDEBUG
#include "start_visibility_chart.h"
#include <assert.h>

#define WS_VISIBILITY_SHIP_LIMIT 512
#define WS_VISIBILITY_SIGHT_RADIUS 48.0f
typedef struct { float left, top, right, bottom, radius; } WSVisibilityVisionSource;
typedef struct { int enemy; uint32_t width,height; } WSVisibilityWorld;
typedef struct {
    WSVisibilityWorld view;
    WSVisibilityVisionSource vision[2];
    unsigned visionCount;
} WSVisibilityDrawContext;
#define wsVisibilityPointValid(v,x,z) ((x)>=0 && (z)>=0 && (x)<256 && (z)<256)
typedef void *HMODULE;
static unsigned test_radius(void *hull) { return *(unsigned *)hull; }
static int available;
#define GetModuleHandleW(name) (available ? (void *)&available : NULL)
#define GetProcAddress(module,name) test_radius
static void *InterlockedCompareExchangePointer(void *volatile *dst,void *v,void *match) {
    void *prior=*dst;
    if(prior==match) *dst=v;
    return prior;
}
#include "navy_observer.inc"
#include "sight.inc"

int main(void) {
    unsigned char guid[16]={1};
    unsigned r=72;
    assert(wsNavyChartRadius(&r)==48);
    available=1;
    r=255;
    assert(wsNavyChartRadius(&r)==48);
    for(r=48;r<=72;r+=8) {
        WSVisibilityDrawContext c={0};
        c.visionCount=1;
        c.view.width=c.view.height=256;
        c.vision[0]=(WSVisibilityVisionSource){128,128,128,128,wsNavyChartRadius(&r)};
        assert(c.vision[0].radius==r);
        WSChartCore chart={0},loaded={0};
        assert(wsChartCoreNew(&chart,256,256,0,0x1000,guid));
        assert(wsChartCoreMark(&chart,128,128,128,128,c.vision[0].radius));
        assert(wsChartCorePoint(&chart,128+r,128));
        assert(!wsChartCorePoint(&chart,128+r+8,128));
        assert(!wsChartCorePoint(&chart,128+r,128+r));
        assert(wsVisibilityInSight(&c,176,128));
        assert(wsVisibilityInSight(&c,128+r,128));
        assert(!wsVisibilityInSight(&c,128+r+0.25f,128));
        assert(!wsVisibilityInSight(&c,128+r,129));
        assert(wsChartSeenBox(&c,128+r,128,132+r,132));
        assert(!wsChartSeenBox(&c,129+r,128,133+r,132));
        int32_t box[4]={0};
        wsVisibilityUnionVision(box,c.vision,&c.view);
        assert(box[0]==128-(int)r && box[1]==128-(int)r);
        assert(box[2]==129+(int)r && box[3]==129+(int)r);
        unsigned char *blob=0;
        uint32_t size=0;
        assert(wsChartCoreEncode(&chart,&blob,&size,0,0));
        assert(wsChartCoreDecode(blob,size,&loaded,0,0));
        free(blob);
        c.visionCount=2;
        c.vision[1]=(WSVisibilityVisionSource){24,24,24,24,48};
        assert(!wsVisibilityInSight(&c,73,24));
        c.vision[0].radius=48; /* transfer to another ship */
        c.vision[1].radius=(float)r;
        assert(!wsVisibilityInSight(&c,177,128));
        assert(!wsChartSeenBox(&c,177,128,178,129));
        assert(wsVisibilityInSight(&c,24+r,24));
        assert(!wsVisibilityInSight(&c,25+r,24));
        assert(wsChartCoreMark(&loaded,128,128,128,128,c.vision[0].radius));
        assert(wsChartCorePoint(&loaded,128+r,128));
        assert(wsChartCoreMark(&loaded,0,0,0,0,(float)r));
        assert(wsChartCoreMark(&loaded,255,255,255,255,(float)r));
        wsChartCoreFree(&loaded);
        wsChartCoreFree(&chart);
    }
    return 0;
}
"""
