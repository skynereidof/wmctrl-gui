#!/usr/bin/env python3
"""wmctrl-gui — GTK 3 launcher that places application windows with wmctrl."""
import json
import os
import re
import shlex
import shutil
import sys
import subprocess
import threading
import time
from pathlib import Path

import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

APP_DIR = Path.home() / ".config" / "ekranstart"
CONFIG = APP_DIR / "profiles.json"
AUTOSTART_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart"
AUTOSTART_FILE = AUTOSTART_DIR / "wmctrl-gui.desktop"
LEGACY_AUTOSTART_FILE = AUTOSTART_DIR / "ekranstart.desktop"


def run_output(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=4).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def monitors():
    result = []
    for line in run_output(["xrandr", "--listmonitors"]).splitlines()[1:]:
        m = re.search(r"\s+(\S+)\s+(\d+)/(\d+)x(\d+)/(\d+)([+-]\d+)([+-]\d+)\s+(.*)", line)
        if m:
            name, width, _, height, _, x, y, outputs = m.groups()
            result.append((f"{name} — {width}×{height} ({x},{y}) · {outputs}", int(x), int(y), int(width), int(height)))
    if result:
        return result
    for line in run_output(["xrandr"]).splitlines():
        if " connected" in line:
            m = re.search(r"connected(?: primary)?\s+(\d+)x(\d+)([+-]\d+)([+-]\d+)", line)
            if m:
                w, h, x, y = map(int, m.groups())
                result.append((f"{line.split()[0]} — {w}×{h} ({x},{y})", x, y, w, h))
    return result or [("Obszar pulpitu (monitor 1)", 0, 0, 1920, 1080)]


def windows():
    result = []
    for line in run_output(["wmctrl", "-lp"]).splitlines():
        parts = line.split(None, 4)
        if len(parts) == 5:
            result.append((parts[0], parts[4]))
    return result


