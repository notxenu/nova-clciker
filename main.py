# NOVA CLICK desktop app — source for Windows x64 standalone build.
import os
import sys
import time
import ctypes
import threading
from collections import deque
from ctypes import wintypes

from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QStackedWidget, QSlider,
    QSpinBox, QButtonGroup, QCheckBox, QMessageBox, QSizePolicy, QScrollArea
)
from pynput import keyboard as pynput_keyboard

APP_NAME = "NOVA CLICK"

if os.name == "nt":
    ULONG_PTR = wintypes.WPARAM

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG), ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]

    _SendInput = ctypes.windll.user32.SendInput
    _SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    _SendInput.restype = wintypes.UINT
    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    KEYEVENTF_KEYUP = 0x0002
else:
    _SendInput = None


def send_mouse_click(button_name):
    if _SendInput is None:
        return False
    if button_name == "right":
        down_flag, up_flag = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    else:
        down_flag, up_flag = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
    packet = (INPUT * 2)()
    packet[0].type = INPUT_MOUSE
    packet[0].mi = MOUSEINPUT(0, 0, 0, down_flag, 0, 0)
    packet[1].type = INPUT_MOUSE
    packet[1].mi = MOUSEINPUT(0, 0, 0, up_flag, 0, 0)
    return _SendInput(2, packet, ctypes.sizeof(INPUT)) == 2


def send_key_press(vk_code):
    if _SendInput is None:
        return False
    packet = (INPUT * 2)()
    packet[0].type = INPUT_KEYBOARD
    packet[0].ki = KEYBDINPUT(vk_code, 0, 0, 0, 0)
    packet[1].type = INPUT_KEYBOARD
    packet[1].ki = KEYBDINPUT(vk_code, 0, KEYEVENTF_KEYUP, 0, 0)
    return _SendInput(2, packet, ctypes.sizeof(INPUT)) == 2


class InputEngine(QObject):
    state_changed = Signal(bool)
    error_occurred = Signal(str)

    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()
        self.thread = None
        self.stop_event = None
        self.running = False
        self.total = 0
        self.timestamps = deque(maxlen=4000)

    @property
    def active(self):
        with self.lock:
            return self.running

    def start(self, mode, rate, mouse_button, key_vk, precision):
        if os.name != "nt":
            self.error_occurred.emit("NOVA CLICK działa tylko w Windows 10/11.")
            return False
        with self.lock:
            if self.running:
                return False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.05)
            if self.thread.is_alive():
                return False
        event = threading.Event()
        with self.lock:
            self.running = True
            self.total = 0
            self.timestamps.clear()
            self.stop_event = event
        self.thread = threading.Thread(
            target=self._run,
            args=(event, mode, max(1, min(500, int(rate))), mouse_button, int(key_vk), precision),
            daemon=True,
            name="NOVA-InputWorker",
        )
        self.thread.start()
        self.state_changed.emit(True)
        return True

    def stop(self):
        with self.lock:
            event = self.stop_event
            was_running = self.running
            self.running = False
        if event:
            event.set()
        if was_running:
            self.state_changed.emit(False)

    def stats(self):
        now = time.perf_counter()
        with self.lock:
            while self.timestamps and now - self.timestamps[0] > 1:
                self.timestamps.popleft()
            return self.total, len(self.timestamps), self.running

    def _run(self, event, mode, rate, mouse_button, key_vk, precision):
        interval = 1.0 / rate
        deadline = time.perf_counter()
        try:
            while not event.is_set():
                ok = send_mouse_click(mouse_button) if mode == "mouse" else send_key_press(key_vk)
                now = time.perf_counter()
                if not ok:
                    raise RuntimeError("Windows nie przyjął zdarzenia wejściowego (SendInput).")
                with self.lock:
                    self.total += 1
                    self.timestamps.append(now)
                deadline += interval
                remaining = deadline - time.perf_counter()
                if remaining < -interval:
                    deadline = time.perf_counter() + interval
                    remaining = interval
                if remaining > 0:
                    if precision and remaining > 0.001:
                        event.wait(remaining - 0.0005)
                        while not event.is_set() and time.perf_counter() < deadline:
                            pass
                    else:
                        event.wait(remaining)
        except Exception as exc:
            self.error_occurred.emit(str(exc))
        finally:
            with self.lock:
                self.running = False
            self.state_changed.emit(False)


