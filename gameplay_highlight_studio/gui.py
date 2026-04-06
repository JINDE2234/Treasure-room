from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Iterable
import os
import subprocess
import sys

from PySide6.QtCore import QMimeData, QObject, QThread, Qt, Signal
from PySide6.QtGui import QAction, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from gameplay_highlight_studio.config import HighlightConfig, load_config
from gameplay_highlight_studio.processing import ProcessedVideo, collect_video_files, process_video


def _path_from_mime_data(mime_data: QMimeData) -> list[Path]:
    if not mime_data.hasUrls():
        return []
    paths: list[Path] = []
    for url in mime_data.urls():
        if url.isLocalFile():
            paths.append(Path(url.toLocalFile()))
    return paths


def _open_directory(path: Path) -> None:
    if sys.platform.startswith("linux"):
        subprocess.run(["xdg-open", str(path)], check=False)
        return
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
        return
    os.startfile(path)  # type: ignore[attr-defined]


class DropArea(QLabel):
    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setText(
            "把视频文件或文件夹拖到这里\n\n"
            "支持 mp4 / mkv / mov / webm / avi / m4v\n"
            "拖入后会自动开始分析和导出高光"
        )
        self.setStyleSheet(
            "QLabel {"
            "border: 2px dashed #6b7280;"
            "border-radius: 12px;"
            "padding: 28px;"
            "font-size: 16px;"
            "background: #111827;"
            "color: #f9fafb;"
            "}"
        )

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if _path_from_mime_data(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = _path_from_mime_data(event.mimeData())
        if paths:
            event.acceptProposedAction()
            self.files_dropped.emit(paths)
            return
        event.ignore()


class Worker(QObject):
    log = Signal(str)
    video_started = Signal(str)
    video_finished = Signal(object)
    batch_finished = Signal()
    failed = Signal(str)

    def __init__(
        self,
        inputs: list[Path],
        output_root: Path,
        config: HighlightConfig,
        make_reel: bool,
    ) -> None:
        super().__init__()
        self._inputs = inputs
        self._output_root = output_root
        self._config = config
        self._make_reel = make_reel

    def run(self) -> None:
        try:
            videos = collect_video_files([str(item) for item in self._inputs])
            if not videos:
                raise ValueError("没有可处理的视频文件。")

            for video_path in videos:
                self.video_started.emit(str(video_path))
                self.log.emit(f"开始处理: {video_path}")
                result = process_video(
                    video_path,
                    output_root=self._output_root,
                    config=self._config,
                    render_output=True,
                    make_reel=self._make_reel,
                    logger=self.log.emit,
                )
                self.video_finished.emit(result)
                self.log.emit(
                    f"完成: {video_path.name} -> {result.output_directory}"
                )
            self.batch_finished.emit()
        except Exception as exc:  # pragma: no cover - UI error handling
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Gameplay Highlight Studio")
        self.resize(1100, 720)

        self._thread: QThread | None = None
        self._worker: Worker | None = None
        self._results: list[ProcessedVideo] = []
        self._pending_batches: deque[list[Path]] = deque()

        self.output_root = Path.cwd() / "output"
        self.config_path: Path | None = None

        central = QWidget()
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(12)

        toolbar_layout = QHBoxLayout()
        self.output_edit = QLineEdit(str(self.output_root))
        self.output_edit.setReadOnly(True)
        choose_output_button = QPushButton("选择输出目录")
        choose_output_button.clicked.connect(self.choose_output_directory)
        add_files_button = QPushButton("选择视频或文件夹")
        add_files_button.clicked.connect(self.choose_inputs)
        choose_config_button = QPushButton("选择配置文件")
        choose_config_button.clicked.connect(self.choose_config_file)
        self.auto_reel_checkbox = QCheckBox("生成总集 highlight reel")
        self.auto_reel_checkbox.setChecked(True)
        self.config_edit = QLineEdit("使用默认配置")
        self.config_edit.setReadOnly(True)

        toolbar_layout.addWidget(QLabel("输出目录:"))
        toolbar_layout.addWidget(self.output_edit, stretch=1)
        toolbar_layout.addWidget(choose_output_button)
        toolbar_layout.addWidget(add_files_button)
        toolbar_layout.addWidget(choose_config_button)
        toolbar_layout.addWidget(self.auto_reel_checkbox)

        config_layout = QHBoxLayout()
        config_layout.addWidget(QLabel("当前配置:"))
        config_layout.addWidget(self.config_edit, stretch=1)

        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self.enqueue_paths)

        self.queue_list = QListWidget()
        self.queue_list.setAlternatingRowColors(True)

        self.result_list = QListWidget()
        self.result_list.itemDoubleClicked.connect(self.open_result_directory_from_item)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText("处理日志会显示在这里...")

        queue_panel = QWidget()
        queue_layout = QVBoxLayout(queue_panel)
        queue_layout.setContentsMargins(0, 0, 0, 0)
        queue_layout.addWidget(QLabel("待处理 / 已处理视频"))
        queue_layout.addWidget(self.queue_list)

        results_panel = QWidget()
        results_layout = QVBoxLayout(results_panel)
        results_layout.setContentsMargins(0, 0, 0, 0)
        results_layout.addWidget(QLabel("导出结果（双击可打开）"))
        results_layout.addWidget(self.result_list)

        bottom_splitter = QSplitter(Qt.Orientation.Horizontal)
        bottom_splitter.addWidget(queue_panel)
        bottom_splitter.addWidget(results_panel)
        bottom_splitter.setSizes([520, 520])

        root_layout.addLayout(toolbar_layout)
        root_layout.addLayout(config_layout)
        root_layout.addWidget(self.drop_area)
        root_layout.addWidget(bottom_splitter, stretch=1)
        root_layout.addWidget(QLabel("运行日志"))
        root_layout.addWidget(self.log_view, stretch=1)

        self.setCentralWidget(central)

        menu = self.menuBar().addMenu("文件")
        open_output_action = QAction("打开输出目录", self)
        open_output_action.triggered.connect(self.open_output_directory)
        menu.addAction(open_output_action)

    def choose_output_directory(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "选择输出目录", str(self.output_root))
        if selected:
            self.output_root = Path(selected)
            self.output_edit.setText(str(self.output_root))

    def choose_inputs(self) -> None:
        dialog = QFileDialog(self, "选择视频文件")
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
        dialog.setNameFilters(["视频文件 (*.mp4 *.mkv *.mov *.webm *.avi *.m4v)", "所有文件 (*)"])
        if dialog.exec():
            selected = [Path(item) for item in dialog.selectedFiles()]
            self.enqueue_paths(selected)
            return

        directory = QFileDialog.getExistingDirectory(self, "或选择一个包含视频的文件夹", str(Path.cwd()))
        if directory:
            self.enqueue_paths([Path(directory)])

    def choose_config_file(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "选择配置文件",
            str(Path.cwd()),
            "TOML 配置 (*.toml);;所有文件 (*)",
        )
        if selected:
            self.config_path = Path(selected)
            self.config_edit.setText(str(self.config_path))
            self.log(f"已加载配置文件: {self.config_path}")

    def enqueue_paths(self, paths: Iterable[Path]) -> None:
        normalized = [path.resolve() for path in paths]
        if not normalized:
            return

        self.log(f"收到拖拽/选择内容: {', '.join(str(path) for path in normalized)}")
        for path in normalized:
            self.queue_list.addItem(str(path))

        if self._thread is not None:
            self._pending_batches.append(normalized)
            self.log(
                "当前已有任务运行中，新增内容已加入等待队列，"
                f"剩余批次数: {len(self._pending_batches)}"
            )
            return

        self.start_worker(normalized)

    def start_worker(self, inputs: list[Path]) -> None:
        config = load_config(self.config_path)
        self._thread = QThread(self)
        self._worker = Worker(
            inputs=inputs,
            output_root=self.output_root,
            config=config,
            make_reel=self.auto_reel_checkbox.isChecked(),
        )
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.log.connect(self.log)
        self._worker.video_started.connect(self.on_video_started)
        self._worker.video_finished.connect(self.on_video_finished)
        self._worker.batch_finished.connect(self.on_batch_finished)
        self._worker.failed.connect(self.on_failed)

        self._thread.start()

    def on_video_started(self, video_path: str) -> None:
        self.statusBar().showMessage(f"处理中: {video_path}")

    def on_video_finished(self, result: ProcessedVideo) -> None:
        self._results.append(result)
        item = QListWidgetItem(
            f"{result.video.path.name} | {len(result.segments)} 段 | 输出: {result.output_directory}"
        )
        item.setData(Qt.ItemDataRole.UserRole, str(result.output_directory))
        self.result_list.addItem(item)
        self.statusBar().showMessage(f"完成: {result.video.path.name}")
        self.log(
            f"片段数: {len(result.segments)} | 计划文件: {result.plan_path}"
        )

    def on_batch_finished(self) -> None:
        self.cleanup_worker()
        if self._pending_batches:
            next_batch = self._pending_batches.popleft()
            self.log(f"开始处理等待队列，剩余批次数: {len(self._pending_batches)}")
            self.start_worker(next_batch)
            return

        self.log("全部任务处理完成。")
        self.statusBar().showMessage("全部任务处理完成")

    def on_failed(self, message: str) -> None:
        self.log(f"错误: {message}")
        self.statusBar().showMessage("处理失败")
        QMessageBox.critical(self, "处理失败", message)
        self.cleanup_worker()

    def cleanup_worker(self) -> None:
        if self._thread is None:
            return
        self._thread.quit()
        self._thread.wait()
        self._worker = None
        self._thread = None

    def open_output_directory(self) -> None:
        self.output_root.mkdir(parents=True, exist_ok=True)
        _open_directory(self.output_root)

    def open_result_directory_from_item(self, item: QListWidgetItem) -> None:
        output_directory = item.data(Qt.ItemDataRole.UserRole)
        if output_directory:
            _open_directory(Path(output_directory))

    def log(self, message: str) -> None:
        self.log_view.appendPlainText(message)


def run_gui() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Gameplay Highlight Studio")

    window = MainWindow()
    window.show()
    return app.exec()


def launch() -> int:
    return run_gui()


if __name__ == "__main__":
    raise SystemExit(run_gui())