def load_profiles():
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_profiles(data):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class WmctrlGui(Gtk.Window):
    def __init__(self):
        super().__init__(title="wmctrl-gui")
        self.set_border_width(20)
        self.set_default_size(620, 480)
        self.set_resizable(True)
        self.apps = sorted((a for a in Gio.AppInfo.get_all() if a.should_show()), key=lambda a: a.get_display_name().casefold())
        self.monitors = monitors()
        self.profiles = load_profiles()
        self._build()
        self.refresh_apps()
        self.refresh_profiles()
        self.refresh_monitors()
        self.sync_autostart()
        self.connect("destroy", self.close_badges)

    def _build(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(box)
        title = Gtk.Label()
        title.set_markup("<span size='xx-large' weight='bold'>wmctrl-gui</span>")
        title.set_xalign(0)
        box.pack_start(title, False, False, 0)
        subtitle = Gtk.Label(label="Wybierz zainstalowany program i monitor, na którym ma się otworzyć.")
        subtitle.set_xalign(0)
        box.pack_start(subtitle, False, False, 2)

        box.pack_start(self.label("Zapisany profil"), False, False, 0)
        row = Gtk.Box(spacing=8)
        self.profile_combo = Gtk.ComboBoxText()
        self.profile_combo.connect("changed", self.on_profile_selected)
        row.pack_start(self.profile_combo, True, True, 0)
        save = Gtk.Button(label="Zapisz profil")
        save.connect("clicked", self.save_profile)
        row.pack_start(save, False, False, 0)
        delete = Gtk.Button(label="Usuń")
        delete.connect("clicked", self.delete_profile)
        row.pack_start(delete, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.autostart_check = Gtk.CheckButton(label="Uruchamiaj ten profil automatycznie po zalogowaniu")
        self.autostart_check.connect("toggled", self.on_autostart_toggled)
        box.pack_start(self.autostart_check, False, False, 0)

        box.pack_start(self.label("Program"), False, False, 0)
        app_row = Gtk.Box(spacing=8)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Filtruj listę programów…")
        self.search.connect("search-changed", self.refresh_apps)
        app_row.pack_start(self.search, True, True, 0)
        refresh = Gtk.Button(label="Odśwież listę")
        refresh.connect("clicked", self.reload_apps)
        app_row.pack_start(refresh, False, False, 0)
        box.pack_start(app_row, False, False, 0)
        self.app_store = Gtk.ListStore(str, str)
        self.app_view = Gtk.TreeView(model=self.app_store)
        self.app_view.set_headers_visible(False)
        renderer = Gtk.CellRendererText()
        column = Gtk.TreeViewColumn("Program", renderer, text=1)
        self.app_view.append_column(column)
        self.app_view.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        app_scroll = Gtk.ScrolledWindow()
        app_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        app_scroll.set_min_content_height(90)
        app_scroll.set_max_content_height(125)
        app_scroll.set_size_request(-1, 125)
        app_scroll.add(self.app_view)
        box.pack_start(app_scroll, False, True, 0)
        box.pack_start(self.label("Polecenie uruchomienia (niezależne od listy programów)"), False, False, 0)
        self.command_entry = Gtk.Entry()
        self.command_entry.set_placeholder_text("np. firefox --new-window https://example.com albo /ścieżka/do/programu")
        box.pack_start(self.command_entry, False, False, 0)
        use_app = Gtk.Button(label="Wstaw polecenie zaznaczonego programu (opcjonalnie)")
        use_app.set_halign(Gtk.Align.START)
        use_app.connect("clicked", self.on_app_selected)
        box.pack_start(use_app, False, False, 0)

        box.pack_start(self.label("Monitor docelowy"), False, False, 0)
        self.monitor_combo = Gtk.ComboBoxText()
        box.pack_start(self.monitor_combo, False, False, 0)
        refresh_mon = Gtk.Button(label="Odśwież monitory")
        refresh_mon.set_halign(Gtk.Align.START)
        refresh_mon.connect("clicked", self.refresh_monitors)
        box.pack_start(refresh_mon, False, False, 0)

        box.pack_start(self.label("Tytuł okna (opcjonalnie, gdy aplikacja otwiera kilka okien)"), False, False, 0)
        self.title_entry = Gtk.Entry()
        self.title_entry.set_placeholder_text("Fragment tytułu okna")
        box.pack_start(self.title_entry, False, False, 0)

        actions = Gtk.Box(spacing=8)
        self.launch_button = Gtk.Button(label="Uruchom na wybranym monitorze")
        self.launch_button.get_style_context().add_class("suggested-action")
        self.launch_button.connect("clicked", self.launch)
        actions.pack_start(self.launch_button, True, True, 0)
        move = Gtk.Button(label="Przenieś istniejące okno")
        move.connect("clicked", self.move_existing)
        actions.pack_start(move, True, True, 0)
        box.pack_start(actions, False, False, 6)

        self.status = Gtk.Label(label="Gotowe.")
        self.status.set_xalign(0)
        self.status.set_line_wrap(True)
        box.pack_start(self.status, False, False, 4)
        note = Gtk.Label(label="Wymagane: GTK 3, wmctrl, xrandr i sesja X11. W natywnym Wayland wmctrl może nie sterować oknami.")
        note.set_xalign(0)
        note.set_line_wrap(True)
        note.get_style_context().add_class("dim-label")
        box.pack_start(note, False, False, 0)

    @staticmethod
    def label(text):
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        label.get_style_context().add_class("title-4")
        return label

    def reload_apps(self, *_):
        self.apps = sorted((a for a in Gio.AppInfo.get_all() if a.should_show()), key=lambda a: a.get_display_name().casefold())
        self.refresh_apps()

    def refresh_apps(self, *_):
        selected = self.selected_app_id() if hasattr(self, "app_view") else None
        self.app_store.clear()
        needle = self.search.get_text().casefold()
        shown = []
        for app in self.apps:
            name = app.get_display_name() or app.get_name()
            if needle and needle not in name.casefold():
                continue
            app_id = app.get_id() or app.get_executable() or name
            # Keep stable unique IDs even if desktop entries share a name.
            if any(existing[0] == app_id for existing in shown):
                app_id = f"{app_id}#{len(shown)}"
            shown.append((app_id, app))
            self.app_store.append([app_id, f"{len(shown)}. {name}"])
        self.visible_apps = {i: a for i, a in shown}
        if selected in self.visible_apps:
            self.select_app_id(selected)
        elif shown:
            self.app_view.get_selection().select_path(Gtk.TreePath.new_from_indices([0]))
        self.status.set_text(f"Na liście: {len(shown)} programów.")

    def refresh_profiles(self, *_):
        self.profile_combo.remove_all()
        for p in self.profiles:
            self.profile_combo.append(p.get("name", ""), p.get("name", ""))
        if self.profiles:
            self.profile_combo.set_active(0)
            self.autostart_check.set_sensitive(True)
        else:
            self.autostart_check.set_active(False)
            self.autostart_check.set_sensitive(False)

    def refresh_monitors(self, *_):
        previous = getattr(self, "selected_monitor_index", 0)
        self.monitors = monitors()
        self.selected_monitor_index = min(previous, len(self.monitors) - 1) if self.monitors else 0
        self.monitor_combo.remove_all()
        for i, monitor in enumerate(self.monitors):
            self.monitor_combo.append(str(i), f"Monitor {i + 1} — {monitor[0]}")
        if self.monitors:
            self.monitor_combo.set_active(self.selected_monitor_index)
        self.show_desktop_badges()
        self.status.set_text(f"Wykryto monitorów: {len(self.monitors)}. Numerowane oznaczenia są widoczne na pulpitach ekranów.")

    def show_desktop_badges(self):
        for badge in getattr(self, "desktop_badges", []):
            badge.destroy()
        self.desktop_badges = []
        for number, monitor in enumerate(self.monitors, start=1):
            badge = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
            badge.set_title(f"wmctrl-gui — Monitor {number}")
            badge.set_decorated(False)
            badge.set_resizable(False)
            badge.set_keep_below(True)
            badge.set_skip_taskbar_hint(True)
            badge.set_skip_pager_hint(True)
            badge.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            badge.set_size_request(84, 84)
            badge.set_position(Gtk.WindowPosition.NONE)
            badge.stick()
            badge.set_accept_focus(False)
            badge.set_focus_on_map(False)
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            content.set_halign(Gtk.Align.CENTER)
            content.set_valign(Gtk.Align.CENTER)
            icon = Gtk.Image.new_from_icon_name("video-display", Gtk.IconSize.DIALOG)
            number_label = Gtk.Label()
            number_label.set_markup(f"<span size='xx-large' weight='bold'>{number}</span>")
            content.pack_start(icon, False, False, 0)
            content.pack_start(number_label, False, False, 0)
            badge.add(content)
            badge.show_all()
            badge.move(monitor[1] + 24, monitor[2] + 24)
            self.desktop_badges.append(badge)

    def close_badges(self, *_):
        for badge in getattr(self, "desktop_badges", []):
            badge.destroy()
        Gtk.main_quit()

    def selected_monitor(self):
        i = self.monitor_combo.get_active()
        i = i if 0 <= i < len(self.monitors) else 0
        self.selected_monitor_index = i
        return self.monitors[i]

    def selected_app_id(self):
        model, iterator = self.app_view.get_selection().get_selected()
        return model[iterator][0] if iterator else None

    def select_app_id(self, app_id):
        for row_index, row in enumerate(self.app_store):
            if row[0] == app_id:
                self.app_view.get_selection().select_path(Gtk.TreePath.new_from_indices([row_index]))
                return

    def on_app_selected(self, *_):
        app = self.selected_app()
        if app:
            self.command_entry.set_text(app.get_executable() or "")
        else:
            self.error("Zaznacz program na liście, aby skopiować jego polecenie.")

    def selected_app(self):
        return self.visible_apps.get(self.selected_app_id())

    def on_profile_selected(self, combo):
        index = combo.get_active()
        if index < 0 or index >= len(self.profiles):
            return
        p = self.profiles[index]
        self.autostart_check.handler_block_by_func(self.on_autostart_toggled)
        self.autostart_check.set_active(bool(p.get("autostart", False)))
        self.autostart_check.set_sensitive(True)
        self.autostart_check.handler_unblock_by_func(self.on_autostart_toggled)
        for ident, app in self.visible_apps.items():
            if p.get("app_id") and (app.get_id() == p.get("app_id") or app.get_display_name() == p.get("app_name")):
                self.select_app_id(ident)
                break
        self.title_entry.set_text(p.get("title", ""))
        self.command_entry.set_text(p.get("command", ""))
        for i, m in enumerate(self.monitors):
            if m[0] == p.get("monitor"):
                self.selected_monitor_index = i
                self.monitor_combo.set_active(i)
                break

    def save_profile(self, *_):
        app = self.selected_app()
        command = self.command_entry.get_text().strip()
        if not command:
            self.error("Wpisz polecenie, które ma zostać zapisane w profilu.")
            return
        dialog = Gtk.Dialog(title="Zapisz profil", transient_for=self, flags=0)
        dialog.add_buttons("Anuluj", Gtk.ResponseType.CANCEL, "Zapisz", Gtk.ResponseType.OK)
        entry = Gtk.Entry()
        entry.set_text(app.get_display_name() if app else command.split()[0])
        area = dialog.get_content_area()
        area.pack_start(Gtk.Label(label="Nazwa profilu:"), False, False, 6)
        area.pack_start(entry, False, False, 6)
        dialog.show_all()
        response = dialog.run()
        name = entry.get_text().strip()
        dialog.destroy()
        if response != Gtk.ResponseType.OK or not name:
            return
        p = {"name": name, "app_id": app.get_id() if app else "", "app_name": app.get_display_name() if app else "", "command": command, "monitor": self.selected_monitor()[0], "title": self.title_entry.get_text().strip(), "autostart": self.autostart_check.get_active()}
        self.profiles = [x for x in self.profiles if x.get("name") != name] + [p]
        save_profiles(self.profiles)
        self.sync_autostart()
        self.refresh_profiles()
        self.status.set_text(f"Zapisano profil „{name}”.")

    def on_autostart_toggled(self, checkbox):
        i = self.profile_combo.get_active()
        if i < 0 or i >= len(self.profiles):
            return
        self.profiles[i]["autostart"] = checkbox.get_active()
        save_profiles(self.profiles)
        self.sync_autostart()
        state = "włączony" if checkbox.get_active() else "wyłączony"
        self.status.set_text(f"Autostart profilu {state}.")

    def sync_autostart(self):
        try:
            LEGACY_AUTOSTART_FILE.unlink(missing_ok=True)
        except OSError as exc:
            self.error(f"Nie można usunąć starego wpisu autostartu: {exc}")
        enabled = any(p.get("autostart") and p.get("command", "").strip() for p in self.profiles)
        if not enabled:
            try:
                AUTOSTART_FILE.unlink(missing_ok=True)
            except OSError as exc:
                self.error(f"Nie można usunąć wpisu autostartu: {exc}")
            return
        try:
            AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
            script = str(Path(__file__).resolve())
            def desktop_quote(value):
                return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$") + '"'
            exec_line = f"{desktop_quote(sys.executable)} {desktop_quote(script)} --autostart"
            AUTOSTART_FILE.write_text(
                "[Desktop Entry]\nType=Application\nName=wmctrl-gui\nComment=Uruchom zapisane profile na przypisanych monitorach\n"
                f"Exec={exec_line}\nX-GNOME-Autostart-enabled=true\n", encoding="utf-8")
        except OSError as exc:
            self.error(f"Nie można zapisać wpisu autostartu: {exc}")

    def delete_profile(self, *_):
        i = self.profile_combo.get_active()
        if i < 0 or i >= len(self.profiles):
            return
        name = self.profiles[i].get("name", "")
        del self.profiles[i]
        save_profiles(self.profiles)
        self.sync_autostart()
        self.refresh_profiles()
        self.status.set_text(f"Usunięto profil „{name}”.")

    def launch(self, *_):
        if not shutil.which("wmctrl"):
            self.error("Nie znaleziono wmctrl. Zainstaluj pakiet wmctrl.")
            return
        command = self.command_entry.get_text().strip()
        if not command:
            self.error("Wpisz polecenie uruchomienia programu.")
            return
        try:
            args = shlex.split(command)
            if not args:
                raise ValueError("Polecenie jest puste.")
        except ValueError as exc:
            self.error(f"Nieprawidłowe polecenie: {exc}")
            return
        old = {wid for wid, _ in windows()}
        try:
            subprocess.Popen(args, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            self.error(f"Nie można uruchomić programu: {exc}")
            return
        self.launch_button.set_sensitive(False)
        target = self.selected_monitor()
        fragment = self.title_entry.get_text().strip()
        self.status.set_text("Czekam na okno aplikacji…")
        threading.Thread(target=self.wait_window, args=(old, target, fragment), daemon=True).start()

    def wait_window(self, old, target, fragment):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            candidates = [(wid, title) for wid, title in windows() if (wid not in old or bool(fragment)) and (not fragment or fragment.casefold() in title.casefold())]
            if candidates:
                wid, title = candidates[-1]
                try:
                    subprocess.run(["wmctrl", "-i", "-r", wid, "-e", f"0,{target[1]},{target[2]},-1,-1"], check=True, timeout=3)
                    subprocess.run(["wmctrl", "-i", "-a", wid], check=False, timeout=3)
                    GLib.idle_add(self.finish, f"Okno „{title}” przeniesiono na: {target[0]}")
                except (OSError, subprocess.SubprocessError) as exc:
                    GLib.idle_add(self.finish, f"Nie udało się przenieść okna: {exc}")
                return
            time.sleep(0.5)
        GLib.idle_add(self.finish, "Nie znaleziono okna w 30 s. Sprawdź tytuł okna i sesję X11.")

    def finish(self, text):
        self.status.set_text(text)
        self.launch_button.set_sensitive(True)
        return False

    def move_existing(self, *_):
        fragment = self.title_entry.get_text().strip().casefold()
        found = [(wid, title) for wid, title in windows() if not fragment or fragment in title.casefold()]
        if not found:
            self.error("Nie znaleziono pasującego okna.")
            return
        if len(found) > 1:
            dialog = Gtk.Dialog(title="Wybierz okno", transient_for=self, flags=0)
            dialog.add_buttons("Anuluj", Gtk.ResponseType.CANCEL, "Przenieś", Gtk.ResponseType.OK)
            combo = Gtk.ComboBoxText()
            for i, (_, title) in enumerate(found):
                combo.append(str(i), title or "(bez tytułu)")
            combo.set_active(0)
            dialog.get_content_area().pack_start(combo, False, False, 10)
            dialog.show_all()
            response = dialog.run()
            index = combo.get_active()
            dialog.destroy()
            if response != Gtk.ResponseType.OK or index < 0:
                return
            wid, title = found[index]
        else:
            wid, title = found[0]
        target = self.selected_monitor()
        try:
            subprocess.run(["wmctrl", "-i", "-r", wid, "-e", f"0,{target[1]},{target[2]},-1,-1"], check=True, timeout=3)
            subprocess.run(["wmctrl", "-i", "-a", wid], check=False, timeout=3)
            self.status.set_text(f"Przeniesiono okno „{title}” na wybrany monitor.")
        except (OSError, subprocess.SubprocessError) as exc:
            self.error(f"Błąd wmctrl: {exc}")

    def error(self, text):
        dialog = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK, text=text)
        dialog.run()
        dialog.destroy()


def run_autostart():
    profiles = [p for p in load_profiles() if p.get("autostart") and p.get("command", "").strip()]
    if not profiles:
        return 0
    if not os.environ.get("DISPLAY"):
        return 1
    if not shutil.which("wmctrl"):
        return 1
    current_monitors = monitors()
    for profile in profiles:
        try:
            args = shlex.split(profile["command"])
            if not args:
                continue
            old = {wid for wid, _ in windows()}
            subprocess.Popen(args, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (ValueError, OSError):
            continue
        target = next((m for m in current_monitors if m[0] == profile.get("monitor")), current_monitors[0])
        fragment = profile.get("title", "").strip()
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            candidates = [(wid, title) for wid, title in windows() if (wid not in old or bool(fragment)) and (not fragment or fragment.casefold() in title.casefold())]
            if candidates:
                wid, _ = candidates[-1]
                try:
                    subprocess.run(["wmctrl", "-i", "-r", wid, "-e", f"0,{target[1]},{target[2]},-1,-1"], check=True, timeout=4)
                    subprocess.run(["wmctrl", "-i", "-a", wid], check=False, timeout=4)
                except (OSError, subprocess.SubprocessError):
                    pass
                break
            time.sleep(0.5)
    return 0


if __name__ == "__main__":
    if "--autostart" in sys.argv:
        raise SystemExit(run_autostart())
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        raise SystemExit("wmctrl-gui wymaga aktywnej sesji graficznej.")
    WmctrlGui().show_all()
    Gtk.main()
