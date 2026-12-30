NOVA CLICK — GOTOWA APLIKACJA WINDOWS
=====================================

Po udanej kompilacji pobierz artefakt NOVA-CLICK-Windows-x64 z zakładki
Actions w repozytorium GitHub. Rozpakuj ZIP artefaktu i uruchom
NOVA CLICK.exe dwuklikiem.

Gotowy EXE jest samodzielny: nie wymaga Pythona, pip, bibliotek ani
uruchamiania plików BAT. Nie otwiera okna CMD przy normalnym starcie.

KOMPILACJA AUTOMATYCZNA
----------------------
Workflow uruchamia się po dodaniu lub zmianie plików projektu na gałęzi
main albo ręcznie przez Actions -> Build NOVA CLICK for Windows ->
Run workflow.

KOMPILACJA LOKALNA (OPCJONALNIE)
-------------------------------
Na Windows 10/11 x64 z Pythonem 3.11 uruchom BUILD_EXE.bat.
Jest to jedynie proces budowania; późniejszy EXE działa samodzielnie.

FUNKCJE
-------
- Lewy i prawy przycisk myszy.
- Regulacja szybkości 1–500 CPS.
- Wybór klawisza z klikalnego układu klawiatury.
- Osobna szybkość dla myszy i klawiatury.
- Skróty globalne Ctrl+Alt+F6 (start/pauza) oraz Ctrl+Alt+F7 (stop).
- Licznik zdarzeń wysłanych przez Windows.

UWAGA
-----
Aplikacja wysyła standardowe zdarzenia wejściowe Windows. Nie omija
zabezpieczeń ani antycheatów. Używaj jej tylko tam, gdzie automatyzacja
wejścia jest dozwolona. Ustawione CPS jest celem, a nie gwarancją, że
gra lub serwer przyjmie każdą wiadomość.
