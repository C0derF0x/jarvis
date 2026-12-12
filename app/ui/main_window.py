
import sys
import json
import psutil

from pathlib import Path
from datetime import datetime

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QFrame,
    QTextBrowser,
    QProgressBar,
    QCalendarWidget,
    QListWidget,
    QListWidgetItem,
    QInputDialog,
    QSizePolicy,
    QScrollArea,
    QMessageBox,
)

from PySide6.QtCore import Qt, QTimer, QSize, QThread, Signal
from PySide6.QtGui import QMovie, QTextCursor

from app.core.assistant import Jarvis


# =========================================
# PATHS
# =========================================

ASSETS = Path(__file__).parent / "assets"

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TASKS_FILE = PROJECT_ROOT / "tasks.json"


# =========================================
# TASK STORAGE
# =========================================

def load_tasks():
    try:
        if TASKS_FILE.exists():
            with open(TASKS_FILE, "r", encoding="utf-8") as file:
                data = json.load(file)

                if isinstance(data, dict):
                    return data

    except (OSError, json.JSONDecodeError):
        print("Could not load tasks.json")

    return {}


def save_tasks(tasks):
    try:
        with open(TASKS_FILE, "w", encoding="utf-8") as file:
            json.dump(tasks, file, indent=4, ensure_ascii=False)

        return True

    except OSError as error:
        print(f"Could not save tasks: {error}")
        return False


# =========================================
# GPU TEMPERATURE
# =========================================

def get_gpu_temperature():
    try:
        import pynvml

        pynvml.nvmlInit()

        try:
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)

            temperature = pynvml.nvmlDeviceGetTemperature(
                handle,
                pynvml.NVML_TEMPERATURE_GPU
            )

            return temperature

        finally:
            pynvml.nvmlShutdown()

    except Exception:
        return None


# =========================================
# AI WORKER THREAD
# =========================================

class ChatWorker(QThread):

    response_ready = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, jarvis, message, parent=None):

        super().__init__(parent)

        self.jarvis = jarvis
        self.message = message

    def run(self):

        try:
            response = self.jarvis.chat(self.message)

            self.response_ready.emit(str(response))

        except Exception as error:

            print(f"[CHAT ERROR] {error}")

            self.error_occurred.emit(str(error))


# =========================================
# MAIN WINDOW
# =========================================

