PREFIX ?= $(HOME)/.local
BINDIR ?= $(PREFIX)/bin
DATADIR ?= $(PREFIX)/share
DESTDIR ?=

APP = wmctrl-gui

.PHONY: all install uninstall

all:
	@printf '%s\n' 'Użyj: make install [PREFIX=~/.local] lub make uninstall [PREFIX=~/.local]'

install:
	install -Dm755 $(APP).py "$(DESTDIR)$(BINDIR)/$(APP)"
	install -Dm644 $(APP).svg "$(DESTDIR)$(DATADIR)/icons/hicolor/scalable/apps/$(APP).svg"
	install -d "$(DESTDIR)$(DATADIR)/applications"
	sed 's|@BINDIR@|$(BINDIR)|g' $(APP).desktop.in > "$(DESTDIR)$(DATADIR)/applications/$(APP).desktop"
	@if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$(DESTDIR)$(DATADIR)/applications"; fi
	@printf 'Zainstalowano %s.\n' '$(APP)'
	@printf 'Uruchom z terminala poleceniem: %s\n' '$(APP)'

uninstall:
	rm -f "$(DESTDIR)$(BINDIR)/$(APP)"
	rm -f "$(DESTDIR)$(DATADIR)/icons/hicolor/scalable/apps/$(APP).svg"
	rm -f "$(DESTDIR)$(DATADIR)/applications/$(APP).desktop"
	@if command -v update-desktop-database >/dev/null 2>&1 && [ -d "$(DESTDIR)$(DATADIR)/applications" ]; then update-desktop-database "$(DESTDIR)$(DATADIR)/applications"; fi
	@printf 'Usunięto %s.\n' '$(APP)'
