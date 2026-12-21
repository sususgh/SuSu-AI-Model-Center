from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QFileDialog, QListWidget, QMainWindow, QMessageBox, QPushButton, QProgressBar,
    QSplitter, QStatusBar, QTextEdit, QVBoxLayout, QWidget, QGroupBox,
)

from .catalog import default_model, search_models
from .config import app_data_dir, default_model_root
from .deployer import deploy_model
from .hardware import list_drives, system_summary
from .installed import list_installed_models, uninstall_model
from .runtime import LlamaCppRuntime
from .runtime_installer import install_llama_cpp_cpu
from .network import NetworkSettings, create_session, diagnose_endpoint, load_settings, save_settings


class Worker(QThread):
    message = Signal(str)
    finished_path = Signal(str)
    failed = Signal(str)

    def __init__(self, model_id: str, destination: Path, token: str = "", proxy_url: str = "") -> None:
        super().__init__()
        self.model_id = model_id
        self.destination = destination
        self.token = token
        self.proxy_url = proxy_url

    def run(self) -> None:
        try:
            result = deploy_model(
                self.model_id, self.destination, self.token,
                progress=lambda text: self.message.emit(text),
                proxy_url=self.proxy_url,
            )
            self.finished_path.emit(str(result))
        except Exception as exc:  # surfaced in the UI for the user
            self.failed.emit(str(exc))


class RuntimeInstallWorker(QThread):
    message = Signal(str)
    installed = Signal(str)
    failed = Signal(str)

    def __init__(self, runtime_root: Path, proxy_url: str = "") -> None:
        super().__init__()
        self.runtime_root = runtime_root
        self.proxy_url = proxy_url

    def run(self) -> None:
        try:
            executable = install_llama_cpp_cpu(
                self.runtime_root,
                progress=lambda text: self.message.emit(text),
                session=create_session(NetworkSettings(proxy_url=self.proxy_url)),
            )
            self.installed.emit(str(executable))
        except Exception as exc:
            self.failed.emit(str(exc))