class MainWindow(QMainWindow):

    def __init__(self):

        super().__init__()

        self.setWindowTitle("J.A.R.V.I.S. - AI Assistant")
        self.resize(1672, 941)
        self.setMinimumSize(1200, 750)

        self.jarvis_movie = None

        self.tasks = load_tasks()
        self.current_conversation = []

        # AI BACKEND INITIALIZATION

        self.jarvis = None
        self.backend_error = None
        self.chat_worker = None

        try:

            self.jarvis = Jarvis()

            print("[JARVIS] AI backend initialized successfully.")

        except Exception as error:

            self.backend_error = str(error)

            print(f"[JARVIS BACKEND ERROR] {error}")

        self.setStyleSheet("""

            QMainWindow {
                background-color: #020812;
            }

            QWidget {
                color: #D9EEFF;
                font-family: Segoe UI;
                font-size: 13px;
            }

            QFrame#Panel {
                background-color: #050E19;
                border: 1px solid #10436B;
                border-radius: 15px;
            }

            QFrame#NavBar {
                background-color: #030A13;
                border-right: 1px solid #075078;
            }

            QFrame#Header {
                background-color: #030A13;
                border-bottom: 1px solid #075078;
            }

            QLabel#Logo {
                color: #39BFFF;
                font-size: 27px;
                font-weight: bold;
                letter-spacing: 5px;
            }

            QLabel#Subtitle {
                color: #70A7CA;
                font-size: 11px;
            }

            QLabel#PanelTitle {
                color: #A9E5FF;
                font-size: 14px;
                font-weight: bold;
                letter-spacing: 1px;
            }

            QLabel#BlueValue {
                color: #45C4FF;
                font-size: 24px;
                font-weight: bold;
            }

            QLabel#SmallText {
                color: #79A9C8;
                font-size: 11px;
            }

            QLabel#Online {
                color: #00E9A2;
                font-size: 13px;
                font-weight: bold;
                letter-spacing: 3px;
            }

            QPushButton {
                background-color: #071B2B;
                color: #BDEBFF;
                border: 1px solid #145078;
                border-radius: 9px;
                padding: 9px;
            }

            QPushButton:hover {
                background-color: #103653;
                border: 1px solid #35BFFF;
            }

            QPushButton:disabled {
                background-color: #10283B;
                color: #687987;
                border: 1px solid #263746;
            }

            QPushButton#NavButton {
                background-color: transparent;
                border: none;
                border-radius: 8px;
                font-size: 22px;
                padding: 10px;
            }

            QPushButton#NavButton:hover {
                background-color: #103653;
                border: 1px solid #168BC5;
            }

            QPushButton#QuickAction {
                background-color: #081C2D;
                border: 1px solid #145078;
                border-radius: 10px;
                font-size: 12px;
                padding: 15px 5px;
            }

            QPushButton#QuickAction:hover {
                background-color: #103B5D;
                border: 1px solid #39BFFF;
            }

            QProgressBar {
                background-color: #10283B;
                border: none;
                border-radius: 5px;
                height: 9px;
                text-align: center;
            }

            QProgressBar::chunk {
                background-color: #168FE0;
                border-radius: 5px;
            }

            QCalendarWidget {
                background-color: #071421;
                color: #D9EEFF;
            }

            QCalendarWidget QWidget {
                alternate-background-color: #0A1C2C;
            }

            QCalendarWidget QToolButton {
                color: #40BEFF;
                background-color: #071421;
                border: none;
                padding: 5px;
            }

            QCalendarWidget QMenu {
                background-color: #071421;
                color: white;
            }

            QCalendarWidget QSpinBox {
                background-color: #071421;
                color: white;
            }

            QCalendarWidget QAbstractItemView {
                selection-background-color: #087AB9;
                selection-color: white;
            }

            QListWidget {
                background-color: transparent;
                border: none;
                color: #D9EEFF;
                outline: none;
            }

            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #102B40;
            }

            QListWidget::item:selected {
                background-color: #103653;
                border-radius: 5px;
            }

            QLineEdit {
                background-color: transparent;
                border: none;
                color: white;
                font-size: 14px;
                padding: 10px;
            }

            QTextBrowser {
                background-color: #030B14;
                border: 1px solid #10436B;
                border-radius: 12px;
                padding: 8px;
                color: #D9EEFF;
            }

            QScrollBar:vertical {
                background: #071421;
                width: 9px;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical {
                background: #168BC5;
                border-radius: 4px;
                min-height: 25px;
            }

            QScrollBar::handle:vertical:hover {
                background: #35BFFF;
            }

            QScrollBar:horizontal {
                background: #071421;
                height: 9px;
            }

        """)

        self.build_interface()

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)

        self.system_timer = QTimer(self)
        self.system_timer.timeout.connect(self.update_system)
        self.system_timer.start(3000)

        self.gpu_timer = QTimer(self)
        self.gpu_timer.timeout.connect(self.update_gpu)
        self.gpu_timer.start(10000)

        self.update_clock()
        self.update_system()
        self.update_gpu()
        self.update_task_list()

        if self.jarvis is None:
            self.chat_status_label.setText("● BACKEND ERROR")
            self.chat_status_label.setStyleSheet(
                "color:#FF526F;font-size:11px;font-weight:bold;"
            )

    # =========================================
    # MAIN INTERFACE
    # =========================================

    def build_interface(self):

        central = QWidget()
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.build_navigation(root)

        workspace = QWidget()

        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(15, 8, 15, 12)
        workspace_layout.setSpacing(10)

        self.build_header(workspace_layout)

        dashboard = QHBoxLayout()
        dashboard.setSpacing(15)

        self.build_left_dashboard(dashboard)
        self.build_centre_dashboard(dashboard)
        self.build_right_dashboard(dashboard)

        workspace_layout.addLayout(dashboard, 3)

        self.build_chat(workspace_layout)

        root.addWidget(workspace, 1)

    # =========================================
    # NAVIGATION
    # =========================================

    def build_navigation(self, root):

        sidebar = QFrame()
        sidebar.setObjectName("NavBar")
        sidebar.setFixedWidth(70)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(8, 15, 8, 15)
        layout.setSpacing(18)

        buttons = [
            ("⌂", "Home"),
            ("▥", "Analytics"),
            ("▦", "Calendar"),
            ("⚙", "Settings"),
        ]

        for icon, name in buttons:

            button = QPushButton(icon)
            button.setObjectName("NavButton")
            button.setToolTip(name)

            button.clicked.connect(
                lambda checked=False, n=name:
                self.navigation_clicked(n)
            )

            layout.addWidget(button)

        layout.addStretch()

        power_button = QPushButton("⏻")
        power_button.setObjectName("NavButton")
        power_button.setToolTip("Power")

        power_button.clicked.connect(
            lambda: self.navigation_clicked("Power")
        )

        layout.addWidget(power_button)

        root.addWidget(sidebar)

    # =========================================
    # HEADER
    # =========================================

    def build_header(self, parent):

        header = QFrame()
        header.setObjectName("Header")

        layout = QHBoxLayout(header)
        layout.setContentsMargins(10, 5, 10, 10)

        branding = QVBoxLayout()

        logo = QLabel("J.A.R.V.I.S.")
        logo.setObjectName("Logo")

        subtitle = QLabel("Your AI Assistant")
        subtitle.setObjectName("Subtitle")

        branding.addWidget(logo)
        branding.addWidget(subtitle)

        layout.addLayout(branding)
        layout.addStretch()

        self.header_clock = QLabel("--:-- AM")

        self.header_clock.setStyleSheet("""
            color: #40BFFF;
            font-size: 27px;
            font-weight: bold;
        """)

        self.header_date = QLabel("--")

        self.header_date.setStyleSheet("""
            color: #B7D9EE;
            font-size: 13px;
        """)

        layout.addWidget(self.header_clock)
        layout.addSpacing(20)
        layout.addWidget(self.header_date)

        parent.addWidget(header)

    # =========================================
    # LEFT DASHBOARD
    # =========================================

    def build_left_dashboard(self, dashboard):

        column = QVBoxLayout()
        column.setSpacing(8)

        # SYSTEM MONITOR

        monitor = QFrame()
        monitor.setObjectName("Panel")

        monitor_layout = QVBoxLayout(monitor)
        monitor_layout.setContentsMargins(10, 6, 10, 6)
        monitor_layout.setSpacing(4)

        title = QLabel("▣  SYSTEM MONITOR")
        title.setObjectName("PanelTitle")

        monitor_layout.addWidget(title)

        stats = QHBoxLayout()

        cpu_layout = QVBoxLayout()

        self.cpu_value = QLabel("0%")
        self.cpu_value.setObjectName("BlueValue")
        self.cpu_value.setAlignment(Qt.AlignmentFlag.AlignCenter)

        cpu_title = QLabel("CPU USAGE")
        cpu_title.setObjectName("SmallText")
        cpu_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.cpu_bar = QProgressBar()
        self.cpu_bar.setRange(0, 100)
        self.cpu_bar.setTextVisible(False)

        cpu_layout.addWidget(self.cpu_value)
        cpu_layout.addWidget(cpu_title)
        cpu_layout.addWidget(self.cpu_bar)

        gpu_layout = QVBoxLayout()

        self.gpu_value = QLabel("--°C")
        self.gpu_value.setObjectName("BlueValue")
        self.gpu_value.setAlignment(Qt.AlignmentFlag.AlignCenter)

        gpu_title = QLabel("GPU TEMP")
        gpu_title.setObjectName("SmallText")
        gpu_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gpu_bar = QProgressBar()
        self.gpu_bar.setRange(0, 100)
        self.gpu_bar.setTextVisible(False)

        gpu_layout.addWidget(self.gpu_value)
        gpu_layout.addWidget(gpu_title)
        gpu_layout.addWidget(self.gpu_bar)

        stats.addLayout(cpu_layout)
        stats.addLayout(gpu_layout)

        monitor_layout.addLayout(stats)

        ram_layout = QHBoxLayout()

        ram_title = QLabel("RAM")
        ram_title.setObjectName("PanelTitle")

        self.ram_value = QLabel("0%")
        self.ram_value.setStyleSheet(
            "color:#45C4FF;font-weight:bold;"
        )

        self.ram_bar = QProgressBar()
        self.ram_bar.setRange(0, 100)
        self.ram_bar.setTextVisible(False)

        ram_layout.addWidget(ram_title)
        ram_layout.addWidget(self.ram_bar, 1)
        ram_layout.addWidget(self.ram_value)

        monitor_layout.addLayout(ram_layout)

        column.addWidget(monitor, 0)

        # CALENDAR

        calendar_panel = QFrame()
        calendar_panel.setObjectName("Panel")

        calendar_layout = QVBoxLayout(calendar_panel)
        calendar_layout.setContentsMargins(10, 10, 10, 10)
        calendar_layout.setSpacing(6)

        calendar_title = QLabel("▦  CALENDAR")
        calendar_title.setObjectName("PanelTitle")

        calendar_layout.addWidget(calendar_title)

        calendar_scroll = QScrollArea()
        calendar_scroll.setWidgetResizable(True)

        calendar_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        calendar_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        calendar_scroll.setFrameShape(QFrame.Shape.NoFrame)

        calendar_container = QWidget()

        calendar_container_layout = QVBoxLayout(
            calendar_container
        )

        calendar_container_layout.setContentsMargins(0, 0, 0, 0)

        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)

        self.calendar.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )

        self.calendar.setNavigationBarVisible(True)
        self.calendar.setMinimumSize(290, 270)

        self.calendar.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum
        )

        self.calendar.selectionChanged.connect(
            self.update_task_list
        )

        calendar_container_layout.addWidget(self.calendar)

        calendar_scroll.setWidget(calendar_container)

        calendar_layout.addWidget(calendar_scroll, 1)

        column.addWidget(calendar_panel, 3)

        # TASKS

        tasks_panel = QFrame()
        tasks_panel.setObjectName("Panel")

        tasks_layout = QVBoxLayout(tasks_panel)
        tasks_layout.setContentsMargins(12, 12, 12, 12)
        tasks_layout.setSpacing(8)

        tasks_header = QHBoxLayout()

        tasks_title = QLabel("☷  MY TASKS")
        tasks_title.setObjectName("PanelTitle")

        add_task_button = QPushButton("+ ADD TASK")
        add_task_button.setFixedWidth(105)
        add_task_button.clicked.connect(self.add_task)

        delete_task_button = QPushButton("− DELETE")
        delete_task_button.setFixedWidth(95)
        delete_task_button.setToolTip(
            "Delete the task selected in the list"
        )

        delete_task_button.setStyleSheet("""
            QPushButton {
                background-color: #35121B;
                color: #FFD9DF;
                border: 1px solid #A8324B;
                border-radius: 9px;
                padding: 9px;
            }

            QPushButton:hover {
                background-color: #642033;
                border: 1px solid #FF526F;
            }

            QPushButton:disabled {
                color: #687987;
                background-color: #101923;
                border: 1px solid #263746;
            }
        """)

        delete_task_button.clicked.connect(self.delete_task)

        tasks_header.addWidget(tasks_title)
        tasks_header.addStretch()
        tasks_header.addWidget(add_task_button)
        tasks_header.addWidget(delete_task_button)

        tasks_layout.addLayout(tasks_header)

        self.selected_date_label = QLabel("SELECTED DATE")

        self.selected_date_label.setStyleSheet("""
            color: #45C4FF;
            font-size: 11px;
            font-weight: bold;
        """)

        tasks_layout.addWidget(self.selected_date_label)

        self.task_count_label = QLabel("0 TASKS")

        self.task_count_label.setStyleSheet("""
            color: #79A9C8;
            font-size: 10px;
        """)

        tasks_layout.addWidget(self.task_count_label)

        self.task_list = QListWidget()

        self.task_list.setWordWrap(True)
        self.task_list.setSpacing(6)

        self.task_list.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.task_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        tasks_layout.addWidget(self.task_list, 1)

        column.addWidget(tasks_panel, 2)

        dashboard.addLayout(column, 3)

    # =========================================
    # CENTRE DASHBOARD
    # =========================================

    def build_centre_dashboard(self, dashboard):

        panel = QFrame()
        panel.setObjectName("Panel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 15, 10, 15)
        layout.setSpacing(10)

        layout.addStretch()

        self.jarvis_display = QLabel()

        self.jarvis_display.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.jarvis_display.setMinimumSize(300, 250)

        self.jarvis_display.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.load_jarvis_gif()

        layout.addWidget(self.jarvis_display, 1)

        logo = QLabel("J.A.R.V.I.S.")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo.setStyleSheet("""
            color: #55C8FF;
            font-size: 23px;
            font-weight: bold;
            letter-spacing: 7px;
        """)

        status = QLabel("●  J.A.R.V.I.S. ONLINE")
        status.setObjectName("Online")
        status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(logo)
        layout.addWidget(status)

        layout.addStretch()

        dashboard.addWidget(panel, 5)

    # =========================================
    # LOAD GIF
    # =========================================

    def load_jarvis_gif(self):

        gif_path = ASSETS / "Jarvis23.gif"

        if not gif_path.exists():

            self.jarvis_display.setText(
                "Jarvis23.gif NOT FOUND"
            )

            self.jarvis_display.setStyleSheet(
                "color:#FF5555;font-size:15px;"
            )

            return

        self.jarvis_movie = QMovie(str(gif_path))

        self.jarvis_movie.setCacheMode(
            QMovie.CacheMode.CacheAll
        )

        self.jarvis_movie.setScaledSize(
            QSize(400, 400)
        )

        if not self.jarvis_movie.isValid():

            self.jarvis_display.setText(
                "UNABLE TO LOAD GIF"
            )

            return

        self.jarvis_display.setMovie(self.jarvis_movie)
        self.jarvis_movie.start()

    # =========================================
    # RIGHT DASHBOARD
    # =========================================

    def build_right_dashboard(self, dashboard):

        column = QVBoxLayout()
        column.setSpacing(15)

        status_panel = QFrame()
        status_panel.setObjectName("Panel")

        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(15, 15, 15, 15)

        title = QLabel("◈  ASSISTANT STATUS")
        title.setObjectName("PanelTitle")

        status_layout.addWidget(title)

        status_items = [
            ("AI CORE", "ONLINE"),
            ("NETWORK", "CONNECTED"),
            ("SECURITY", "ACTIVE"),
            ("INTERFACE", "READY"),
        ]

        for name, value in status_items:

            row = QHBoxLayout()

            label = QLabel(name)
            label.setObjectName("SmallText")

            result = QLabel(value)

            result.setStyleSheet("""
                color: #00D9FF;
                font-weight: bold;
            """)

            row.addWidget(label)
            row.addStretch()
            row.addWidget(result)

            status_layout.addLayout(row)

        column.addWidget(status_panel)

        actions_panel = QFrame()
        actions_panel.setObjectName("Panel")

        actions_layout = QVBoxLayout(actions_panel)
        actions_layout.setContentsMargins(15, 15, 15, 15)

        title = QLabel("ϟ  QUICK ACTIONS")
        title.setObjectName("PanelTitle")

        actions_layout.addWidget(title)

        actions = [
            ("▦\nApps", "Apps"),
            ("◖))\nVolume", "Volume"),
            ("☼\nBrightness", "Brightness"),
            ("◈\nLock", "Lock"),
            ("Games", "Games"),
            ("⏻\nPower", "Power"),
        ]

        for row_index in range(2):

            row = QHBoxLayout()

            for column_index in range(3):

                text, action_name = actions[
                    row_index * 3 + column_index
                ]

                button = QPushButton(text)
                button.setObjectName("QuickAction")
                button.setMinimumHeight(65)

                button.clicked.connect(
                    lambda checked=False, n=action_name:
                    self.quick_action(n)
                )

                row.addWidget(button)

            actions_layout.addLayout(row)

        column.addWidget(actions_panel, 1)

        dashboard.addLayout(column, 3)

    # =========================================
    # CHAT
    # =========================================

    def build_chat(self, parent):

        chat_panel = QFrame()
        chat_panel.setObjectName("Panel")

        chat_panel.setMinimumHeight(260)

        chat_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        layout = QVBoxLayout(chat_panel)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()

        title = QLabel("COMMUNICATION TERMINAL")
        title.setObjectName("PanelTitle")

        self.chat_status_label = QLabel("● CONNECTED")

        self.chat_status_label.setStyleSheet("""
            color: #00E9A2;
            font-size: 11px;
            font-weight: bold;
        """)

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.chat_status_label)

        layout.addLayout(header)

        self.chat_display = QTextBrowser()
        self.chat_display.setMinimumHeight(170)
        self.chat_display.setFrameShape(QFrame.Shape.NoFrame)
        self.chat_display.setOpenExternalLinks(True)
        self.chat_display.setContentsMargins(2, 2, 2, 2)

        self.chat_display.document().setDocumentMargin(5)

        self.chat_display.document().setDefaultStyleSheet("""
            body {
                font-family: Segoe UI;
                color: #D9EEFF;
                font-size: 13px;
            }

            p {
                margin: 0;
                padding: 0;
            }
        """)

        layout.addWidget(self.chat_display, 1)

        self.add_chat_message(
            "JARVIS",
            "Good day. All systems are operational. How may I assist you?"
        )

        input_frame = QFrame()

        input_frame.setStyleSheet("""
            QFrame {
                background-color: #030C17;
                border: 1px solid #168BC5;
                border-radius: 13px;
            }
        """)

        input_layout = QHBoxLayout(input_frame)
        input_layout.setContentsMargins(10, 7, 10, 7)
        input_layout.setSpacing(8)

        self.input_box = QLineEdit()

        self.input_box.setPlaceholderText(
            "Type a message or say a command..."
        )

        self.input_box.setMinimumHeight(42)

        self.input_box.returnPressed.connect(
            self.send_message
        )

        self.send_button = QPushButton("➤")
        self.send_button.setFixedSize(52, 44)

        self.send_button.setStyleSheet("""
            QPushButton {
                background-color: #087AB9;
                border: 1px solid #35BFFF;
                border-radius: 9px;
                font-size: 21px;
                color: white;
            }

            QPushButton:hover {
                background-color: #159FE8;
            }

            QPushButton:disabled {
                background-color: #10283B;
                color: #687987;
                border: 1px solid #263746;
            }
        """)

        self.send_button.clicked.connect(self.send_message)

        input_layout.addWidget(self.input_box, 1)
        input_layout.addWidget(self.send_button)

        layout.addWidget(input_frame)

        parent.addWidget(chat_panel, 2)

    # =========================================
    # CHAT MESSAGES
    # =========================================

    def add_chat_message(self, sender, message):

        message = str(message)

        safe_message = (
            message.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br>")
        )

        if sender == "YOU":

            color = "#42B9FF"
            background = "#102B43"
            alignment = "right"

        else:

            color = "#00D9FF"
            background = "#091D2C"
            alignment = "left"

        # Use a full-width table cell for consistent alignment.
        # Both the sender label and message use the same alignment.
        html = f"""
        <table width="100%" cellpadding="0" cellspacing="0"
               border="0"
               style="border-collapse:collapse;">

            <tr>
                <td bgcolor="{background}"
                    align="{alignment}"
                    style="padding:9px;">

                    <div align="{alignment}"
                         style="
                            color:{color};
                            font-size:11px;
                            font-weight:bold;
                         ">
                        {sender}
                    </div>

                    <div align="{alignment}"
                         style="
                            color:#D9EEFF;
                            font-size:13px;
                         ">
                        {safe_message}
                    </div>

                </td>
            </tr>

        </table>
        """

        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(html)
        cursor.insertBlock()

        scrollbar = self.chat_display.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    # =========================================
    # SEND MESSAGE
    # =========================================

    def send_message(self):

        message = self.input_box.text().strip()

        if not message:
            return

        if self.chat_worker is not None and self.chat_worker.isRunning():
            return

        if self.jarvis is None:

            self.add_chat_message(
                "JARVIS",
                "The AI backend could not be initialized. "
                "Please check your configuration and restart Jarvis."
            )

            return

        self.add_chat_message("YOU", message)

        self.current_conversation.append(message)

        self.input_box.clear()

        self.input_box.setDisabled(True)
        self.send_button.setDisabled(True)

        self.chat_status_label.setText("● THINKING")

        self.chat_status_label.setStyleSheet("""
            color: #FFD166;
            font-size: 11px;
            font-weight: bold;
        """)

        self.chat_worker = ChatWorker(
            self.jarvis,
            message,
            self
        )

        self.chat_worker.response_ready.connect(
            self.handle_ai_response
        )

        self.chat_worker.error_occurred.connect(
            self.handle_ai_error
        )

        self.chat_worker.finished.connect(
            self.handle_worker_finished
        )

        self.chat_worker.start()

    # =========================================
    # AI RESPONSE
    # =========================================
    
    def handle_ai_response(self, response):

        # Reload tasks because Jarvis may have changed tasks.json.
        self.tasks = load_tasks()

        # Refresh the selected calendar day's task list.
        self.update_task_list()

        self.add_chat_message(
            "JARVIS",
            response
        )

    # =========================================
    # AI ERROR
    # =========================================

    def handle_ai_error(self, error):

        self.add_chat_message(
            "JARVIS",
            f"I encountered an error while processing your request:\n{error}"
        )

    # =========================================
    # WORKER FINISHED
    # =========================================

    def handle_worker_finished(self):

        self.input_box.setDisabled(False)
        self.send_button.setDisabled(False)

        self.chat_status_label.setText("● CONNECTED")

        self.chat_status_label.setStyleSheet("""
            color: #00E9A2;
            font-size: 11px;
            font-weight: bold;
        """)

        self.input_box.setFocus()

        self.chat_worker = None

    # =========================================
    # ADD TASK
    # =========================================

    def add_task(self):

        selected_date = self.calendar.selectedDate().toString(
            "yyyy-MM-dd"
        )

        task, accepted = QInputDialog.getText(
            self,
            "Add Task",
            "Enter your task:"
        )

        if accepted and task.strip():

            if selected_date not in self.tasks:
                self.tasks[selected_date] = []

            self.tasks[selected_date].append(task.strip())

            if not save_tasks(self.tasks):

                QMessageBox.warning(
                    self,
                    "Save Error",
                    "The task could not be saved to disk."
                )

            self.update_task_list()

    # =========================================
    # DELETE TASK
    # =========================================

    def delete_task(self):

        selected_item = self.task_list.currentItem()

        if selected_item is None:

            QMessageBox.information(
                self,
                "No Task Selected",
                "Select a task from the list before deleting it."
            )

            return

        date_key = self.calendar.selectedDate().toString(
            "yyyy-MM-dd"
        )

        tasks = self.tasks.get(date_key, [])

        index = self.task_list.row(selected_item)

        if not (0 <= index < len(tasks)):

            QMessageBox.information(
                self,
                "No Task Selected",
                "Select a valid task from the list before deleting it."
            )

            return

        task_text = tasks[index]

        confirmation = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete this task?\n\n"
            f"{task_text}",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if confirmation != QMessageBox.StandardButton.Yes:
            return

        removed_task = tasks.pop(index)

        if not tasks:
            self.tasks.pop(date_key, None)

        if not save_tasks(self.tasks):

            if date_key not in self.tasks:
                self.tasks[date_key] = []

            self.tasks[date_key].insert(index, removed_task)

            QMessageBox.warning(
                self,
                "Save Error",
                "The task could not be deleted because the changes "
                "could not be saved. Your task has been restored."
            )

            self.update_task_list()
            return

        self.update_task_list()

    # =========================================
    # UPDATE TASK VIEWER
    # =========================================

    
    def update_task_list(self):

        selected_date = self.calendar.selectedDate()

        date_key = selected_date.toString("yyyy-MM-dd")

        readable_date = selected_date.toString(
            "dddd, dd MMMM yyyy"
        )

        self.selected_date_label.setText(
            readable_date.upper()
        )

        self.task_list.clear()

        # Read completion information.
        status_file = PROJECT_ROOT / "task_status.json"

        try:

            if status_file.exists():

                with open(status_file, "r", encoding="utf-8") as file:
                    task_status = json.load(file)

            else:
                task_status = {}

        except (OSError, json.JSONDecodeError):
            task_status = {}

        tasks = self.tasks.get(date_key, [])

        self.task_count_label.setText(
            f"{len(tasks)} TASKS"
        )

        if not tasks:

            item = QListWidgetItem(
                "No tasks scheduled for this day."
            )

            item.setForeground(Qt.GlobalColor.gray)
            item.setSizeHint(QSize(0, 45))

            self.task_list.addItem(item)

        else:

            for index, task in enumerate(tasks, start=1):

                key = f"{date_key}|{task}"

                completed = task_status.get(key, False)

                if completed:
                    display_text = f"  ✓   {index}.   {task}  [COMPLETED]"
                else:
                    display_text = f"  {index}.   {task}"

                item = QListWidgetItem(display_text)

                if completed:
                    item.setForeground(Qt.GlobalColor.gray)

                estimated_lines = max(
                    1,
                    (len(task) // 28) + 1
                )

                item.setSizeHint(
                    QSize(0, max(55, estimated_lines * 25 + 20))
                )

                self.task_list.addItem(item)


    # =========================================
    # CPU AND RAM
    # =========================================

    def update_system(self):

        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory().percent

        self.cpu_value.setText(f"{int(cpu)}%")
        self.cpu_bar.setValue(int(cpu))

        self.ram_value.setText(f"{int(ram)}%")
        self.ram_bar.setValue(int(ram))

    # =========================================
    # GPU
    # =========================================

    def update_gpu(self):

        temperature = get_gpu_temperature()

        if temperature is None:

            self.gpu_value.setText("--°C")
            self.gpu_bar.setValue(0)

        else:

            self.gpu_value.setText(f"{temperature}°C")

            self.gpu_bar.setValue(
                min(100, int(temperature))
            )

    # =========================================
    # CLOCK
    # =========================================

    def update_clock(self):

        now = datetime.now()

        self.header_clock.setText(
            now.strftime("%I:%M %p")
        )

        self.header_date.setText(
            now.strftime("%a, %b %d, %Y")
        )

    # =========================================
    # NAVIGATION
    # =========================================

    def navigation_clicked(self, name):

        if name == "Calendar":

            self.calendar.setFocus()

        elif name == "Home":

            self.input_box.setFocus()

        else:

            self.add_chat_message(
                "JARVIS",
                f"{name} section is not connected yet."
            )

    # =========================================
    # QUICK ACTIONS
    # =========================================

    def quick_action(self, name):

        self.add_chat_message(
            "JARVIS",
            f"{name} control selected. "
            "This feature will be integrated later."
        )

    # =========================================
    # CLOSE EVENT
    # =========================================

    def closeEvent(self, event):

        save_tasks(self.tasks)

        # Wait for an active AI request before closing.
        if self.chat_worker is not None and self.chat_worker.isRunning():

            self.chat_worker.wait()

        if self.jarvis_movie is not None:
            self.jarvis_movie.stop()

        event.accept()


# =========================================
# RUN APPLICATION
# =========================================

if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = MainWindow()

    window.show()

    sys.exit(app.exec())
