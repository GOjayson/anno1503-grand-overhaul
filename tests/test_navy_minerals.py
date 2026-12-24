"""Exercise Survey against HE's mineral properties, events, draw gate and saves."""
import struct
import unittest

if __package__:
    from . import test_navy_save as he
else:
    import test_navy_save as he


class MineralDiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # This fixture checks both stock module hashes before mapping either
        # image for replay. It also supplies HE's two stream interfaces.
        he.NavySaveTests.setUpClass()

    def survey(self, game, island, ore):
        # A ship at sea, one uncontacted island, a gold deposit 56 tiles
        # away. Only list traversal and the UI receiving the event are
        # doubled. HE's occurrence properties and World +1a8 still execute.
        table, deposits, service = (he.STOP + n for n in (0x11000, 0x11300, 0x11500))
        game.put(he.SCENE + 0x1d8, "II", 512, 512)
        game.put(he.SCENE + 0x210, "Q", table)
        game.put(table, "QQ", he.WORLD + 0xfdbc0, he.OWNER)
        game.put(he.SCENE + 0x6640, "Q", island)
        game.put(island + 8, "4H", 128, 80, 80, 80)
        game.put(island + 0x48, "Q", deposits)
        game.put(deposits, "Q", he.WORLD + 0xf42f8)
        game.put(deposits + 0x58, "Q", island)
        game.stub(he.WORLD + 0x5b340, lambda obj, x, z, _: ore if (obj, x, z) == (deposits, 128, 80) else 0)
        game.stub(he.WORLD + 0x5b6c0, lambda *_: 0)
        game.put(ore + 0x20, "3f", 156, 4, 100)
        game.put(he.SCENE + 0x7048, "Q", service)
        game.put(service, "Q", service + 0x100)
        game.put(service + 0x1b8, "Q", service + 0x200)
        events = []

        def notify(obj, event, point, group):
            rsp = game.vm.reg_read(game.x.UC_X86_REG_RSP)
            pos = struct.unpack("<3f", game.vm.mem_read(point, 12))
            args = tuple(game.get(rsp + offset, "I") for offset in (0x28, 0x30, 0x38))
            events.append((obj, event, pos, group, args))

        game.stub(service + 0x200, notify)
        tick = game.exports["survey_tick"]
        game.put(he.SHIP + 0x28, "3f", 100, 1, 100)
        game.call(tick, he.SHIP)
        self.assertEqual(game.get(ore + 0x3c, "I"), 8)  # no captain
        skills = (1 << 26) | (1 << 28) | (1 << 29)  # Lookout, Charts, Survey
        game.vm.mem_write(he.CAREER, he.captain_record(3, 600, skills))
        self.assertEqual(game.call(game.exports["assign_record"], he.SHIP, he.CAREER), 1)
        game.put(he.SHIP + 0x28, "f", 99)
        game.call(tick, he.SHIP)
        self.assertEqual(game.get(ore + 0x3c, "I"), 8)  # outside Survey range
        self.assertFalse(events)
        game.put(he.SHIP + 0x28, "f", 100)
        game.call(tick, he.SHIP)
        game.call(tick, he.SHIP)
        self.assertEqual(events, [(service, 16, (156, 0, 100), 9, (0, 0, 255))])
        self.assertEqual(game.get(island + 0x12e, "H"), 0)

    def test_native_ore_discovery_is_per_viewer_and_survives_reload(self):
        for direct in (False, True):
            with self.subTest(file_stream=direct):
                game = he.NavySaveTests()
                game.machine(direct=direct)
                ore, island, renderer = (he.STOP + n for n in (0x10000, 0x10400, 0x10800))
                game.vm.mem_map(ore, 0x4000)  # includes the normal world's +6ee9 mode byte
                vtable = he.WORLD + 0xf58e8
                definition = ore + 0x100
                game.put(definition, "QI", he.GAME + 0x21038, 1561)
                game.put(ore, "QQQ", vtable, definition, island)
                game.put(island, "Q", he.WORLD + 0xf2da8)
                game.put(island + 0x38, "Q", he.SCENE)
                game.put(ore + 0x38, "II", 300 * 256, 1 << 3)

                def invoke(slot, *args):
                    return game.call(game.get(vtable + slot, "Q"), ore, *args)

                # Only the renderer's viewer index and the actual sprite
                # submission are doubles. HE decides when to submit.
                game.put(renderer, "Q", renderer + 0x100)
                game.put(renderer + 0x100 + 0x1b8, "Q", renderer + 0x300)
                game.stub(renderer + 0x300, lambda *_: viewer)
                drawn = []
                game.stub(he.WORLD + 0x72460, lambda actor, *_: drawn.append((actor, viewer)))

                for viewer in (0, 3):
                    invoke(0x100, 0, renderer, 0)
                self.assertEqual(drawn, [(ore, 3)])
                self.assertEqual(invoke(0xf8, 0), 8)
                self.survey(game, island, ore)
                self.assertEqual(invoke(0xf8, 0), 9)
                viewer = 0
                invoke(0x100, 0, renderer, 0)
                self.assertEqual(drawn[-1], (ore, 0))
                self.assertEqual(invoke(0xd8, he.STREAM, 0, he.COUNT), 1)
                self.assertEqual(game.data.getvalue(), struct.pack("<II", 300, 9))

                game.put(ore + 0x38, "II", 0, 0)
                game.data.seek(0)
                self.assertEqual(invoke(0xd0, he.STREAM, 0, 8, he.COUNT), 1)
                self.assertEqual(invoke(0xf8, 0), 9)
                self.assertEqual(invoke(0x118, 0), 300 * 256)
                drawn.clear()
                for viewer in (0, 1, 3):
                    invoke(0x100, 0, renderer, 0)
                self.assertEqual(drawn, [(ore, 0), (ore, 3)])