class NetworkDiagnosticWorker(QThread):
    finished_result = Signal(dict)
    failed = Signal(str)

    def __init__(self, proxy_url: str) -> None:
        super().__init__()
        self.proxy_url = proxy_url

    def run(self) -> None:
        try:
            settings = NetworkSettings(proxy_url=self.proxy_url.strip())
            result = diagnose_endpoint("https://huggingface.co", settings)
            self.finished_result.emit(result)
        except Exception as exc:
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
        self.runtime: LlamaCppRuntime | None = None
        self.runtime_worker: RuntimeInstallWorker | None = None
        self.network_worker: NetworkDiagnosticWorker | None = None
        self.network_settings_path = app_data_dir() / "network-settings.json"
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
        self.search_button = QPushButton("Search models")
        self.search_button.clicked.connect(self.search)
        left_layout.addWidget(self.search_input)
        left_layout.addWidget(self.search_button)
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

        network_group = QGroupBox("Network resilience")
        network_layout = QVBoxLayout(network_group)
        self.proxy_input = QLineEdit()
        self.proxy_input.setPlaceholderText("Optional proxy: http://127.0.0.1:7890 or socks5h://127.0.0.1:1080")
        saved_network = load_settings(self.network_settings_path)
        self.proxy_input.setText(saved_network.proxy_url)
        network_layout.addWidget(QLabel("Proxy for connection diagnostics (download integration in progress)"))
        network_layout.addWidget(self.proxy_input)
        network_actions = QHBoxLayout()
        save_proxy = QPushButton("Save proxy settings")
        save_proxy.clicked.connect(self.save_network_settings)
        diagnose_network = QPushButton("Test Hugging Face connection")
        diagnose_network.clicked.connect(self.test_network)
        network_actions.addWidget(save_proxy)
        network_actions.addWidget(diagnose_network)
        network_layout.addLayout(network_actions)
        right_layout.addWidget(network_group)

        self.path_label = QLabel()
        self.path_label.setWordWrap(True)
        self.drive_combo.currentIndexChanged.connect(self.update_path)
        right_layout.addWidget(self.path_label)

        self.deploy_button = QPushButton("Deploy selected model")
        self.deploy_button.setMinimumHeight(44)
        self.deploy_button.clicked.connect(self.start_deploy)
        right_layout.addWidget(self.deploy_button)

        installed_group = QGroupBox("Installed models")
        installed_layout = QVBoxLayout(installed_group)
        self.installed_list = QListWidget()
        self.installed_list.setMinimumHeight(110)
        installed_layout.addWidget(self.installed_list)
        installed_actions = QHBoxLayout()
        refresh_installed = QPushButton("Refresh")
        refresh_installed.clicked.connect(self.refresh_installed_models)
        open_installed = QPushButton("Open folder")
        open_installed.clicked.connect(self.open_installed_model)
        remove_installed = QPushButton("Uninstall")
        remove_installed.clicked.connect(self.remove_installed_model)
        installed_actions.addWidget(refresh_installed)
        installed_actions.addWidget(open_installed)
        installed_actions.addWidget(remove_installed)
        installed_layout.addLayout(installed_actions)
        right_layout.addWidget(installed_group)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        right_layout.addWidget(self.progress)
        runtime_title = QLabel("Local runtime (GGUF via llama.cpp)")
        runtime_title.setStyleSheet("font-weight: 700; padding-top: 12px;")
        right_layout.addWidget(runtime_title)
        self.server_path = QLineEdit()
        self.server_path.setPlaceholderText("Automatically installed llama-server.exe path")
        install_runtime = QPushButton("Install / Update CPU runtime automatically")
        install_runtime.clicked.connect(self.install_runtime)
        right_layout.addWidget(install_runtime)
        browse_server = QPushButton("Browse server")
        browse_server.clicked.connect(self.browse_server)
        server_row = QHBoxLayout()
        server_row.addWidget(self.server_path)
        server_row.addWidget(browse_server)
        right_layout.addLayout(server_row)

        self.gguf_path = QLineEdit()
        self.gguf_path.setPlaceholderText("Path to a downloaded .gguf model file")
        browse_model = QPushButton("Browse GGUF")
        browse_model.clicked.connect(self.browse_gguf)
        model_row = QHBoxLayout()
        model_row.addWidget(self.gguf_path)
        model_row.addWidget(browse_model)
        right_layout.addLayout(model_row)

        runtime_buttons = QHBoxLayout()
        start_runtime = QPushButton("Start local API")
        start_runtime.clicked.connect(self.start_runtime)
        stop_runtime = QPushButton("Stop API")
        stop_runtime.clicked.connect(self.stop_runtime)
        runtime_buttons.addWidget(start_runtime)
        runtime_buttons.addWidget(stop_runtime)
        right_layout.addLayout(runtime_buttons)
        right_layout.addWidget(QLabel("When running, the default API address is http://127.0.0.1:8080/v1"))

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
        self.refresh_installed_models()

    def model_root(self) -> Path:
        value = self.drive_combo.currentData()
        if value:
            base = Path(value)
            return base / "SuSuAI" / "Models"
        return default_model_root()

    def refresh_installed_models(self) -> None:
        if not hasattr(self, "installed_list"):
            return
        self.installed_list.clear()
        for model in list_installed_models(self.model_root()):
            item = f"{model.model_id}  —  {model.path}"
            self.installed_list.addItem(item)
            self.installed_list.item(self.installed_list.count() - 1).setData(Qt.UserRole, str(model.path))
        if self.installed_list.count() == 0:
            self.installed_list.addItem("No registered models found on this drive.")
            self.installed_list.item(0).setFlags(Qt.NoItemFlags)

    def selected_installed_path(self) -> Path | None:
        item = self.installed_list.currentItem()
        if item is None:
            return None
        value = item.data(Qt.UserRole)
        return Path(value) if value else None

    def open_installed_model(self) -> None:
        path = self.selected_installed_path()
        if path is None:
            QMessageBox.information(self, "Installed models", "Select an installed model first.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def remove_installed_model(self) -> None:
        path = self.selected_installed_path()
        if path is None:
            QMessageBox.information(self, "Installed models", "Select an installed model first.")
            return
        answer = QMessageBox.question(
            self, "Uninstall model",
            f"Delete this model and all files in its model folder?\n\n{path}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            uninstall_model(self.model_root(), path)
            self.log.append(f"Uninstalled model: {path.name}")
            self.refresh_installed_models()
        except Exception as exc:
            self.show_error(str(exc))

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
            self.drive_combo.addItem("User profile storage", str(default_model_root().parent.parent))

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
        self.refresh_installed_models()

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
        self.search_button.setEnabled(False)
        self.log.append(f"Searching Hugging Face for: {query}")
        self.search_worker = SearchWorker(query)
        self.search_worker.results.connect(self.show_results)
        self.search_worker.failed.connect(self.show_error)
        self.search_worker.start()

    def show_results(self, entries: list) -> None:
        self.search_button.setEnabled(True)
        self.model_list.clear()
        for item in entries:
            gated = " [gated]" if item.gated else ""
            self.model_list.addItem(f"{item.model_id}{gated}")
        self.log.append(f"Found {len(entries)} model entries. Gated repositories may require provider approval and an access token.")

    def start_deploy(self) -> None:
        if self.worker and self.worker.isRunning():
            return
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
        try:
            destination.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.show_error(f"Cannot create the selected model directory: {exc}")
            return
        self.deploy_button.setEnabled(False)
        self.progress.show()
        self.log.append(f"Starting deployment: {model_id}. Checking model size and free disk space first.")
        self.worker = Worker(
            model_id, destination, self.token_input.text().strip(),
            load_settings(self.network_settings_path).proxy_url,
        )
        self.worker.message.connect(self.log.append)
        self.worker.finished_path.connect(self.deploy_finished)
        self.worker.failed.connect(self.deploy_failed)
        self.worker.start()

    def save_network_settings(self) -> None:
        try:
            settings = NetworkSettings(proxy_url=self.proxy_input.text().strip())
            save_settings(self.network_settings_path, settings)
            self.log.append("Network settings saved. TLS certificate verification remains enabled.")
            self.statusBar().showMessage("Network settings saved", 5000)
        except Exception as exc:
            self.show_error(str(exc))

    def test_network(self) -> None:
        if self.network_worker and self.network_worker.isRunning():
            return
        self.network_worker = NetworkDiagnosticWorker(self.proxy_input.text().strip())
        self.network_worker.finished_result.connect(self.network_test_finished)
        self.network_worker.failed.connect(self.show_error)
        self.log.append("Testing DNS, TLS validation, and HTTPS response from huggingface.co...")
        self.network_worker.start()

    def network_test_finished(self, result: dict) -> None:
        self.log.append("Network diagnostic: " + __import__("json").dumps(result, ensure_ascii=False))
        self.statusBar().showMessage(
            "Network test found a connection problem" if result.get("error") else "Network test completed",
            8000,
        )

    def install_runtime(self) -> None:
        if self.runtime_worker and self.runtime_worker.isRunning():
            return
        runtime_root = self.model_root().parent / "Runtime"
        self.runtime_worker = RuntimeInstallWorker(
            runtime_root, load_settings(self.network_settings_path).proxy_url
        )
        self.runtime_worker.message.connect(self.log.append)
        self.runtime_worker.installed.connect(self.runtime_installed)
        self.runtime_worker.failed.connect(self.show_error)
        self.log.append(f"Installing official llama.cpp CPU runtime under {runtime_root}")
        self.runtime_worker.start()

    def runtime_installed(self, executable: str) -> None:
        self.server_path.setText(executable)
        self.log.append("CPU runtime is ready. Select a downloaded GGUF model and start the local API.")
        self.statusBar().showMessage("llama.cpp CPU runtime installed", 10000)
        QMessageBox.information(self, "Runtime ready", f"Official CPU runtime installed:\n{executable}\n\nA compatible GGUF model is still required.")

    def browse_server(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select llama-server executable", "", "Executable (llama-server.exe);;All files (*)"
        )
        if path:
            self.server_path.setText(path)

    def browse_gguf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select GGUF model", "", "GGUF model (*.gguf);;All files (*)"
        )
        if path:
            self.gguf_path.setText(path)

    def start_runtime(self) -> None:
        executable = Path(self.server_path.text().strip())
        model_file = Path(self.gguf_path.text().strip())
        try:
            self.runtime = LlamaCppRuntime(executable)
            self.runtime.start(model_file)
            self.log.append("llama.cpp server process started. Allow time for model loading.")
            self.statusBar().showMessage("Local API starting at http://127.0.0.1:8080/v1", 10000)
        except Exception as exc:
            self.show_error(str(exc))

    def stop_runtime(self) -> None:
        if self.runtime:
            self.runtime.stop()
            self.log.append("Local API process stopped.")
            self.statusBar().showMessage("Local API stopped", 5000)

    def deploy_finished(self, path: str) -> None:
        self.progress.hide()
        self.deploy_button.setEnabled(True)
        gguf_files = list(Path(path).rglob("*.gguf"))
        if len(gguf_files) == 1:
            self.gguf_path.setText(str(gguf_files[0]))
        self.log.append(f"Model files saved to: {path}")
        self.refresh_installed_models()
        self.statusBar().showMessage("Model files downloaded. GGUF models can be launched with a compatible llama.cpp server.", 10000)
        QMessageBox.information(self, "Deployment downloaded", f"Model files downloaded to:\n{path}")

    def closeEvent(self, event) -> None:
        if (self.runtime_worker and self.runtime_worker.isRunning()) or (self.worker and self.worker.isRunning()) or (self.search_worker and self.search_worker.isRunning()) or (self.network_worker and self.network_worker.isRunning()):
            QMessageBox.warning(self, "Operation in progress", "Wait for the current download, search, network test, or runtime installation to finish before closing the application.")
            event.ignore()
            return
        if self.runtime:
            self.runtime.stop()
        event.accept()

    def deploy_failed(self, error: str) -> None:
        self.progress.hide()
        self.deploy_button.setEnabled(True)
        self.log.append(f"Deployment failed: {error}")
        QMessageBox.critical(self, "Deployment failed", error)

    def show_error(self, error: str) -> None:
        self.search_button.setEnabled(True)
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