class HotkeyBridge(QObject):
    toggle_requested = Signal()
    stop_requested = Signal()


STYLE = """
* { font-family: "Segoe UI"; outline:none; }
QMainWindow, QWidget#AppRoot, QWidget#ContentPane { background:#0b100e; color:#edf5ef; }
QFrame#Sidebar { background:#101a15; border-right:1px solid #25352c; }
QLabel { background:transparent; border:none; }
QLabel#Brand { color:#f2fff7; font-size:18px; font-weight:900; letter-spacing:1px; }
QLabel#BrandMark { background:#a4ff4f; color:#10180b; border-radius:12px; font-size:18px; font-weight:900; }
QLabel#PageTitle { font-size:29px; font-weight:850; color:#f3fbf6; }
QLabel#PageSubtitle { font-size:12px; color:#91a198; }
QLabel#CardHeading { color:#f0f8f2; font-size:15px; font-weight:800; }
QLabel#CardDescription { color:#91a198; font-size:11px; }
QFrame[card="true"] { background:#141f19; border:1px solid #293b30; border-radius:16px; }
QFrame#StatTile { background:#101914; border:1px solid #293a30; border-radius:12px; }
QPushButton { background:#1b2922; color:#dce8e1; border:1px solid #304237; border-radius:10px; padding:9px 13px; font-weight:650; }
QPushButton:hover { background:#26392e; border-color:#638551; }
QPushButton:pressed { background:#314a38; }
QPushButton#NavButton { text-align:left; min-height:44px; padding:10px 14px; background:transparent; border:1px solid transparent; color:#9aaca2; font-size:12px; }
QPushButton#NavButton:hover { background:#18251e; border-color:#2a3b30; color:#e2eee6; }
QPushButton#NavButton:checked { background:#1c3023; color:#c5ff92; border:1px solid #4a6945; }
QPushButton#Primary { background:#a4ff4f; color:#10180b; border:none; font-size:13px; font-weight:900; padding:14px 20px; border-radius:11px; }
QPushButton#Primary:hover { background:#b8ff78; }
QPushButton#Primary:pressed { background:#8de63b; }
QPushButton#Danger { background:#321f20; color:#ffb4ad; border:1px solid #69403d; border-radius:11px; padding:12px 18px; }
QPushButton#Danger:hover { background:#482626; border-color:#a14d46; }
QPushButton#Choice { min-height:58px; font-size:13px; border-radius:11px; }
QPushButton#Choice:checked { background:#253d2b; color:#c5ff92; border:2px solid #9be94e; }
QPushButton#KeyButton { padding:2px; min-height:37px; background:#1b2922; border:1px solid #35483c; border-radius:6px; color:#dce8e0; font-size:9px; font-weight:750; }
QPushButton#KeyButton:hover { background:#2b4033; border-color:#9be94e; }
QPushButton#KeyButton:checked { background:#9be94e; color:#10180b; border:1px solid #c5ff8b; }
QSlider::groove:horizontal { height:6px; background:#2a3930; border-radius:3px; }
QSlider::sub-page:horizontal { background:#9be94e; border-radius:3px; }
QSlider::handle:horizontal { background:#d4ffad; width:17px; margin:-6px 0; border-radius:8px; }
QSpinBox { background:#0e1712; border:1px solid #35483c; border-radius:9px; padding:8px 9px; color:#c6ff91; font-weight:850; min-width:82px; }
QSpinBox::up-button, QSpinBox::down-button { width:15px; border:none; background:transparent; }
QCheckBox { color:#d4dfd8; spacing:9px; }
QCheckBox::indicator { width:17px; height:17px; border-radius:5px; border:1px solid #607268; background:#111a16; }
QCheckBox::indicator:checked { background:#a4ff4f; border-color:#a4ff4f; }
QLabel#BigNumber { color:#c2ff8a; font-size:27px; font-weight:900; }
QLabel#StatCaption { color:#819389; font-size:9px; font-weight:900; letter-spacing:1px; }
QLabel#StatSuffix { color:#819389; font-size:10px; }
QLabel#Pill { background:#1e2b23; border:1px solid #39523b; color:#b9ff82; border-radius:12px; padding:7px 12px; font-size:11px; font-weight:850; }
QScrollArea { border:none; background:transparent; }
"""


