# wmctrl-gui

Graficzne narzędzie GTK 3 dla Linuksa do uruchamiania wybranego zainstalowanego programu na wybranym monitorze. Lista programów jest pobierana z wpisów `.desktop` przez GTK/GIO. Do wykrywania i przenoszenia okien służy `xrandr` i `wmctrl`.

## Instalacja z Makefile

Domyślna instalacja jest tylko dla bieżącego użytkownika i trafia do `~/.local`:

```bash
cd outputs
make install
```

Po instalacji aplikacja pojawi się w menu programów pod nazwą **wmctrl-gui**. Można ją uruchomić również poleceniem `wmctrl-gui` (jeśli `~/.local/bin` jest w `PATH`). Aby usunąć program:

```bash
make uninstall
```

Możesz zmienić prefiks, np. `make install PREFIX=/usr/local` (dla katalogu systemowego potrzebne będą odpowiednie uprawnienia). `DESTDIR` jest obsługiwany do instalacji pakietowej lub testowej.

## Uruchomienie z kodu źródłowego

```bash
./wmctrl-gui.py lub wmctrl-gui
```

Ikona SVG i wpis menu aplikacji są instalowane przez Makefile. Wymagania programu: Python 3, GTK 3 z wiązaniami PyGObject, `wmctrl`, `xrandr` i sesja X11. W Debianie/Ubuntu:

```bash
sudo apt install python3 python3-gi gir1.2-gtk-3.0 wmctrl x11-xserver-utils
```

Na pulpitach monitorów wmctrl-gui wyświetla numerowane ikonki ekranów. Są widoczne na pulpicie pod zwykłymi oknami i znikają po zamknięciu programu. Lista programów w formacie „numer. nazwa” jest opcjonalna i pokazuje aplikacje z wpisami `.desktop`; filtruje się po nazwie. Polecenie wpisujesz niezależnie od tej listy, więc możesz uruchomić także program bez pliku `.desktop`, np. `firefox --new-window https://example.com` albo `/ścieżka/do/programu`. Zaznaczenie programu nie zmienia polecenia. Przycisk „Wstaw polecenie zaznaczonego programu” kopiuje komendę z listy tylko na żądanie. Następnie z listy monitorów wybierz „Monitor 1”, „Monitor 2” itd. Kliknij „Odśwież monitory”, aby ponownie wykryć ekrany i odświeżyć numerowane ikonki, a potem kliknij **Uruchom na wybranym monitorze**. **Zapisz profil** zapamiętuje polecenie uruchomienia, monitor i opcjonalny fragment tytułu okna; wybór z listy jest opcjonalny. Profile znajdują się w `~/.config/ekranstart/profiles.json` (dotychczasowa ścieżka pozostaje zachowana, aby nie utracić zapisanych ustawień). Przycisk **Przenieś istniejące okno** służy do przesuwania już otwartego okna.

`wmctrl` działa z menedżerami okien X11. Natywna sesja Wayland może blokować sterowanie oknami.

## Autostart profili

Wybierz zapisany profil i zaznacz **Uruchamiaj ten profil automatycznie po zalogowaniu**. wmctrl-gui utworzy wpis `~/.config/autostart/wmctrl-gui.desktop`; przy logowaniu uruchomi zaznaczone polecenia i spróbuje przenieść ich okna na monitory zapisane w profilach. Odznaczenie opcji we wszystkich profilach usuwa wpis autostartu. Autostart wymaga sesji X11 oraz działających `wmctrl` i `xrandr`.
