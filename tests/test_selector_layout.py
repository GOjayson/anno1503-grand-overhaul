"""Exercise Setup layout in an invisible Tk window with simulated work areas."""
from contextlib import contextmanager
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul import alcohol, beta_paths, installer, navy, selector


WORK_AREAS = ((1024, 768, 1), (960, 540, 2), (800, 520, 1.5), (800, 520, 2))
ACTIONS = ('Check installation', 'Install selected features', 'Restore original game', 'Start Anno')


def descendants(parent):
    for widget in parent.winfo_children():
        yield widget
        yield from descendants(widget)


class SelectorLayout(unittest.TestCase):
    def test_initial_window_respects_offset_taskbars_and_short_screens(self):
        for width, height, scale in WORK_AREAS:
            with self.subTest(width=width, height=height, scale=scale):
                w, h, x, y = selector._window_bounds((40, 30, width, height), scale)
                self.assertGreaterEqual(x, 40)
                self.assertGreaterEqual(y, 30)
                self.assertLessEqual(x + w, 40 + width)
                self.assertLessEqual(y + h + 40 * scale, 30 + height)

    @contextmanager
    def setup_window(self, width, height, scale):
        try:
            import tkinter as tk
            from tkinter import font
        except ImportError:
            self.skipTest('Tk is unavailable.')
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest('Tk needs a display for the layout test: ' + str(exc))
        try:
            root.withdraw()
            root.overrideredirect(True)
            root.attributes('-alpha', 0)
            root.tk.call('tk', 'scaling', scale * 96 / 72)
            for name in ('TkDefaultFont', 'TkTextFont'):
                font.nametofont(name).configure(size=9)
            with (patch.object(selector, '_work_area', return_value=(0, 0, width, height)),
                  patch.object(selector, '_registered_game', return_value='original'),
                  patch.object(beta_paths, 'default_game_copy', return_value=Path('copy')),
                  patch.object(installer, 'inspect_copy', return_value={'installation': None})):
                selector._build_interface(root)
                root.geometry('+30000+30000')
                root.deiconify()
                root.update()
                widgets = list(descendants(root))
                buttons = {w.cget('text'): w for w in widgets if w.winfo_class() == 'TButton'}
                canvas = next(w for w in widgets if isinstance(w, tk.Canvas))
                summary = next(w for w in widgets if isinstance(w, tk.Text))
                yield root, buttons, canvas, summary
        finally:
            for job in root.tk.call('after', 'info'):
                root.after_cancel(job)
            root.destroy()

    def assert_visible(self, widget, container):
        self.assertTrue(widget.winfo_ismapped())
        x = widget.winfo_rootx() - container.winfo_rootx()
        y = widget.winfo_rooty() - container.winfo_rooty()
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + widget.winfo_width(), container.winfo_width())
        self.assertLessEqual(y + widget.winfo_height(), container.winfo_height())

    def test_action_labels_and_details_fit_even_with_advanced_expanded(self):
        for width, height, scale in WORK_AREAS:
            with self.subTest(width=width, height=height, scale=scale), self.setup_window(width, height, scale) as ui:
                root, buttons, canvas, summary = ui
                size = root.geometry()
                advanced = buttons['Advanced: existing development files']
                for _ in range(2):
                    self.assert_visible(summary, root)
                    self.assertGreaterEqual(canvas.winfo_height(), buttons[ACTIONS[0]].winfo_reqheight())
                    for caption in ACTIONS:
                        button = buttons[caption]
                        self.assert_visible(button, root)
                        self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())
                        self.assertGreaterEqual(button.winfo_height(), button.winfo_reqheight())
                    advanced.invoke()
                    root.update()
                    self.assertEqual(root.geometry(), size)

    def test_scroll_wheel_focus_and_resize_keep_controls_reachable(self):
        with self.setup_window(800, 520, 2) as (root, buttons, canvas, _):
            canvas.event_generate('<MouseWheel>', delta=-120)
            root.update()
            self.assertGreater(canvas.yview()[0], 0)
            for control in (buttons['Save profile'], next(w for w in descendants(canvas) if w.winfo_class() == 'TEntry')):
                control.event_generate('<FocusIn>')
                root.update()
                self.assert_visible(control, canvas)
            for size in ('1200x720', '580x420'):
                root.geometry(size)
                root.update()
                for caption in ACTIONS:
                    self.assert_visible(buttons[caption], root)

    def test_source_and_packaged_setup_use_current_food_without_a_version_picker(self):
        def result(source, target, profile, **options):
            return dict(profile=profile, copy_root=str(target), package_root='prepared',
                        alcohol_version=alcohol.VERSION if profile['features']['food_overhaul'] else None,
                        creates_copy=False, food_version=options.get('food_version'))

        for packaged in (False, True):
            with (self.subTest(packaged=packaged), patch.object(sys, 'frozen', packaged, create=True),
                  self.setup_window(1024, 768, 1) as (root, buttons, _, summary),
                  patch.object(installer, 'check_install', side_effect=result) as check,
                  patch.object(installer, 'install', side_effect=result) as install,
                  patch.object(installer, 'create_world_shortcut', return_value={'path': 'shortcut'})):
                food = next(w for w in descendants(root)
                            if w.winfo_class() == 'TCheckbutton' and w.cget('text') == 'Food overhaul')
                self.assertFalse(food.instate(['selected']))
                for enabled in (True, False):
                    food.invoke()
                    root.update()
                    self.assertEqual(food.instate(['selected']), enabled)
                    self.assertFalse(any(w.winfo_class() in ('TCombobox', 'TRadiobutton')
                                         for w in descendants(food.master)))
                    for caption, api in zip(ACTIONS[:2], (check, install)):
                        self.assertFalse(buttons[caption].instate(['disabled']))
                        buttons[caption].invoke()
                        deadline = time.monotonic() + 3
                        while buttons[ACTIONS[0]].instate(['disabled']) and time.monotonic() < deadline:
                            root.update()
                            time.sleep(0.01)
                        self.assertFalse(buttons[ACTIONS[0]].instate(['disabled']), summary.get('1.0', 'end'))
                        api.assert_called_once()
                        self.assertEqual(api.call_args.args[2]['features']['food_overhaul'], enabled)
                        self.assertNotIn('alcohol', api.call_args.kwargs)
                        self.assertEqual('Vodka, Beer and Rum' in summary.get('1.0', 'end'), enabled)
                        self.assertEqual(api.call_args.kwargs['food_version'],
                                         installer.FOOD06_VERSION if enabled else None)
                        api.reset_mock()

    def test_help_option_is_independent_and_reports_page_count(self):
        def result(source, target, profile, **options):
            return dict(profile=profile, copy_root=str(target), package_root='prepared',
                        creates_copy=False, help_pages=10)

        with (self.setup_window(800, 520, 2) as (root, buttons, canvas, summary),
              patch.object(installer, 'check_install', side_effect=result) as check):
            option = next(w for w in descendants(canvas)
                          if w.winfo_class() == 'TCheckbutton' and w.cget('text') == 'In-game help')
            self.assertFalse(option.instate(['selected']))
            option.event_generate('<FocusIn>')
            root.update()
            self.assert_visible(option, canvas)
            option.invoke()
            buttons[ACTIONS[0]].invoke()
            deadline = time.monotonic() + 3
            while buttons[ACTIONS[0]].instate(['disabled']) and time.monotonic() < deadline:
                root.update()
                time.sleep(0.01)
            flags = check.call_args.args[2]['features']
            self.assertEqual({name for name, value in flags.items() if value}, {'world_settings', 'ingame_help'})
            self.assertIn('10 files', summary.get('1.0', 'end'))
            self.assertFalse(buttons[ACTIONS[1]].instate(['disabled']))
            option.invoke()
            self.assertTrue(buttons[ACTIONS[1]].instate(['disabled']))

    def test_navy_selection_round_trip_with_other_mods_and_help(self):
        names = {
            'World Settings': 'world_settings', 'Food overhaul': 'food_overhaul',
            'Bug Fixes': 'bug_fixes', 'Culture Buildings': 'culture_buildings',
            'Local-host multiplayer': 'lan_multiplayer', 'Navy Overhaul': 'navy_overhaul',
            'In-game help': 'ingame_help',
        }

        def result(source, target, profile, **options):
            return dict(profile=profile, copy_root=str(target), package_root='prepared',
                        creates_copy=False, help_pages=18, launch_mode=installer._install_mode(profile['features']),
                        navy_version=navy.VERSION, food_version=options.get('food_version'))

        for packaged, width, height, scale in ((False, 1024, 768, 1), (True, 800, 520, 2)):
            with (self.subTest(packaged=packaged), patch.object(sys, 'frozen', packaged, create=True),
                  self.setup_window(width, height, scale) as (root, buttons, canvas, summary),
                  patch.object(installer, 'check_install', side_effect=result) as check,
                  patch.object(installer, 'install', side_effect=result) as install,
                  patch.object(installer, 'create_world_shortcut', return_value={'path': 'shortcut'})):
                controls = {w.cget('text'): w for w in descendants(canvas) if w.winfo_class() == 'TCheckbutton'}
                for label in names:
                    box = controls[label]
                    box.event_generate('<FocusIn>')
                    root.update()
                    self.assert_visible(box, canvas)
                    self.assertGreaterEqual(box.winfo_width(), box.winfo_reqwidth())
                    self.assertEqual(box.instate(['selected']), label == 'World Settings')
                    if label != 'World Settings':
                        box.invoke()
                        root.update()

                def invoke(caption, api):
                    self.assertFalse(buttons[caption].instate(['disabled']))
                    buttons[caption].invoke()
                    deadline = time.monotonic() + 3
                    while buttons[ACTIONS[0]].instate(['disabled']) and time.monotonic() < deadline:
                        root.update()
                        time.sleep(0.01)
                    self.assertFalse(buttons[ACTIONS[0]].instate(['disabled']), summary.get('1.0', 'end'))
                    api.assert_called_once()
                    actual = api.call_args.args[2]['features']
                    self.assertEqual({key for key, value in actual.items() if value}, set(names.values()))
                    api.reset_mock()

                invoke(ACTIONS[0], check)
                self.assertIn('Navy Overhaul', summary.get('1.0', 'end'))
                self.assertIn('18 files', summary.get('1.0', 'end'))
                controls['Navy Overhaul'].invoke()
                self.assertTrue(buttons[ACTIONS[1]].instate(['disabled']))
                controls['Navy Overhaul'].invoke()
                invoke(ACTIONS[0], check)
                invoke(ACTIONS[1], install)

    def test_long_error_scrolls_independently_of_the_actions(self):
        message = 'Unexpected objective markup\n' + 'Long file path ' * 60
        with (self.setup_window(800, 520, 2) as (root, buttons, _, summary),
              patch.object(installer, 'check_install', side_effect=installer.InstallerError(message))):
            buttons[ACTIONS[0]].invoke()
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline and summary.get('1.0', 'end-1c') != message:
                root.update()
                time.sleep(0.01)
            self.assertEqual(summary.get('1.0', 'end-1c'), message)
            self.assertEqual(summary.yview()[0], 0)
            summary.yview_moveto(1)
            root.update()
            self.assertGreater(summary.yview()[0], 0)
            for caption in ACTIONS:
                self.assert_visible(buttons[caption], root)