class Card(QFrame):
    def __init__(self, title="", description=""):
        super().__init__()
        self.setProperty("card", True)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 18, 20, 18)
        self.layout.setSpacing(12)
        if title:
            label = QLabel(title)
            label.setObjectName("CardHeading")
            self.layout.addWidget(label)
        if description:
            label = QLabel(description)
            label.setObjectName("CardDescription")
            label.setWordWrap(True)
            self.layout.addWidget(label)


# row, caption, virtual-key code, column, width
KEYS = [
    (0,"Esc",0x1B,0,1),(0,"F1",0x70,2,1),(0,"F2",0x71,3,1),(0,"F3",0x72,4,1),(0,"F4",0x73,5,1),
    (0,"F5",0x74,7,1),(0,"F6",0x75,8,1),(0,"F7",0x76,9,1),(0,"F8",0x77,10,1),
    (0,"F9",0x78,12,1),(0,"F10",0x79,13,1),(0,"F11",0x7A,14,1),(0,"F12",0x7B,15,1),
    (0,"PrtSc",0x2C,17,1),(0,"ScrLk",0x91,18,1),(0,"Pause",0x13,19,1),
    (1,"Tilde",0xC0,0,1),(1,"1",0x31,1,1),(1,"2",0x32,2,1),(1,"3",0x33,3,1),(1,"4",0x34,4,1),
    (1,"5",0x35,5,1),(1,"6",0x36,6,1),(1,"7",0x37,7,1),(1,"8",0x38,8,1),(1,"9",0x39,9,1),
    (1,"0",0x30,10,1),(1,"-",0xBD,11,1),(1,"=",0xBB,12,1),(1,"Backspace",0x08,13,2),
    (1,"Insert",0x2D,17,1),(1,"Home",0x24,18,1),(1,"PgUp",0x21,19,1),(1,"Num",0x90,21,1),
    (1,"/",0x6F,22,1),(1,"*",0x6A,23,1),
    (2,"Tab",0x09,0,1),(2,"Q",0x51,1,1),(2,"W",0x57,2,1),(2,"E",0x45,3,1),(2,"R",0x52,4,1),
    (2,"T",0x54,5,1),(2,"Y",0x59,6,1),(2,"U",0x55,7,1),(2,"I",0x49,8,1),(2,"O",0x4F,9,1),
    (2,"P",0x50,10,1),(2,"[",0xDB,11,1),(2,"]",0xDD,12,1),(2,"Backslash",0xDC,13,1),
    (2,"Delete",0x2E,17,1),(2,"End",0x23,18,1),(2,"PgDn",0x22,19,1),(2,"7",0x67,21,1),
    (2,"8",0x68,22,1),(2,"9",0x69,23,1),
    (3,"Caps",0x14,0,2),(3,"A",0x41,2,1),(3,"S",0x53,3,1),(3,"D",0x44,4,1),(3,"F",0x46,5,1),
    (3,"G",0x47,6,1),(3,"H",0x48,7,1),(3,"J",0x4A,8,1),(3,"K",0x4B,9,1),(3,"L",0x4C,10,1),
    (3,";",0xBA,11,1),(3,"'",0xDE,12,1),(3,"Enter",0x0D,13,2),(3,"4",0x64,21,1),
    (3,"5",0x65,22,1),(3,"6",0x66,23,1),
    (4,"Shift",0x10,0,2),(4,"Z",0x5A,2,1),(4,"X",0x58,3,1),(4,"C",0x43,4,1),(4,"V",0x56,5,1),
    (4,"B",0x42,6,1),(4,"N",0x4E,7,1),(4,"M",0x4D,8,1),(4,",",0xBC,9,1),(4,".",0xBE,10,1),
    (4,"/",0xBF,11,1),(4,"Shift",0x10,12,3),(4,"Up",0x26,18,1),(4,"1",0x61,21,1),
    (4,"2",0x62,22,1),(4,"3",0x63,23,1),
    (5,"Ctrl",0x11,0,1),(5,"Win",0x5B,1,1),(5,"Alt",0x12,2,1),(5,"Space",0x20,3,7),
    (5,"Alt",0x12,10,1),(5,"Menu",0x5D,11,1),(5,"Ctrl",0x11,12,1),(5,"Left",0x25,17,1),
    (5,"Down",0x28,18,1),(5,"Right",0x27,19,1),(5,"0",0x60,21,2),(5,".",0x6E,23,1),
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 850)
        self.setMinimumSize(1050, 720)
        self.engine = InputEngine()
        self.engine.state_changed.connect(self.on_engine_state)
        self.engine.error_occurred.connect(self.show_error)
        self.bridge = HotkeyBridge()
        self.bridge.toggle_requested.connect(self.toggle_engine)
        self.bridge.stop_requested.connect(self.stop_engine)
        self.current_page = "mouse"
        self.mouse_button = "left"
        self.selected_key = ("A", 0x41)
        self.rate_widgets = {}
        self.stat_widgets = {}
        self.start_buttons = []
        self.key_buttons = []
        self._build_ui()
        self._start_hotkeys()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_stats)
        self.timer.start(100)

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("AppRoot")
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 22, 16, 18)
        side.setSpacing(10)
        brand = QHBoxLayout()
        mark = QLabel("N")
        mark.setObjectName("BrandMark")
        mark.setAlignment(Qt.AlignCenter)
        mark.setFixedSize(40, 40)
        name = QLabel("NOVA CLICK")
        name.setObjectName("Brand")
        brand.addWidget(mark)
        brand.addWidget(name)
        brand.addStretch()
        side.addLayout(brand)
        tagline = QLabel("INPUT CONTROL STUDIO")
        tagline.setStyleSheet("color:#71847a; font-size:9px; font-weight:900; letter-spacing:1.4px;")
        side.addWidget(tagline)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_mouse = self._nav_button("◉   Mysz", "mouse")
        self.nav_keyboard = self._nav_button("⌨   Klawiatura", "keyboard")
        self.nav_settings = self._nav_button("⚙   Ustawienia", "settings")
        for button in (self.nav_mouse, self.nav_keyboard, self.nav_settings):
            side.addWidget(button)
        self.nav_mouse.setChecked(True)
        side.addStretch()
        note = QFrame()
        note.setStyleSheet("background:#17231c; border:1px solid #2d4033; border-radius:13px;")
        note_layout = QVBoxLayout(note)
        note_layout.setContentsMargins(12, 12, 12, 12)
        note_title = QLabel("TRYB DOZWOLONY")
        note_title.setStyleSheet("color:#b7ff80; font-size:9px; font-weight:900; letter-spacing:1px;")
        note_text = QLabel("Używaj tylko na serwerach, które zezwalają na automatyzację wejścia.")
        note_text.setWordWrap(True)
        note_text.setStyleSheet("color:#91a198; font-size:10px;")
        note_layout.addWidget(note_title)
        note_layout.addWidget(note_text)
        side.addWidget(note)
        side.addWidget(QLabel("NOVA CLICK  •  v1.4"))
        root.addWidget(sidebar)

        content = QWidget()
        content.setObjectName("ContentPane")
        col = QVBoxLayout(content)
        col.setContentsMargins(28, 24, 28, 20)
        col.setSpacing(16)
        header = QHBoxLayout()
        title_col = QVBoxLayout()
        self.page_title = QLabel("Mysz")
        self.page_title.setObjectName("PageTitle")
        self.page_subtitle = QLabel("Precyzyjne klikanie z regulowaną częstotliwością")
        self.page_subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(self.page_title)
        title_col.addWidget(self.page_subtitle)
        header.addLayout(title_col)
        header.addStretch()
        self.status_pill = QLabel("●  GOTOWY")
        self.status_pill.setObjectName("Pill")
        header.addWidget(self.status_pill, alignment=Qt.AlignTop)
        col.addLayout(header)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_mouse_page())
        self.pages.addWidget(self._build_keyboard_page())
        self.pages.addWidget(self._build_settings_page())
        col.addWidget(self.pages, 1)
        footer = QLabel("START / PAUZA   Ctrl + Alt + F6        •        AWARYJNY STOP   Ctrl + Alt + F7")
        footer.setStyleSheet("color:#718278; font-size:9px; font-weight:750;")
        col.addWidget(footer)
        root.addWidget(content, 1)
        self.setCentralWidget(central)
        self.setStyleSheet(STYLE)

    def _nav_button(self, text, page):
        button = QPushButton(text)
        button.setObjectName("NavButton")
        button.setCheckable(True)
        button.clicked.connect(lambda: self.switch_page(page))
        self.nav_group.addButton(button)
        return button

    def _rate_card(self, heading):
        card = Card(heading, "Ustaw docelową liczbę zdarzeń na sekundę.")
        line = QHBoxLayout()
        slider = QSlider(Qt.Horizontal)
        slider.setRange(1, 500)
        slider.setValue(20)
        spin = QSpinBox()
        spin.setRange(1, 500)
        spin.setValue(20)
        spin.setSuffix(" CPS")
        spin.setButtonSymbols(QSpinBox.NoButtons)
        spin.setFixedWidth(105)
        slider.valueChanged.connect(spin.setValue)
        spin.valueChanged.connect(slider.setValue)
        line.addWidget(slider, 1)
        line.addWidget(spin)
        card.layout.addLayout(line)
        presets = QHBoxLayout()
        for value in (10, 20, 50, 100, 250, 500):
            button = QPushButton(str(value))
            button.setFixedHeight(31)
            button.clicked.connect(lambda checked=False, v=value: spin.setValue(v))
            presets.addWidget(button)
        card.layout.addLayout(presets)
        self.rate_widgets[heading] = spin
        return card

    def _stats_card(self, key):
        card = Card("Wydajność sesji", "Licznik pokazuje zdarzenia zaakceptowane przez Windows.")
        row = QHBoxLayout()
        row.setSpacing(12)
        values = []
        for caption, initial, suffix in (
            ("OSTATNIA SEKUNDA", "0", "zdarzeń / s"),
            ("ŁĄCZNIE W SESJI", "0", "wysłanych zdarzeń"),
            ("USTAWIONY CEL", str(self.rate_widgets[key].value()), "zdarzeń / s"),
        ):
            tile = QFrame()
            tile.setObjectName("StatTile")
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(14, 11, 14, 10)
            cap = QLabel(caption)
            cap.setObjectName("StatCaption")
            value = QLabel(initial)
            value.setObjectName("BigNumber")
            sub = QLabel(suffix)
            sub.setObjectName("StatSuffix")
            tile_layout.addWidget(cap)
            tile_layout.addWidget(value)
            tile_layout.addWidget(sub)
            row.addWidget(tile, 1)
            values.append(value)
        self.rate_widgets[key].valueChanged.connect(lambda value, target=values[2]: target.setText(str(value)))
        card.layout.addLayout(row)
        self.stat_widgets[key] = (values[0], values[1])
        return card

    def _start_row(self):
        row = QHBoxLayout()
        start = QPushButton("▶   URUCHOM AUTO CLICKER")
        start.setObjectName("Primary")
        start.setMinimumHeight(54)
        start.clicked.connect(self.toggle_engine)
        stop = QPushButton("■  STOP")
        stop.setObjectName("Danger")
        stop.setFixedWidth(112)
        stop.setMinimumHeight(54)
        stop.clicked.connect(self.stop_engine)
        row.addWidget(start, 1)
        row.addWidget(stop)
        self.start_buttons.append(start)
        return row

    def _build_mouse_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        row = QHBoxLayout()
        choice = Card("Przycisk myszy", "Wybierz przycisk, który ma być automatycznie naciskany.")
        buttons = QHBoxLayout()
        self.mouse_group = QButtonGroup(self)
        self.mouse_group.setExclusive(True)
        self.mouse_buttons = {}
        for label, value in (("LEWY PRZYCISK", "left"), ("PRAWY PRZYCISK", "right")):
            button = QPushButton(label)
            button.setObjectName("Choice")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, v=value: setattr(self, "mouse_button", v))
            self.mouse_group.addButton(button)
            buttons.addWidget(button, 1)
            self.mouse_buttons[value] = button
        self.mouse_buttons["left"].setChecked(True)
        choice.layout.addLayout(buttons)
        row.addWidget(choice, 1)
        row.addWidget(self._rate_card("Szybkość myszy"), 1)
        layout.addLayout(row)
        layout.addWidget(self._stats_card("Szybkość myszy"))
        layout.addStretch()
        layout.addLayout(self._start_row())
        return page

    def _build_keyboard_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 0, 6, 0)
        body.setSpacing(12)
        top = QHBoxLayout()
        chosen = Card("Wybrany klawisz", "Kliknij klawisz na podglądzie poniżej.")
        selected = QHBoxLayout()
        self.selected_big = QLabel("A")
        self.selected_big.setAlignment(Qt.AlignCenter)
        self.selected_big.setFixedSize(66, 58)
        self.selected_big.setStyleSheet("background:#273a2b; border:1px solid #8cda4c; border-radius:10px; color:#c6ff93; font-size:25px; font-weight:900;")
        self.selected_info = QLabel("VK 0x41  •  powtarzanie klawisza A")
        self.selected_info.setStyleSheet("color:#95a79c; font-size:11px;")
        selected.addWidget(self.selected_big)
        selected.addWidget(self.selected_info, 1)
        chosen.layout.addLayout(selected)
        top.addWidget(chosen, 1)
        top.addWidget(self._rate_card("Szybkość klawisza"), 1)
        body.addLayout(top)
        keyboard = Card("Klawiatura 100%", "Kliknięcie wybiera klawisz. Powtarzanie rozpoczyna się dopiero po naciśnięciu Start.")
        keyboard.layout.setContentsMargins(16, 14, 16, 14)
        grid = QGridLayout()
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)
        for column in range(24):
            grid.setColumnMinimumWidth(column, 27)
        for row, label, vk, column, span in KEYS:
            button = QPushButton(label)
            button.setObjectName("KeyButton")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setMinimumHeight(37)
            button.clicked.connect(lambda checked=False, l=label, code=vk: self.select_key(l, code))
            grid.addWidget(button, row, column, 1, span)
            self.key_buttons.append((button, label, vk))
        keyboard.layout.addLayout(grid)
        body.addWidget(keyboard)
        body.addWidget(self._stats_card("Szybkość klawisza"))
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        layout.addLayout(self._start_row())
        self.select_key("A", 0x41)
        return page

    def _build_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        timing = Card("Precyzja timingu", "Dokładniejsze odstępy mogą zwiększyć użycie procesora.")
        self.precision_check = QCheckBox("Włącz precyzyjne odmierzanie czasu")
        self.precision_check.setChecked(True)
        timing.layout.addWidget(self.precision_check)
        layout.addWidget(timing)
        hotkeys = Card("Globalne skróty", "Działają również, gdy aktywne jest okno gry.")
        for caption, shortcut in (("Start / pauza", "Ctrl + Alt + F6"), ("Awaryjny stop", "Ctrl + Alt + F7")):
            line = QHBoxLayout()
            line.addWidget(QLabel(caption))
            line.addStretch()
            value = QLabel(shortcut)
            value.setStyleSheet("background:#0e1512; border:1px solid #2d3b34; border-radius:7px; padding:7px 10px; color:#c7ff97; font-size:11px; font-weight:800;")
            line.addWidget(value)
            hotkeys.layout.addLayout(line)
        layout.addWidget(hotkeys)
        info = Card("Informacje", "NOVA CLICK wysyła standardowe zdarzenia wejściowe Windows i nie omija zabezpieczeń gier.")
        note = QLabel("Zakres: 1–500 CPS. Ustawiona wartość jest celem; Windows, gra lub serwer mogą odebrać mniej zdarzeń. Używaj wyłącznie tam, gdzie automatyzacja jest dozwolona.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#91a198; font-size:11px;")
        info.layout.addWidget(note)
        layout.addWidget(info)
        layout.addStretch()
        return page

    def _start_hotkeys(self):
        hotkeys = {
            "<ctrl>+<alt>+<f6>": lambda: self.bridge.toggle_requested.emit(),
            "<ctrl>+<alt>+<f7>": lambda: self.bridge.stop_requested.emit(),
        }
        self.hotkey_listener = pynput_keyboard.GlobalHotKeys(hotkeys)
        self.hotkey_listener.start()

    def switch_page(self, page):
        self.current_page = page
        if page == "mouse":
            self.pages.setCurrentIndex(0)
            self.page_title.setText("Mysz")
            self.page_subtitle.setText("Precyzyjne klikanie z regulowaną częstotliwością")
        elif page == "keyboard":
            self.pages.setCurrentIndex(1)
            self.page_title.setText("Klawiatura")
            self.page_subtitle.setText("Powtarzanie wybranego klawisza z układu 100%")
        else:
            self.pages.setCurrentIndex(2)
            self.page_title.setText("Ustawienia")
            self.page_subtitle.setText("Skróty globalne i informacje o działaniu")

    def select_key(self, label, vk):
        self.selected_key = (label, vk)
        self.selected_big.setText(label)
        self.selected_info.setText(f"VK 0x{vk:02X}  •  powtarzanie klawisza {label}")
        for button, key_label, key_vk in self.key_buttons:
            button.blockSignals(True)
            button.setChecked(key_label == label and key_vk == vk)
            button.blockSignals(False)

    def toggle_engine(self):
        if self.engine.active:
            self.stop_engine()
            return
        if self.current_page == "settings":
            QMessageBox.information(self, APP_NAME, "Wybierz zakładkę Mysz lub Klawiatura, aby uruchomić clicker.")
            return
        mode = "mouse" if self.current_page == "mouse" else "keyboard"
        key = "Szybkość myszy" if mode == "mouse" else "Szybkość klawisza"
        ok = self.engine.start(mode, self.rate_widgets[key].value(), self.mouse_button, self.selected_key[1], self.precision_check.isChecked())
        if not ok and not self.engine.active:
            self.show_error("Nie udało się uruchomić clickera. Poczekaj chwilę i spróbuj ponownie.")

    def stop_engine(self):
        self.engine.stop()

    def on_engine_state(self, active):
        if active:
            self.status_pill.setText("●  AKTYWNY")
            self.status_pill.setStyleSheet("background:#283b25; border:1px solid #a4ff4f; color:#d5ffb5; border-radius:12px; padding:7px 12px; font-size:11px; font-weight:850;")
            for button in self.start_buttons:
                button.setText("Ⅱ   WSTRZYMAJ AUTO CLICKER")
        else:
            self.status_pill.setText("●  GOTOWY")
            self.status_pill.setStyleSheet("")
            for button in self.start_buttons:
                button.setText("▶   URUCHOM AUTO CLICKER")

    def refresh_stats(self):
        total, rate, active = self.engine.stats()
        for rate_label, total_label in self.stat_widgets.values():
            rate_label.setText(str(rate))
            total_label.setText(f"{total:,}".replace(",", " "))

    def show_error(self, message):
        self.status_pill.setText("●  BŁĄD")
        self.status_pill.setStyleSheet("background:#3a2020; border:1px solid #8e3f39; color:#ffaaa3; border-radius:12px; padding:7px 12px; font-size:11px; font-weight:850;")
        QMessageBox.warning(self, APP_NAME, message)

    def closeEvent(self, event):
        self.engine.stop()
        try:
            self.hotkey_listener.stop()
        except Exception:
            pass
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))
    if os.name != "nt":
        QMessageBox.critical(None, APP_NAME, "NOVA CLICK jest przeznaczony dla Windows 10/11.")
        return 1
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
