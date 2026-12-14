import sys
import json
import psutil
import re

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

from PySide6.QtCore import (
    Qt,
    QTimer,
    QSize,
    QThread,
    Signal,
    QPoint,
    QEvent,
)

from PySide6.QtGui import QMovie, QTextCursor

from app.core.assistant import Jarvis
from app.actions.quick_actions import QuickActions


# =========================================
# PATHS
# =========================================

ASSETS = Path(__file__).parent / "assets"

PROJECT_ROOT = Path(__file__).resolve().parents[2]

TASKS_FILE = PROJECT_ROOT / "tasks.json"

TASK_STATUS_FILE = PROJECT_ROOT / "task_status.json"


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

            json.dump(
                tasks,
                file,
                indent=4,
                ensure_ascii=False
            )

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

        # GIF

        self.jarvis_movie = None

        self.gif_timer = None

        self.gif_direction = 1

        # CHAT

        self.chat_worker = None

        self.current_conversation = []

        # TASKS

        self.tasks = load_tasks()

        # QUICK ACTIONS

        self.quick_actions = QuickActions()

        self.quick_actions_panel = None

        self.quick_action_widgets = []

        self.quick_actions_hide_timer = QTimer(self)

        self.quick_actions_hide_timer.setSingleShot(True)

        self.quick_actions_hide_timer.timeout.connect(
            self.hide_quick_actions
        )

        # AI BACKEND

        self.jarvis = None

        self.backend_error = None

        try:

            self.jarvis = Jarvis()

            print("[JARVIS] AI backend initialized successfully.")

        except Exception as error:

            self.backend_error = str(error)

            print(f"[JARVIS BACKEND ERROR] {error}")

        # =====================================
        # STYLESHEET
        # =====================================

        self.setStyleSheet("""

            QMainWindow {
                background-color: #02060B;
            }

            QWidget {
                color: #D9EEFF;
                font-family: Segoe UI;
                font-size: 13px;
            }

            QWidget#MainBackground {
                background-color: #02060B;
            }

            QFrame#Panel {
                background-color: #050D16;
                border: 1px solid #10436B;
                border-radius: 13px;
            }

            QFrame#NavBar {
                background-color: #03080F;
                border-right: 1px solid #075078;
            }

            QFrame#Header {
                background-color: #03080F;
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
                font-size: 13px;
                font-weight: bold;
                letter-spacing: 1px;
            }

            QLabel#BlueValue {
                color: #45C4FF;
                font-size: 23px;
                font-weight: bold;
            }

            QLabel#SmallText {
                color: #79A9C8;
                font-size: 10px;
            }

            QLabel#Online {
                color: #00E9A2;
                font-size: 12px;
                font-weight: bold;
                letter-spacing: 3px;
            }

            QPushButton {
                background-color: #071B2B;
                color: #BDEBFF;
                border: 1px solid #145078;
                border-radius: 8px;
                padding: 8px;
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

            QProgressBar {
                background-color: #10283B;
                border: none;
                border-radius: 4px;
                height: 8px;
                text-align: center;
            }

            QProgressBar::chunk {
                background-color: #168FE0;
                border-radius: 4px;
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
                background-color: #071421;
                color: #D9EEFF;
            }

            QListWidget {
                background-color: transparent;
                border: none;
                color: #D9EEFF;
                outline: none;
            }

            QListWidget::item {
                padding: 7px;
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
                border-radius: 10px;
                padding: 8px;
                color: #D9EEFF;
            }

            QScrollBar:vertical {
                background: #071421;
                width: 8px;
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
                height: 8px;
            }

        """)

        # =====================================
        # BUILD INTERFACE
        # =====================================

        self.build_interface()

        # =====================================
        # TIMERS
        # =====================================

        self.clock_timer = QTimer(self)

        self.clock_timer.timeout.connect(
            self.update_clock
        )

        self.clock_timer.start(1000)

        self.system_timer = QTimer(self)

        self.system_timer.timeout.connect(
            self.update_system
        )

        self.system_timer.start(3000)

        self.gpu_timer = QTimer(self)

        self.gpu_timer.timeout.connect(
            self.update_gpu
        )

        self.gpu_timer.start(10000)

        # INITIAL UPDATES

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

        central.setObjectName("MainBackground")

        self.setCentralWidget(central)

        root = QHBoxLayout(central)

        root.setContentsMargins(0, 0, 0, 0)

        root.setSpacing(0)

        self.build_navigation(root)

        workspace = QWidget()

        workspace.setObjectName("MainBackground")

        workspace_layout = QVBoxLayout(workspace)

        workspace_layout.setContentsMargins(12, 8, 12, 12)

        workspace_layout.setSpacing(10)

        self.build_header(workspace_layout)

        dashboard = QHBoxLayout()

        dashboard.setSpacing(12)

        # LEFT COLUMN

        left_scroll = QScrollArea()

        left_scroll.setWidgetResizable(True)

        left_scroll.setFrameShape(QFrame.Shape.NoFrame)

        left_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        left_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        left_container = QWidget()

        left_container.setObjectName("MainBackground")

        left_layout = QVBoxLayout(left_container)

        left_layout.setContentsMargins(0, 0, 4, 0)

        left_layout.setSpacing(10)

        self.build_left_dashboard(left_layout)

        left_scroll.setWidget(left_container)

        left_scroll.setMinimumWidth(335)

        left_scroll.setMaximumWidth(410)

        # CENTRE COLUMN

        centre_container = QWidget()

        centre_container.setObjectName("MainBackground")

        centre_layout = QVBoxLayout(centre_container)

        centre_layout.setContentsMargins(0, 0, 0, 0)

        self.build_centre_dashboard(centre_layout)

        # RIGHT COLUMN

        right_container = QWidget()

        right_container.setObjectName("MainBackground")

        right_layout = QVBoxLayout(right_container)

        right_layout.setContentsMargins(0, 0, 0, 0)

        self.build_chat(right_layout)

        dashboard.addWidget(left_scroll, 3)

        dashboard.addWidget(centre_container, 5)

        dashboard.addWidget(right_container, 4)

        workspace_layout.addLayout(dashboard, 1)

        root.addWidget(workspace, 1)

    # =========================================
    # NAVIGATION
    # =========================================

    def build_navigation(self, root):

        sidebar = QFrame()

        sidebar.setObjectName("NavBar")

        sidebar.setFixedWidth(65)

        layout = QVBoxLayout(sidebar)

        layout.setContentsMargins(7, 15, 7, 15)

        layout.setSpacing(18)

        buttons = [
            ("⌂", "Home"),
            ("▥", "Analytics"),
            ("▦", "Calendar"),
            ("⚡", "Quick Actions"),
            ("⚙", "Settings"),
        ]

        for icon, name in buttons:

            button = QPushButton(icon)

            button.setObjectName("NavButton")

            button.setToolTip(name)

            if name == "Quick Actions":

                button.installEventFilter(self)

                self.quick_actions_button = button

            else:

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

        subtitle = QLabel("YOUR PERSONAL AI ASSISTANT")

        subtitle.setObjectName("Subtitle")

        branding.addWidget(logo)

        branding.addWidget(subtitle)

        layout.addLayout(branding)

        layout.addStretch()

        self.header_clock = QLabel("--:-- AM")

        self.header_clock.setStyleSheet("""
            color: #40BFFF;
            font-size: 26px;
            font-weight: bold;
        """)

        self.header_date = QLabel("--")

        self.header_date.setStyleSheet("""
            color: #B7D9EE;
            font-size: 12px;
        """)

        layout.addWidget(self.header_clock)

        layout.addSpacing(18)

        layout.addWidget(self.header_date)

        parent.addWidget(header)

    # =========================================
    # LEFT DASHBOARD
    # =========================================

    def build_left_dashboard(self, dashboard):

        monitor = QFrame()

        monitor.setObjectName("Panel")

        monitor_layout = QVBoxLayout(monitor)

        monitor_layout.setContentsMargins(10, 9, 10, 9)

        monitor_layout.setSpacing(7)

        title = QLabel("▣  SYSTEM MONITOR")

        title.setObjectName("PanelTitle")

        monitor_layout.addWidget(title)

        stats = QHBoxLayout()

        stats.setSpacing(12)

        # CPU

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

        # GPU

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

        # RAM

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

        dashboard.addWidget(monitor, 0)

        # CALENDAR

        calendar_panel = QFrame()

        calendar_panel.setObjectName("Panel")

        calendar_layout = QVBoxLayout(calendar_panel)

        calendar_layout.setContentsMargins(10, 10, 10, 8)

        calendar_layout.setSpacing(6)

        calendar_title = QLabel("▦  CALENDAR")

        calendar_title.setObjectName("PanelTitle")

        calendar_layout.addWidget(calendar_title)

        self.calendar = QCalendarWidget()

        self.calendar.setGridVisible(True)

        self.calendar.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )

        self.calendar.setNavigationBarVisible(True)

        self.calendar.setMinimumSize(290, 275)

        self.calendar.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )

        self.calendar.selectionChanged.connect(
            self.update_task_list
        )

        calendar_layout.addWidget(self.calendar)

        dashboard.addWidget(calendar_panel, 0)

        # TASKS

        tasks_panel = QFrame()

        tasks_panel.setObjectName("Panel")

        tasks_layout = QVBoxLayout(tasks_panel)

        tasks_layout.setContentsMargins(10, 10, 10, 10)

        tasks_layout.setSpacing(7)

        tasks_header = QHBoxLayout()

        tasks_title = QLabel("☷  MY TASKS")

        tasks_title.setObjectName("PanelTitle")

        add_task_button = QPushButton("+ ADD")

        add_task_button.setFixedWidth(75)

        add_task_button.clicked.connect(self.add_task)

        delete_task_button = QPushButton("− DELETE")

        delete_task_button.setFixedWidth(85)

        delete_task_button.setStyleSheet("""
            QPushButton {
                background-color: #35121B;
                color: #FFD9DF;
                border: 1px solid #A8324B;
                border-radius: 8px;
                padding: 8px;
            }

            QPushButton:hover {
                background-color: #642033;
                border: 1px solid #FF526F;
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
            font-size: 10px;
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

        self.task_list.setSpacing(5)

        self.task_list.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.task_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        tasks_layout.addWidget(self.task_list, 1)

        dashboard.addWidget(tasks_panel, 1)

    # =========================================
    # CENTRE DASHBOARD
    # =========================================

    def build_centre_dashboard(self, dashboard):

        container = QWidget()

        container.setObjectName("MainBackground")

        layout = QVBoxLayout(container)

        layout.setContentsMargins(0, 0, 0, 0)

        layout.setSpacing(8)

        layout.addStretch(1)

        self.jarvis_display = QLabel()

        self.jarvis_display.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.jarvis_display.setMinimumSize(300, 300)

        self.jarvis_display.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.load_jarvis_gif()

        layout.addWidget(self.jarvis_display, 5)

        logo = QLabel("J.A.R.V.I.S.")

        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo.setStyleSheet("""
            color: #55C8FF;
            font-size: 27px;
            font-weight: bold;
            letter-spacing: 8px;
        """)

        status = QLabel("●  J.A.R.V.I.S. ONLINE")

        status.setObjectName("Online")

        status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("PERSONAL ARTIFICIAL INTELLIGENCE")

        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle.setStyleSheet("""
            color: #477B9A;
            font-size: 10px;
            letter-spacing: 2px;
        """)

        layout.addWidget(logo)

        layout.addWidget(status)

        layout.addWidget(subtitle)

        layout.addStretch(1)

        dashboard.addWidget(container)

    # =========================================
    # GIF PLAYBACK
    # =========================================

    def load_jarvis_gif(self):

        gif_path = ASSETS / "Jarvis23.gif"

        if not gif_path.exists():

            self.jarvis_display.setText("Jarvis23.gif NOT FOUND")

            self.jarvis_display.setStyleSheet(
                "color:#FF5555;font-size:15px;"
            )

            return

        self.jarvis_movie = QMovie(str(gif_path))

        self.jarvis_movie.setCacheMode(
            QMovie.CacheMode.CacheAll
        )

        self.jarvis_movie.setScaledSize(QSize(450, 450))

        if not self.jarvis_movie.isValid():

            self.jarvis_display.setText("UNABLE TO LOAD GIF")

            return

        self.jarvis_display.setMovie(self.jarvis_movie)

        self.jarvis_movie.start()

        self.jarvis_movie.setPaused(True)

        self.jarvis_movie.jumpToFrame(0)

        self.gif_direction = 1

        self.gif_timer = QTimer(self)

        self.gif_timer.timeout.connect(
            self.advance_gif_frame
        )

        if self.jarvis_movie.frameCount() > 1:

            self.schedule_next_gif_frame()

        else:

            self.jarvis_movie.setPaused(False)

            print("[JARVIS] Using normal GIF playback.")

    def advance_gif_frame(self):

        if self.jarvis_movie is None:
            return

        frame_count = self.jarvis_movie.frameCount()

        if frame_count <= 1:
            return

        current_frame = self.jarvis_movie.currentFrameNumber()

        next_frame = current_frame + self.gif_direction

        if next_frame >= frame_count:

            self.gif_direction = -1

            next_frame = frame_count - 2

        elif next_frame < 0:

            self.gif_direction = 1

            next_frame = 1

        self.jarvis_movie.jumpToFrame(next_frame)

        self.schedule_next_gif_frame()

    def schedule_next_gif_frame(self):

        if self.jarvis_movie is None:
            return

        delay = self.jarvis_movie.nextFrameDelay()

        if delay <= 0:
            delay = 40

        if self.gif_timer is not None:

            self.gif_timer.start(max(20, delay))

    # =========================================
    # CHAT
    # =========================================

    def build_chat(self, parent):

        chat_panel = QFrame()

        chat_panel.setObjectName("Panel")

        chat_panel.setMinimumWidth(320)

        chat_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        layout = QVBoxLayout(chat_panel)

        layout.setContentsMargins(12, 12, 12, 12)

        layout.setSpacing(10)

        header = QHBoxLayout()

        title = QLabel("◈  JARVIS TERMINAL")

        title.setObjectName("PanelTitle")

        self.chat_status_label = QLabel("● CONNECTED")

        self.chat_status_label.setStyleSheet("""
            color: #00E9A2;
            font-size: 10px;
            font-weight: bold;
        """)

        header.addWidget(title)

        header.addStretch()

        header.addWidget(self.chat_status_label)

        layout.addLayout(header)

        divider = QFrame()

        divider.setFixedHeight(1)

        divider.setStyleSheet(
            "background-color:#10436B;border:none;"
        )

        layout.addWidget(divider)

        self.chat_display = QTextBrowser()

        self.chat_display.setMinimumHeight(200)

        self.chat_display.setFrameShape(QFrame.Shape.NoFrame)

        self.chat_display.setOpenExternalLinks(True)

        self.chat_display.document().setDocumentMargin(7)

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
                border-radius: 12px;
            }
        """)

        input_layout = QHBoxLayout(input_frame)

        input_layout.setContentsMargins(8, 5, 8, 5)

        input_layout.setSpacing(6)

        self.input_box = QLineEdit()

        self.input_box.setPlaceholderText("Message JARVIS...")

        self.input_box.setMinimumHeight(42)

        self.input_box.returnPressed.connect(
            self.send_message
        )

        self.send_button = QPushButton("➤")

        self.send_button.setFixedSize(45, 42)

        self.send_button.setStyleSheet("""
            QPushButton {
                background-color: #087AB9;
                border: 1px solid #35BFFF;
                border-radius: 8px;
                font-size: 20px;
                color: white;
            }

            QPushButton:hover {
                background-color: #159FE8;
            }

            QPushButton:disabled {
                background-color: #10283B;
                color: #687987;
            }
        """)

        self.send_button.clicked.connect(
            self.send_message
        )

        input_layout.addWidget(self.input_box, 1)

        input_layout.addWidget(self.send_button)

        layout.addWidget(input_frame)

        parent.addWidget(chat_panel, 1)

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

        html = f"""
        <table width="100%" cellpadding="0" cellspacing="0"
               border="0"
               style="border-collapse:collapse;">

            <tr>

                <td bgcolor="{background}"
                    align="{alignment}"
                    style="padding:10px;">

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

        cursor.movePosition(
            QTextCursor.MoveOperation.End
        )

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

        if (
            self.chat_worker is not None
            and self.chat_worker.isRunning()
        ):
            return

        self.add_chat_message("YOU", message)

        self.current_conversation.append(message)

        self.input_box.clear()

        # CHECK LOCAL COMMANDS FIRST

        result = self.process_local_command(message)

        if result is not None:

            self.add_chat_message("JARVIS", result)

            self.input_box.setFocus()

            return

        # AI BACKEND

        if self.jarvis is None:

            self.add_chat_message(
                "JARVIS",
                "The AI backend could not be initialized. "
                "Please check your configuration and restart Jarvis."
            )

            return

        self.input_box.setDisabled(True)

        self.send_button.setDisabled(True)

        self.chat_status_label.setText("● THINKING")

        self.chat_status_label.setStyleSheet("""
            color: #FFD166;
            font-size: 10px;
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
    # LOCAL COMMAND PROCESSOR
    # TEXT ONLY - NO SYSTEM CONTROL
    # =========================================

    def process_local_command(self, message):

        text = message.lower().strip()

        # AI-controlled volume and brightness are not implemented yet.
        # Intercept action requests here so the AI backend cannot claim
        # that it changed a setting when no change was actually made.

        control_patterns = [
            # Increase / decrease / set / adjust volume or brightness.
            r"\\b(increase|raise|boost|turn\\s+up|up)\\b.*\\b(volume|brightness|sound)\\b",
            r"\\b(decrease|lower|reduce|turn\\s+down|down)\\b.*\\b(volume|brightness|sound)\\b",
            r"\\b(set|change|adjust)\\b.*\\b(volume|brightness)\\b",
            r"\\b(volume|brightness|sound)\\b.*\\b(increase|raise|boost|decrease|lower|reduce|set|change|adjust)\\b",

            # Common conversational ways of requesting the same actions.
            r"\\b(make\\s+(it|the\\s+sound)\\s+(louder|quieter|brighter|dimmer))\\b",
            r"\\b(turn|switch)\\s+(the\\s+)?(volume|sound|brightness)\\s+(up|down|higher|lower)\\b",
            r"\\b(mute|unmute)\\b",
            r"\\b(turn\\s+off|turn\\s+on)\\s+(the\\s+)?sound\\b",
        ]

        if any(re.search(pattern, text) for pattern in control_patterns):

            return (
                "AI volume and brightness control are not implemented yet, "
                "so I haven't changed your system settings. "
                "Please use the Quick Actions panel to adjust them."
            )

        return None

    # =========================================
    # AI RESPONSE
    # =========================================

    def handle_ai_response(self, response):

        self.tasks = load_tasks()

        self.update_task_list()

        self.add_chat_message("JARVIS", response)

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

        if self.jarvis is None:

            self.chat_status_label.setText("● BACKEND ERROR")

            self.chat_status_label.setStyleSheet(
                "color:#FF526F;font-size:10px;font-weight:bold;"
            )

        else:

            self.chat_status_label.setText("● CONNECTED")

            self.chat_status_label.setStyleSheet("""
                color: #00E9A2;
                font-size: 10px;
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
    # UPDATE TASK LIST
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

        try:

            if TASK_STATUS_FILE.exists():

                with open(
                    TASK_STATUS_FILE,
                    "r",
                    encoding="utf-8"
                ) as file:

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

                    display_text = (
                        f"  ✓   {index}.   {task}  [COMPLETED]"
                    )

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
                    QSize(
                        0,
                        max(55, estimated_lines * 25 + 20)
                    )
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
    # QUICK ACTIONS PANEL
    # =========================================

    def create_quick_actions_panel(self):

        if self.quick_actions_panel is not None:
            return

        panel = QFrame(self.centralWidget())

        panel.setObjectName("QuickActionsPanel")

        panel.setFixedWidth(225)

        panel.setStyleSheet("""

            QFrame#QuickActionsPanel {
                background-color: #061321;
                border: 1px solid #168BC5;
                border-radius: 12px;
            }

            QLabel {
                color: #45C4FF;
                font-size: 13px;
                font-weight: bold;
                letter-spacing: 1px;
                padding: 5px;
            }

            QPushButton {
                background-color: #091E30;
                color: #BDEBFF;
                border: 1px solid #145078;
                border-radius: 8px;
                padding: 11px;
                text-align: left;
            }

            QPushButton:hover {
                background-color: #103B5D;
                border: 1px solid #39BFFF;
            }

        """)

        panel_layout = QVBoxLayout(panel)

        panel_layout.setContentsMargins(12, 12, 12, 12)

        panel_layout.setSpacing(8)

        title = QLabel("⚡ QUICK ACTIONS")

        panel_layout.addWidget(title)

        actions = [

            ("▦  Applications", "open_apps"),

            ("☼  Brightness +10%", "increase_brightness"),

            ("☼  Brightness -10%", "decrease_brightness"),

            ("◖))  Volume +10%", "increase_volume"),

            ("◖))  Volume -10%", "decrease_volume"),

            ("🔇  Mute", "mute_volume"),

            ("🔊  Unmute", "unmute_volume"),

            ("◈  Games", "open_games"),

            ("🔒  Lock PC", "lock_pc"),

        ]

        self.quick_action_widgets = [panel]

        for button_text, method_name in actions:

            button = QPushButton(button_text)

            button.setMinimumHeight(40)

            button.installEventFilter(self)

            self.quick_action_widgets.append(button)

            button.clicked.connect(
                lambda checked=False, m=method_name:
                self.execute_quick_action(m)
            )

            panel_layout.addWidget(button)

        panel.installEventFilter(self)

        panel.adjustSize()

        panel.hide()

        self.quick_actions_panel = panel

    # =========================================
    # SHOW QUICK ACTIONS
    # =========================================

    def show_quick_actions(self):

        self.quick_actions_hide_timer.stop()

        self.create_quick_actions_panel()

        button_position = self.quick_actions_button.mapTo(
            self.centralWidget(),
            QPoint(0, 0)
        )

        panel = self.quick_actions_panel

        x = 65 + 8

        y = (
            button_position.y()
            - panel.height() // 2
            + self.quick_actions_button.height() // 2
        )

        y = max(10, y)

        max_y = (
            self.centralWidget().height()
            - panel.height()
            - 10
        )

        y = min(y, max(10, max_y))

        panel.move(x, y)

        panel.show()

        panel.raise_()

    # =========================================
    # HIDE QUICK ACTIONS
    # =========================================

    def hide_quick_actions(self):

        if self.quick_actions_panel is not None:

            self.quick_actions_panel.hide()

    # =========================================
    # EXECUTE QUICK ACTION
    # =========================================

    def execute_quick_action(self, method_name):

        action = getattr(
            self.quick_actions,
            method_name,
            None
        )

        if action is None:

            self.add_chat_message(
                "JARVIS",
                "This quick action is unavailable."
            )

            return

        try:

            result = action()

        except Exception as error:

            result = f"Action failed: {error}"

        self.add_chat_message(
            "JARVIS",
            result
        )

        self.hide_quick_actions()

    # =========================================
    # HOVER EVENT HANDLING
    # =========================================

    def eventFilter(self, watched, event):

        quick_button = getattr(
            self,
            "quick_actions_button",
            None
        )

        if watched == quick_button:

            if event.type() == QEvent.Type.Enter:

                self.show_quick_actions()

            elif event.type() == QEvent.Type.Leave:

                self.quick_actions_hide_timer.start(500)

        elif watched in self.quick_action_widgets:

            if event.type() == QEvent.Type.Enter:

                self.quick_actions_hide_timer.stop()

            elif event.type() == QEvent.Type.Leave:

                self.quick_actions_hide_timer.start(500)

        return super().eventFilter(watched, event)

    # =========================================
    # CLOSE EVENT
    # =========================================

    def closeEvent(self, event):

        save_tasks(self.tasks)

        self.clock_timer.stop()

        self.system_timer.stop()

        self.gpu_timer.stop()

        self.quick_actions_hide_timer.stop()

        if self.gif_timer is not None:

            self.gif_timer.stop()

        if self.jarvis_movie is not None:

            self.jarvis_movie.stop()

        if (
            self.chat_worker is not None
            and self.chat_worker.isRunning()
        ):

            self.chat_worker.wait()

        event.accept()


# =========================================
# RUN APPLICATION
# =========================================

if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = MainWindow()

    window.show()

    sys.exit(app.exec())