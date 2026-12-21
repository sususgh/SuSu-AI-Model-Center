from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMainWindow, QMessageBox, QPushButton, QProgressBar,
    QSplitter, QStatusBar, QTextEdit, QVBoxLayout, QWidget,
)

from .catalog import default_model, search_models
from .config import app_data_dir, default_model_root
from .deployer import deploy_model
from .hardware import format_bytes, list_drives, system_summary


class Worker(QThread):
    message = Signal(str)
    finished_path = Signal(str)
    failed = Signal(str)

    def __init__(self, model_id: str, destination: Path, token: str = "") -> None:
        super().__init__()
        self.model_id = model_id
        self.destination = destination
        self.token = token

    def run(self) -> None:
        try:
            result = deploy_model(
                self.model_id, self.destination, self.token,
                progress=lambda text: self.message.emit(text),
            )
            self.finished_path.emit(str(result))
        except Exception as exc:  # surfaced in the UI for the user
            self.failed.emit(str(exc))


class SearchWorker(QThread):
    results = Signal(list)
    failed = Signal(str)

    def __init__(self, query: str) -> None:
        super().__init__()
        self.query = query

    def run(self) -> None:
        try:
            self.results.emit(search_models(self.query))
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SuSu AI Model Center")
        self.resize(1100, 720)
        self.worker: Worker | None = None
        self.search_worker: SearchWorker | None = None
        self.selected_model = default_model().model_id
        self.drive_map: dict[str, Path] = {}

        root = QWidget()
        layout = QVBoxLayout(root)
        header = QLabel("SuSu AI Model Center  |  Global Model Hub")
        header.setStyleSheet("font-size: 24px; font-weight: 700; padding: 10px;")
        layout.addWidget(header)

        self.hardware_label = QLabel(system_summary())
        self.hardware_label.setWordWrap(True)
        layout.addWidget(self.hardware_label)

        splitter = QSplitter()
        left = QWidget()
        left_layout = QVBoxLayout(left)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search global Hugging Face model catalog…")
        search_button = QPushButton("Search models")
        search_button.clicked.connect(self.search)
        left_layout.addWidget(self.search_input)
        left_layout.addWidget(search_button)
        self.model_list = QListWidget()
        self.model_list.addItem(self.selected_model + "  (DeepSeek default)")
        self.model_list.currentTextChanged.connect(self.select_model)
        left_layout.addWidget(self.model_list)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        form = QFormLayout()
        self.model_id_input = QLineEdit(self.selected_model)
        self.model_id_input.setPlaceholderText("organization/model")
        form.addRow("Model repository ID", self.model_id_input)

        self.drive_combo = QComboBox()
        self.refresh_drives()
        form.addRow("Install drive", self.drive_combo)

        self.token_input = QLineEdit()
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.setPlaceholderText("Optional: token for gated/private models")
        form.addRow("Hugging Face token", self.token_input)
        right_layout.addLayout(form)

        self.path_label = QLabel()
        self.path_label.setWordWrap(True)
        self.drive_combo.currentIndexChanged.connect(self.update_path)
        right_layout.addWidget(self.path_label)

        deploy_button = QPushButton("Deploy selected model")
        deploy_button.setMinimumHeight(44)
        deploy_button.clicked.connect(self.start_deploy)
        right_layout.addWidget(deploy_button)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        right_layout.addWidget(self.progress)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        right_layout.addWidget(self.log)
        splitter.addWidget(right)
        splitter.setSizes([420, 680])
        layout.addWidget(splitter)

        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready")
        self.update_path()

    def refresh_drives(self) -> None:
        self.drive_combo.clear()
        self.drive_map.clear()
        drives = list_drives()
        preferred = None
        for drive in drives:
            if not drive.writable:
                continue
            key = drive.path
            self.drive_map[key] = Path(drive.path)
            self.drive_combo.addItem(drive.name, key)
            if os.name == "nt" and drive.path.upper().startswith("D:"):
                preferred = self.drive_combo.count() - 1
        if preferred is not None:
            self.drive_combo.setCurrentIndex(preferred)
        elif self.drive_combo.count() == 0:
            self.drive_combo.addItem("User profile storage", str(default_model_root()))

    def update_path(self) -> None:
        value = self.drive_combo.currentData()
        if value:
            base = Path(value)
            if os.name == "nt" and base.drive:
                target = base / "SuSuAI" / "Models"
            else:
                target = base / "SuSuAI" / "Models"
            self.path_label.setText(f"Model storage: {target}")
        else:
            self.path_label.setText("Model storage: unavailable")

    def select_model(self, text: str) -> None:
        model_id = text.split(" [gated]")[0].split("  (")[0].strip()
        if "/" in model_id:
            self.selected_model = model_id
            self.model_id_input.setText(model_id)

    def search(self) -> None:
        query = self.search_input.text().strip()
        if not query:
            QMessageBox.information(self, "Search", "Enter a model name or keyword.")
            return
        self.log.append(f"Searching Hugging Face for: {query}")
        self.search_worker = SearchWorker(query)
        self.search_worker.results.connect(self.show_results)
        self.search_worker.failed.connect(self.show_error)
        self.search_worker.start()

    def show_results(self, entries: list) -> None:
        self.model_list.clear()
        for item in entries:
            gated = " [gated]" if item.gated else ""
            self.model_list.addItem(f"{item.model_id}{gated}")
        self.log.append(f"Found {len(entries)} model entries. Gated repositories may require provider approval and an access token.")

    def start_deploy(self) -> None:
        model_id = self.model_id_input.text().strip()
        drive_value = self.drive_combo.currentData()
        if not model_id:
            QMessageBox.warning(self, "Missing model", "Select or enter a model repository ID.")
            return
        if not drive_value:
            QMessageBox.warning(self, "Missing drive", "No writable destination drive was found.")
            return
        base = Path(drive_value)
        destination = base / "SuSuAI" / "Models" if base.drive else base / "SuSuAI" / "Models"
        destination.mkdir(parents=True, exist_ok=True)
        self.progress.show()
        self.log.append(f"Starting deployment: {model_id}. Checking model size and free disk space first.")
        self.worker = Worker(model_id, destination, self.token_input.text().strip())
        self.worker.message.connect(self.log.append)
        self.worker.finished_path.connect(self.deploy_finished)
        self.worker.failed.connect(self.deploy_failed)
        self.worker.start()

    def deploy_finished(self, path: str) -> None:
        self.progress.hide()
        self.log.append(f"Model files saved to: {path}")
        self.statusBar().showMessage("Model files downloaded. Local runtime launch is not implemented in this milestone.", 10000)
        QMessageBox.information(self, "Deployment downloaded", f"Model files downloaded to:\n{path}")

    def deploy_failed(self, error: str) -> None:
        self.progress.hide()
        self.log.append(f"Deployment failed: {error}")
        QMessageBox.critical(self, "Deployment failed", error)

    def show_error(self, error: str) -> None:
        self.log.append(f"Error: {error}")
        QMessageBox.warning(self, "Operation failed", error)


def main() -> int:
    app_data_dir()
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
