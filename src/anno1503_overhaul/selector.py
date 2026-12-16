"""Installer interface. World-specific choices stay inside Anno."""
from pathlib import Path
import os
import queue
import sys
import threading

from .features import default_catalog
from .profile import load_profile, save_profile, resolve_selection


FOOD06_CHOICE = '0.6 — Tiered diets and household food bar (NEW worlds)'
FOOD05_CHOICE = '0.5 — Preserved diet and legacy combined World profile'


def food_version_for_selection(features, choice):
    """Keep a visible Food version choice separate from legacy feature profiles."""
    from .installer import FOOD05_VERSION, FOOD06_VERSION, InstallerError
    if not features['food_overhaul']:
        return None
    if choice == FOOD06_CHOICE:
        return FOOD06_VERSION
    if choice == FOOD05_CHOICE:
        if features.get('culture_buildings') or features.get('lan_multiplayer'):
            raise InstallerError('Choose Food 0.6 to combine Food with Culture Buildings or Multiplayer.')
        if getattr(sys, 'frozen', False):
            raise InstallerError('Food 0.5 remains a preserved source development profile. Choose Food 0.6 in this Windows installer.')
        if features['world_settings'] and features.get('bug_fixes'):
            raise InstallerError('Preserved Food 0.5 + World Settings does not support Bug Fixes. Choose Food 0.6 or leave Food unchecked.')
        return FOOD05_VERSION
    raise InstallerError('Choose the Food version before checking the installation.')


def _registered_game():
    if os.name != 'nt':
        return ''
    import winreg
    matches = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Ubisoft\Launcher\Installs',
                            0, winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as installs:
            for index in range(winreg.QueryInfoKey(installs)[0]):
                with winreg.OpenKey(installs, winreg.EnumKey(installs, index)) as item:
                    try:
                        folder = Path(winreg.QueryValueEx(item, 'InstallDir')[0])
                        if (folder / 'Anno1503.exe').is_file():
                            matches.append(folder)
                    except OSError:
                        pass
    except OSError:
        pass
    return str(matches[0]) if len(matches) == 1 else ''


