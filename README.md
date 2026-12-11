# wmctrl-gui

# wmctrl-gui

A GTK 3-based graphical tool for Linux, designed to launch a selected installed program on a specific monitor. The list of programs is retrieved from `.desktop` files via GTK/GIO. The tool uses `xrandr` and `wmctrl` to detect and move windows.

## Installation via Makefile

By default, the application is installed for the current user only, into the `~/.local` directory:

```bash
cd outputs
make install
```

Once installed, the application will appear in your application menu under the name **wmctrl-gui**. It can also be launched via the command line using `wmctrl-gui` (provided that `~/.local/bin` is in your `PATH`). To remove the program:

```bash
make uninstall
```

You can change the installation prefix—for example, by running `make install PREFIX=/usr/local` (note that system-wide installation requires appropriate permissions). The `DESTDIR` variable is supported for package creation or testing purposes.

## Running from Source Code

```bash
./wmctrl-gui.py or wmctrl-gui
```

The SVG icon and application menu entry are installed via the Makefile. Requirements: Python 3, GTK 3 with PyGObject bindings, `wmctrl`, `xrandr`, and an X11 session. On Debian/Ubuntu, install the dependencies as follows:

```bash
sudo apt install python3 python3-gi gir1.2-gtk-3.0 wmctrl x11-xserver-utils
```

`wmctrl-gui` displays numbered screen icons on your desktop. These appear behind regular windows and vanish once the program is closed. An optional list of programs—formatted as "number. name"—is also available, displaying applications that have corresponding `.desktop` entries. Filtering is performed by name. You can enter a command independently of the list, allowing you to launch programs that lack a `.desktop` file—for example, by using a command like `firefox --new-window https://example.com` or providing the full path to an executable (e.g., `/path/to/program`). Selecting a program from the list does not automatically change the command field; the "Insert command for selected program" button copies the command from the list only when explicitly requested. Next, select "Monitor 1," "Monitor 2," etc., from the monitor list. Click "Refresh monitors" to re-detect displays and update the numbered icons, then click **Launch on selected monitor**. The **Save profile** function stores the launch command, the target monitor, and an optional portion of the window title; selecting an item from the list is optional. Profiles are stored in `~/.config/ekranstart/profiles.json` (the existing path is maintained to ensure your saved settings are preserved). The **Move existing window** button is used to relocate a window that is already open.

`wmctrl` functions with X11 window managers. Native Wayland sessions may restrict window control.

## Profile Autostart

Select a saved profile and check the box labeled **Launch this profile automatically upon login**. `wmctrl-gui` will create an entry at `~/.config/autostart/wmctrl-gui.desktop`; upon login, it will execute the specified commands and attempt to move their windows to the monitors saved in the profiles. Unchecking this option for all profiles will remove the autostart entry. The autostart feature requires an X11 session, as well as functional `wmctrl` and `xrandr` utilities.
