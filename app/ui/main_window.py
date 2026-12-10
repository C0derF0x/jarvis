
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

from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QMovie


# =========================================
# PATHS
# =========================================

ASSETS = Path(__file__).parent / "assets"

# Store tasks in the project directory.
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