def main():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from . import installer

    root = tk.Tk()
    root.title('Anno 1503 Grand Overhaul — Beta Setup')
    root.geometry('900x960')
    root.minsize(820, 905)
    panel = ttk.Frame(root, padding=22)
    panel.pack(fill='both', expand=True)
    ttk.Label(panel, text='Anno 1503 Grand Overhaul', font=('Segoe UI', 19, 'bold')).pack(anchor='w')
    ttk.Label(panel, text='Choose your features. Setup creates a separate game copy; world options stay inside Anno.',
              wraplength=840).pack(anchor='w', pady=(6, 16))
    catalog = default_catalog()
    source = tk.StringVar(value=_registered_game())
    from .beta_paths import default_game_copy
    target = tk.StringVar(value=str(default_game_copy()))
    provider = tk.StringVar(value='')
    name = tk.StringVar(value='Default')
    food_recipe = tk.StringVar(value='')
    food_note = tk.StringVar(value='Select Food overhaul to choose its version.')
    mode_note = tk.StringVar()
    flags = {f.id: tk.BooleanVar(value=f.default_enabled) for f in catalog.features}
    desktop_shortcut = tk.BooleanVar(value=True)
    mutable, buttons = [], {}
    status = tk.StringVar(value='Choose features, then check the installation.')
    busy, checked = [False], [None]
    events = queue.Queue()

    def choose_folder(var, title):
        selected = filedialog.askdirectory(parent=root, title=title, mustexist=False, initialdir=var.get() or None)
        if selected:
            var.set(selected)

    for label, variable, title in (
        ('Original game folder', source, 'Select the installed Anno 1503 History Edition folder'),
        ('Modded copy folder', target, 'Choose a separate folder for the modded game copy'),
    ):
        row = ttk.Frame(panel)
        row.pack(fill='x', pady=4)
        ttk.Label(row, text=label, width=22).pack(side='left')
        entry = ttk.Entry(row, textvariable=variable)
        entry.pack(side='left', fill='x', expand=True, padx=(0, 8))
        button = ttk.Button(row, text='Browse…', command=lambda v=variable, t=title: choose_folder(v, t))
        button.pack(side='right')
        mutable.extend((entry, button))
    ttk.Label(panel, text='Your original folder, existing backups and saves are preserved. Restore affects the modded copy.',
              foreground='#555555', wraplength=840).pack(anchor='w', pady=(7, 12))
    group = ttk.LabelFrame(panel, text='Features', padding=12)
    group.pack(fill='x')

    def selection():
        return dict(schema_version=1, name=name.get(), features={k: v.get() for k, v in flags.items()})

    def update_buttons():
        can_start = False
        if not busy[0]:
            if flags['lan_multiplayer'].get() and not getattr(sys, 'frozen', False):
                mode_note.set('Source Setup can prepare files. Launching Multiplayer requires the packaged Windows Setup.')
            else:
                mode_note.set('Enable Multiplayer to choose either mode inside Anno. World Settings applies to both.')
            try:
                info = installer.inspect_copy(Path(target.get()))
                record = info['installation']
                route = installer.installed_launch_kind(record)
                can_start = info['phase'] == 'installed' and route is not None
                if can_start and record['profile']['features'].get('lan_multiplayer'):
                    if record.get('launch_mode') == 'singleplayer':
                        mode_note.set('This older copy starts single-player only. Restore and reinstall to use both modes in one launch.')
                    elif not record.get('launcher_runtime'):
                        can_start = False
                        mode_note.set('This source installation has no multiplayer worker. Restore and reinstall with Windows Setup.')
                    elif route == 'unified':
                        mode_note.set('Start Anno opens the game menu with World Settings available in both modes.')
            except Exception:
                pass
        for key, button in buttons.items():
            disabled = (busy[0] or (key == 'install' and checked[0] is None)
                        or (key == 'start' and not can_start))
            button.state(['disabled'] if disabled else ['!disabled'])
        food_combo.state(['disabled'] if busy[0] or not flags['food_overhaul'].get() else ['!disabled'])

    def refresh(*_):
        checked[0] = None
        if flags['food_overhaul'].get() and not food_recipe.get():
            food_recipe.set(FOOD06_CHOICE)
        if not busy[0]:
            try:
                selected_food = food_version_for_selection(selection()['features'], food_recipe.get())
                if selected_food == installer.FOOD06_VERSION:
                    mode = 'Food + World Settings' if flags['world_settings'].get() else 'Food only'
                    food_note.set('Food 0.6 — ' + mode + ': start a NEW endless world. Food 0.5 saves are not migrated.')
                elif selected_food == installer.FOOD05_VERSION:
                    food_note.set('Food 0.5 keeps its preserved diet and separate legacy World Settings development profile.')
                else:
                    food_note.set('Select Food overhaul to choose its version.')
                status.set('Choose features and the Food version, then check the installation.')
            except installer.InstallerError as exc:
                food_note.set(str(exc))
                status.set('Choose a compatible Food version before checking the installation.')
            update_buttons()

    for key, description in (
        ('world_settings', 'Inspect islands, balance starts and resources, and choose your world options inside Anno.'),
        ('food_overhaul', 'Experimental food economy overhaul. Choose the version below; leave unchecked for the standard food economy.'),
    ):
        check = ttk.Checkbutton(group, text=catalog[key].name, variable=flags[key], command=refresh)
        check.pack(anchor='w', pady=(2, 0))
        mutable.append(check)
        ttk.Label(group, text=description, foreground='#555555', wraplength=790).pack(anchor='w', padx=24, pady=(3, 9))
    food_row = ttk.Frame(group)
    food_row.pack(fill='x', padx=24, pady=(0, 4))
    ttk.Label(food_row, text='Food version', width=15).pack(side='left')
    food_combo = ttk.Combobox(food_row, textvariable=food_recipe, state='readonly',
                               values=(FOOD06_CHOICE,) if getattr(sys, 'frozen', False) else (FOOD06_CHOICE, FOOD05_CHOICE))
    food_combo.pack(side='left', fill='x', expand=True)
    mutable.append(food_combo)
    ttk.Label(group, textvariable=food_note, foreground='#555555', wraplength=790).pack(anchor='w', padx=24, pady=(0, 6))
    bug_fixes = catalog['bug_fixes']
    bug_check = ttk.Checkbutton(group, text=bug_fixes.name, variable=flags[bug_fixes.id], command=refresh)
    bug_check.pack(anchor='w', pady=(2, 0))
    mutable.append(bug_check)
    ttk.Label(group, text=bug_fixes.description, foreground='#555555', wraplength=790).pack(anchor='w', padx=24, pady=(3, 2))
    for key in ('culture_buildings', 'lan_multiplayer'):
        feature = catalog[key]
        check = ttk.Checkbutton(group, text=feature.name, variable=flags[key], command=refresh)
        check.pack(anchor='w', pady=(2, 0))
        mutable.append(check)
        ttk.Label(group, text=feature.description, foreground='#555555', wraplength=790).pack(
            anchor='w', padx=24, pady=(3, 2))
    ttk.Label(group, textvariable=mode_note,
              wraplength=790).pack(anchor='w', pady=(1, 3))
    shortcut_choice = ttk.Checkbutton(panel, text='Create a desktop shortcut for World Settings', variable=desktop_shortcut)
    shortcut_choice.pack(anchor='w', pady=(6, 0))
    mutable.append(shortcut_choice)
    ttk.Label(panel, text='Planned: better AI and Knowledge overhaul.',
              foreground='#555555').pack(anchor='w', pady=(12, 8))
    advanced = ttk.Frame(panel)
    advanced_visible = [False]

    def toggle_advanced():
        advanced_visible[0] = not advanced_visible[0]
        if advanced_visible[0]:
            advanced.pack(fill='x', pady=(0, 8), before=profile_row)
            root.geometry('900x1050')
        else:
            advanced.pack_forget()
            root.geometry('900x960')

    ttk.Button(panel, text='Advanced: existing development files', command=toggle_advanced).pack(anchor='w', pady=(0, 6))
    ttk.Label(advanced, text='Only for preserved development/combined installations. Beta World Settings prepares its own files.',
              wraplength=790).pack(anchor='w')
    advanced_row = ttk.Frame(advanced)
    advanced_row.pack(fill='x', pady=4)
    advanced_entry = ttk.Entry(advanced_row, textvariable=provider)
    advanced_entry.pack(side='left', fill='x', expand=True, padx=(0, 8))
    advanced_browse = ttk.Button(advanced_row, text='Browse…', command=lambda: choose_folder(provider, 'Select preserved development files'))
    advanced_browse.pack(side='right')
    mutable.extend((advanced_entry, advanced_browse))
    row = ttk.Frame(panel)
    profile_row = row
    row.pack(fill='x', pady=(0, 12))
    ttk.Label(row, text='Profile name', width=22).pack(side='left')
    entry = ttk.Entry(row, textvariable=name)
    entry.pack(side='left', fill='x', expand=True)
    mutable.append(entry)

    def open_profile():
        file = filedialog.askopenfilename(parent=root, title='Open feature profile', filetypes=[('Feature profiles', '*.json')])
        if file:
            try:
                value = load_profile(file, catalog)
                name.set(value['name'])
                for key, var in flags.items():
                    var.set(value['features'][key])
                refresh()
                status.set('Profile opened. Confirm the Food version separately before checking the installation.')
            except Exception as exc:
                messagebox.showerror('Cannot open profile', str(exc), parent=root)

    def save():
        try:
            value = resolve_selection(selection(), catalog, auto_enable_dependencies=True)
            folder = installer.REPO / 'profiles'
            folder.mkdir(exist_ok=True)
            file = filedialog.asksaveasfilename(parent=root, title='Save feature profile', initialdir=folder,
                                              initialfile='default.json', defaultextension='.json',
                                              filetypes=[('Feature profiles', '*.json')])
            if file:
                save_profile(file, value, catalog, overwrite=Path(file).exists())
                status.set('Feature choices saved. The Food version is chosen separately in Setup.')
        except Exception as exc:
            messagebox.showerror('Cannot save profile', str(exc), parent=root)
    for label, command in (('Open profile', open_profile), ('Save profile', save)):
        button = ttk.Button(row, text=label, command=command)
        button.pack(side='left', padx=(8, 0))
        mutable.append(button)
    summary = tk.Text(panel, height=5, wrap='word', state='disabled', font=('Segoe UI', 10),
                      relief='solid', borderwidth=1, padx=10, pady=8)
    summary.pack(fill='both', expand=True)

    def show_summary(value):
        summary.configure(state='normal')
        summary.delete('1.0', 'end')
        summary.insert('1.0', value)
        summary.configure(state='disabled')
    show_summary('Check installation prepares a plan before any game files change.\n'
                 'Restore returns this installer’s copy to verified original game files and keeps restoration backups.\n'
                 'Restore before changing installed features.')
    ttk.Label(panel, textvariable=status, wraplength=840).pack(anchor='w', pady=(12, 6))
    bar = ttk.Progressbar(panel, mode='indeterminate')
    bar.pack(fill='x', pady=(0, 10))

    def run(kind):
        if busy[0]:
            return
        if not target.get().strip() or (kind in {'check', 'install'} and not source.get().strip()):
            messagebox.showerror('Choose game folders', 'Choose the required game folders first.', parent=root)
            return
        values = (Path(source.get()), Path(target.get()), selection(), Path(provider.get()) if provider.get().strip() else None)
        try:
            requested_food = food_version_for_selection(values[2]['features'], food_recipe.get()) if kind in {'check', 'install'} else None
        except installer.InstallerError as exc:
            messagebox.showerror('Choose Food version', str(exc), parent=root)
            return
        plan = checked[0]
        want_shortcut = desktop_shortcut.get()
        busy[0] = True
        for widget in mutable:
            widget.state(['disabled'])
        update_buttons()
        bar.start(16)
        status.set('Working…')
        def worker():
            progress = lambda message: events.put(('progress', str(message)))
            try:
                if kind == 'check':
                    result = installer.check_install(*values[:3], baseline_dir=values[3], progress=progress,
                                                       food_version=requested_food)
                elif kind == 'install':
                    if plan is None:
                        raise installer.InstallerError('Check the installation first.')
                    result = installer.install(*values[:3], package=Path(plan['package_root']), progress=progress,
                                                 food_version=requested_food)
                    if (want_shortcut and result['profile']['features']['world_settings']
                            and (result.get('launch_mode') != 'unified' or result.get('launcher_runtime'))):
                        try:
                            result['desktop_shortcut'] = installer.create_world_shortcut(values[1])
                        except Exception:
                            result['shortcut_note'] = 'The game is installed. The desktop shortcut could not be created. Use Start Anno here.'
                elif kind == 'restore':
                    result = installer.restore(values[1], progress=progress)
                else:
                    installer.launch_installed_game(values[1], progress=progress)
                    result = {'launched': True}
                events.put(('done', (kind, result)))
            except Exception as exc:
                events.put(('error', str(exc)))
        threading.Thread(target=worker, daemon=False).start()

    row = ttk.Frame(panel)
    row.pack(fill='x')
    for key, label in (('check', 'Check installation'), ('install', 'Install selected features'),
                       ('restore', 'Restore original game'), ('start', 'Start Anno')):
        button = ttk.Button(row, text=label, command=lambda k=key: run(k))
        button.pack(side='left', padx=(0, 7))
        buttons[key] = button

    def poll():
        last_progress = None
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == 'progress':
                    last_progress = value
                    continue
                busy[0] = False
                bar.stop()
                for widget in mutable:
                    widget.state(['!disabled'])
                if kind == 'error':
                    checked[0] = None
                    status.set('The operation could not finish. See the details above.')
                    show_summary(value)
                else:
                    operation, result = value
                    if operation == 'check':
                        checked[0] = result
                        features = ', '.join(catalog[k].name for k, v in result['profile']['features'].items() if v)
                        action = (f"Create a separate copy ({result['copy_bytes'] / 1024**3:.2f} GB)." if result['creates_copy']
                                  else 'Use the restored original-game copy.')
                        if result.get('launch_mode') == 'unified':
                            action += '\nThis copy includes World Settings for both single-player and multiplayer.'
                        show_summary(f"Ready to install: {features}\n{action}\nDestination: {result['copy_root']}\n"
                                     'Restoration baseline: verified original game. Original installation unchanged.' +
                                     ('\nFood version: ' + result['food_version'] if result.get('food_version') else '') +
                                     ('\nStart a NEW endless world. Food 0.5 saves are not migrated.' if result.get('new_world_required') else ''))
                        status.set('Checks passed. Ready to install selected features.')
                    else:
                        checked[0] = None
                        status.set({'install': 'Installation complete.', 'restore': 'Original game files restored. Backups retained.',
                                    'start': 'Anno startup requested.'}[operation])
                        if operation == 'install':
                            if result['profile']['features'].get('lan_multiplayer') and not result.get('launcher_runtime'):
                                launch_note = 'Source files prepared. Use the packaged Windows Setup for a playable Multiplayer installation.'
                            elif result['profile']['features'].get('lan_multiplayer'):
                                launch_note = 'Use Start Anno, then choose single-player or multiplayer from the game menu.'
                            elif result.get('food_version') == installer.FOOD06_VERSION:
                                mode = 'Food 0.6 + World Settings' if result['profile']['features']['world_settings'] else 'Food 0.6'
                                launch_note = 'Use Start Anno for this ' + mode + ' copy.'
                            elif result['profile']['features']['world_settings']:
                                launch_note = 'Use Start Anno and choose your world options in the game.'
                            elif result['profile']['features']['food_overhaul']:
                                launch_note = 'Food 0.5 files are ready. Automatic Food 0.5 startup is not available here; use its existing known-working startup instructions.'
                            else:
                                launch_note = 'Use Start Anno to launch this copy.'
                            show_summary('Selected features installed in:\n' + result['copy_root'] + '\n' + launch_note +
                                         ('\nFood version: ' + result['food_version'] if result.get('food_version') else '') +
                                         ('\nStart a NEW endless world. Food 0.5 saves are not migrated.' if result.get('new_world_required') else '') +
                                         '\nRestore before changing installed features.' +
                                         ('\nDesktop shortcut: ' + result['desktop_shortcut']['path'] if result.get('desktop_shortcut') else '') +
                                         ('\n' + result['shortcut_note'] if result.get('shortcut_note') else ''))
                        elif operation == 'restore':
                            show_summary('Verified original game files restored in:\n' + result['copy_root'] +
                                         '\nSaves and backups preserved. Huge-world saves still require World Settings.')
                last_progress = None
                update_buttons()
        except queue.Empty:
            pass
        if last_progress is not None and busy[0]:
            status.set(last_progress)
        root.after(100, poll)

    def close():
        if busy[0]:
            status.set('Please wait for the current operation to finish before closing the installer.')
        else:
            root.destroy()
    for variable in (source, target, provider, name, food_recipe):
        variable.trace_add('write', refresh)
    root.protocol('WM_DELETE_WINDOW', close)
    refresh()
    root.after(100, poll)
    root.mainloop()
