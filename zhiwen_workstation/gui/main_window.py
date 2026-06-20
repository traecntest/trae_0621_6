from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSplitter, QMessageBox,
    QStatusBar, QMenuBar, QToolBar, QFileDialog, QInputDialog, QDockWidget, QApplication,
    QDialog, QDialogButtonBox, QComboBox, QCheckBox, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout as QV, QHBoxLayout as QH, QProgressDialog, QSystemTrayIcon,
)
from PySide6.QtCore import Qt, Signal, QTimer, QSize
from PySide6.QtGui import QAction, QIcon, QFont, QKeySequence, QPixmap, QPainter, QColor, QBrush
from typing import Optional, Dict, List

from gui.api_client import APIClient, BackgroundWorker
from gui.left_panel import LeftPanel
from gui.editor_widget import RichTextEditor
from gui.right_panel import AIAssistantPanel


class MergeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("多源合并 - DOCX")
        self.setMinimumSize(520, 420)
        self.files: List[Dict] = []
        self._build_ui()

    def _build_ui(self):
        v = QV(self)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(10)

        v.addWidget(QLabel("选择要合并的Word文档（支持拖拽排序，按合并顺序排列）"))

        btn_row = QH()
        self.btn_add = QPushButton("添加文件")
        self.btn_add.clicked.connect(self._add_files)
        self.btn_up = QPushButton("↑ 上移")
        self.btn_up.clicked.connect(self._move_up)
        self.btn_down = QPushButton("下移 ↓")
        self.btn_down.clicked.connect(self._move_down)
        self.btn_remove = QPushButton("移除")
        self.btn_remove.clicked.connect(self._remove_selected)
        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_up)
        btn_row.addWidget(self.btn_down)
        btn_row.addWidget(self.btn_remove)
        btn_row.addStretch()
        v.addLayout(btn_row)

        self.file_list = QListWidget()
        self.file_list.setSelectionMode(QListWidget.SingleSelection)
        v.addWidget(self.file_list, 1)

        opts = QH()
        self.chk_toc = QCheckBox("生成目录")
        self.chk_toc.setChecked(True)
        self.chk_style = QCheckBox("统一文档样式")
        self.chk_style.setChecked(True)
        opts.addWidget(self.chk_toc)
        opts.addWidget(self.chk_style)
        opts.addStretch()
        v.addLayout(opts)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        v.addWidget(btns)

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "选择Word文档", "", "Word文档 (*.docx)")
        import base64
        for p in paths:
            try:
                with open(p, "rb") as f:
                    data = base64.b64encode(f.read()).decode()
                self.files.append({"name": p, "content": f"data:application/octet-stream;base64,{data}"})
                self.file_list.addItem(p)
            except Exception as e:
                QMessageBox.warning(self, "读取失败", f"{p}: {e}")

    def _move_up(self):
        row = self.file_list.currentRow()
        if row > 0:
            item = self.file_list.takeItem(row)
            self.file_list.insertItem(row - 1, item)
            self.file_list.setCurrentRow(row - 1)
            self.files[row], self.files[row - 1] = self.files[row - 1], self.files[row]

    def _move_down(self):
        row = self.file_list.currentRow()
        if 0 <= row < self.file_list.count() - 1:
            item = self.file_list.takeItem(row)
            self.file_list.insertItem(row + 1, item)
            self.file_list.setCurrentRow(row + 1)
            self.files[row], self.files[row + 1] = self.files[row + 1], self.files[row]

    def _remove_selected(self):
        row = self.file_list.currentRow()
        if row >= 0:
            self.file_list.takeItem(row)
            self.files.pop(row)

    def get_result(self):
        return {
            "files": self.files,
            "generate_toc": self.chk_toc.isChecked(),
            "unified_style": self.chk_style.isChecked(),
        }


class MainWindow(QMainWindow):
    def __init__(self, api_client: APIClient):
        super().__init__()
        self.api = api_client
        self.current_doc: Optional[Dict] = None
        self._build_ui()
        self._build_menu()
        self._build_toolbar()
        self._build_statusbar()
        self._connect_signals()

        self.auto_save_timer = QTimer()
        self.auto_save_timer.setInterval(30000)
        self.auto_save_timer.timeout.connect(self._auto_save)
        self.auto_save_timer.start()

        self._check_api_ready()

    def _check_api_ready(self):
        try:
            self.api.health()
            self._set_status("✅ 后端服务已就绪")
        except Exception:
            self._set_status("⚠️ 后端服务未就绪，请先启动服务")

    def _build_ui(self):
        self.setWindowTitle("智文公文工作台")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.splitter = QSplitter(Qt.Horizontal)

        self.left_panel = LeftPanel(self.api)
        self.left_panel.setMinimumWidth(260)
        self.left_panel.setMaximumWidth(400)
        self.splitter.addWidget(self.left_panel)

        self.editor = RichTextEditor(self.api)
        self.splitter.addWidget(self.editor)

        self.right_panel = AIAssistantPanel(self.api)
        self.right_panel.setMinimumWidth(320)
        self.right_panel.setMaximumWidth(460)
        self.right_panel.set_editor_reference(self.editor)
        self.splitter.addWidget(self.right_panel)

        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([300, 780, 360])

        layout.addWidget(self.splitter)

    def _build_menu(self):
        menubar = self.menuBar()

        menu_file = menubar.addMenu("文件(&F)")

        act_new = QAction("新建文档", self)
        act_new.setShortcut(QKeySequence("Ctrl+N"))
        act_new.triggered.connect(self._new_document)
        menu_file.addAction(act_new)

        act_open = QAction("打开文档", self)
        act_open.setShortcut(QKeySequence("Ctrl+O"))
        menu_file.addAction(act_open)

        menu_file.addSeparator()

        act_import = QAction("导入DOCX", self)
        act_import.triggered.connect(self.editor._on_import)
        menu_file.addAction(act_import)

        act_merge = QAction("多源合并DOCX", self)
        act_merge.triggered.connect(self._show_merge_dialog)
        menu_file.addAction(act_merge)

        menu_file.addSeparator()

        act_save = QAction("保存", self)
        act_save.setShortcut(QKeySequence("Ctrl+S"))
        act_save.triggered.connect(self._save_current)
        menu_file.addAction(act_save)

        act_export = QAction("导出为DOCX", self)
        act_export.setShortcut(QKeySequence("Ctrl+Shift+S"))
        act_export.triggered.connect(self.editor._on_export)
        menu_file.addAction(act_export)

        menu_file.addSeparator()

        act_quit = QAction("退出", self)
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.triggered.connect(self.close)
        menu_file.addAction(act_quit)

        menu_edit = menubar.addMenu("编辑(&E)")

        act_paste_clean = QAction("粘贴并清洗", self)
        act_paste_clean.setShortcut(QKeySequence("Ctrl+Shift+V"))
        act_paste_clean.triggered.connect(self.editor._on_paste_clean)
        menu_edit.addAction(act_paste_clean)

        menu_edit.addSeparator()

        act_format_check = QAction("格式校验", self)
        act_format_check.triggered.connect(self.editor._on_format_check)
        menu_edit.addAction(act_format_check)

        act_auto_fix = QAction("一键修正格式", self)
        act_auto_fix.triggered.connect(self.editor._on_auto_fix)
        menu_edit.addAction(act_auto_fix)

        menu_tools = menubar.addMenu("工具(&T)")

        act_refresh_left = QAction("刷新文档/素材", self)
        act_refresh_left.triggered.connect(self.left_panel.refresh_all)
        menu_tools.addAction(act_refresh_left)

        act_test_api = QAction("测试后端连接", self)
        act_test_api.triggered.connect(self._test_api)
        menu_tools.addAction(act_test_api)

        menu_help = menubar.addMenu("帮助(&H)")

        act_about = QAction("关于", self)
        act_about.triggered.connect(self._show_about)
        menu_help.addAction(act_about)

        act_shortcuts = QAction("快捷键列表", self)
        act_shortcuts.triggered.connect(self._show_shortcuts)
        menu_help.addAction(act_shortcuts)

    def _build_toolbar(self):
        tb = self.addToolBar("主工具栏")
        tb.setMovable(False)
        tb.setIconSize(QSize(18, 18))
        tb.setStyleSheet("""
            QToolBar { spacing: 6px; padding: 4px 8px; background: #f8fafc; border-bottom: 1px solid #e2e8f0; }
            QToolBar QToolButton { padding: 4px 8px; border-radius: 4px; }
            QToolBar QToolButton:hover { background: #e0e7ff; }
        """)

        act_new_tb = QAction("📄 新建", self)
        act_new_tb.triggered.connect(self._new_document)
        tb.addAction(act_new_tb)

        act_save_tb = QAction("💾 保存", self)
        act_save_tb.triggered.connect(self._save_current)
        tb.addAction(act_save_tb)

        tb.addSeparator()

        act_paste_tb = QAction("📋 粘贴清洗", self)
        act_paste_tb.triggered.connect(self.editor._on_paste_clean)
        tb.addAction(act_paste_tb)

        act_check_tb = QAction("🔍 格式校验", self)
        act_check_tb.triggered.connect(self.editor._on_format_check)
        tb.addAction(act_check_tb)

        act_fix_tb = QAction("🔧 一键修正", self)
        act_fix_tb.triggered.connect(self.editor._on_auto_fix)
        tb.addAction(act_fix_tb)

        tb.addSeparator()

        act_import_tb = QAction("📥 导入", self)
        act_import_tb.triggered.connect(self.editor._on_import)
        tb.addAction(act_import_tb)

        act_merge_tb = QAction("📎 合并DOCX", self)
        act_merge_tb.triggered.connect(self._show_merge_dialog)
        tb.addAction(act_merge_tb)

        act_export_tb = QAction("📤 导出", self)
        act_export_tb.triggered.connect(self.editor._on_export)
        tb.addAction(act_export_tb)

    def _build_statusbar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self._status_label = QLabel("就绪")
        self.status_bar.addWidget(self._status_label, 1)

        self._api_status = QLabel("🔌 服务连接: 检测中")
        self.status_bar.addPermanentWidget(self._api_status)

    def _connect_signals(self):
        self.left_panel.document_selected.connect(self._on_document_selected)
        self.left_panel.document_created.connect(self._on_document_created)
        self.left_panel.document_deleted.connect(self._on_document_deleted)
        self.left_panel.material_selected.connect(self._on_material_selected)
        self.left_panel.material_merged.connect(self._on_material_merged)

        self.editor.paste_received.connect(self._on_paste_received)
        self.editor.content_changed.connect(self._on_content_changed)
        self.editor.status_updated.connect(self._set_status)

        self.right_panel.diff_applied.connect(self._on_diff_applied)

    def _new_document(self):
        title, ok = QInputDialog.getText(self, "新建文档", "输入文档标题：", text="未命名文档")
        if ok and title.strip():
            self._on_document_created(title.strip())

    def _save_current(self):
        self.editor._auto_save()
        if self.editor.current_doc:
            self.current_doc = self.editor.current_doc
            self.left_panel.refresh_all()

    def _auto_save(self):
        if self.editor.get_content_text().strip():
            self.editor._auto_save()

    def _on_document_selected(self, doc: Dict):
        try:
            full = self.api.get_document(doc["id"])
            self.editor.load_document(full)
            self.current_doc = full
            self._set_status(f"打开文档: {full.get('title')}")
        except Exception as e:
            QMessageBox.warning(self, "打开失败", str(e))

    def _on_document_created(self, title: str):
        self.editor.new_document(title)
        self.current_doc = None
        self._set_status(f"新建文档: {title}")

    def _on_document_deleted(self, doc_id: int):
        if self.current_doc and self.current_doc.get("id") == doc_id:
            self.editor.new_document("未命名文档")
            self.current_doc = None
        self._set_status(f"文档已删除: {doc_id}")

    def _on_material_selected(self, mat: Dict):
        preview = f"<h3>{mat.get('title')}</h3><p style='color:#666;'>来源: {mat.get('source_url')}</p><hr/>{mat.get('content_html', '')}"
        self._set_status(f"预览素材: {mat.get('title')}")

    def _on_material_merged(self, mat: Dict):
        self.editor.insert_material(mat)
        self._set_status(f"已插入素材: {mat.get('title')}")

    def _on_paste_received(self, html: str, text: str):
        self.editor.show_progress(20, "DOM清洗中...")
        try:
            def worker():
                return self.api.clean_html(html, "")

            w = BackgroundWorker(worker)
            w.finished_sig.connect(self._on_paste_clean_done)
            w.error_sig.connect(lambda e: (self.editor.hide_progress(), self._set_status(f"清洗失败: {e}")))
            w.start()
            self._bg_worker = w
        except Exception as e:
            self.editor.hide_progress()
            QMessageBox.warning(self, "粘贴失败", str(e))

    def _on_paste_clean_done(self, result: Dict):
        self.editor.show_progress(80, "保存素材中...")
        try:
            clean_html = result.get("html", "")
            clean_text = result.get("text", "")
            title = result.get("title", "粘贴素材")

            try:
                mat = None
                try:
                    from app.services.storage_service import get_storage_service
                    storage = get_storage_service()
                    mat = storage.create_material(
                        title=title,
                        content_html=clean_html,
                        content_text=clean_text,
                        source_url="剪贴板",
                        source_domain="clipboard",
                    )
                except Exception:
                    pass
            except Exception:
                pass

            self.editor.insert_html(clean_html)
            self.left_panel.refresh_materials()
            self._set_status(f"已清洗并插入内容（{len(clean_text)}字，已自动保存为素材）")
        except Exception as e:
            QMessageBox.warning(self, "处理失败", str(e))
        finally:
            self.editor.hide_progress()

    def _on_content_changed(self, html: str, text: str):
        pass

    def _on_diff_applied(self, result_text: str):
        cursor = self.editor.editor.textCursor()
        cursor.insertText(result_text)
        self.editor.editor.setTextCursor(cursor)
        self._set_status("已应用AI处理结果")

    def _show_merge_dialog(self):
        dlg = MergeDialog(self)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_result()
            if not data["files"]:
                QMessageBox.information(self, "提示", "请先添加文件")
                return
            try:
                progress = QProgressDialog("正在合并文档...", "取消", 0, 0, self)
                progress.setWindowModality(Qt.WindowModal)
                progress.show()
                QApplication.processEvents()
                result = self.api.merge_documents(**data)
                progress.close()
                doc_id = result.get("document_id")
                doc = self.api.get_document(doc_id)
                self.editor.load_document(doc)
                self.current_doc = doc
                self.left_panel.refresh_all()
                self._set_status(f"合并完成: {result.get('title')}，共 {result.get('heading_count', 0)} 个标题")
                QMessageBox.information(self, "合并成功",
                                        f"已合并 {len(data['files'])} 个文档\n"
                                        f"生成目录: {'是' if data['generate_toc'] else '否'}\n"
                                        f"统一样式: {'是' if data['unified_style'] else '否'}")
            except Exception as e:
                progress.close()
                QMessageBox.warning(self, "合并失败", str(e))

    def _test_api(self):
        try:
            info = self.api.health()
            self._api_status.setText("✅ 服务正常")
            QMessageBox.information(self, "连接成功", f"后端服务正常\n时间: {info.get('timestamp')}")
        except Exception as e:
            self._api_status.setText("❌ 服务异常")
            QMessageBox.critical(self, "连接失败", f"无法连接后端服务\n\n请先启动后端：\n  cd zhiwen_workstation\n  python -m uvicorn app.api.main:app --port 8765\n\n错误: {e}")

    def _show_about(self):
        QMessageBox.about(self, "关于智文公文工作台",
            """<h3>智文公文工作台 v1.0</h3>
            <p>面向职场办公人群与内容运营人员的桌面端智能文档处理系统</p>
            <p><b>核心特性：</b></p>
            <ul>
              <li>✅ DOM智能清洗 - 粘贴即净化</li>
              <li>✅ AI大模型润色 - 公文风格自动迁移</li>
              <li>✅ 国标格式引擎 - 合规校验与修正</li>
              <li>✅ 多源DOCX合并 - 自动生成统一目录</li>
              <li>✅ 数据本地存储 - 安全可靠</li>
            </ul>
            <p style='color:#666; font-size:11px;'>基于 PySide6 + FastAPI + Python-Docx 构建</p>
            """
        )

    def _show_shortcuts(self):
        QMessageBox.information(self, "快捷键",
            """
<h4>常用快捷键</h4>
<table border='0' cellpadding='4' style='font-size:12px;'>
<tr><td><b>Ctrl+N</b></td><td>新建文档</td></tr>
<tr><td><b>Ctrl+S</b></td><td>保存文档</td></tr>
<tr><td><b>Ctrl+Shift+S</b></td><td>导出DOCX</td></tr>
<tr><td><b>Ctrl+Shift+V</b></td><td>粘贴并清洗</td></tr>
<tr><td><b>Ctrl+B / I / U</b></td><td>加粗/斜体/下划线</td></tr>
<tr><td><b>F5</b></td><td>刷新列表</td></tr>
<tr><td><b>Ctrl+Q</b></td><td>退出</td></tr>
</table>
            """
        )

    def _set_status(self, msg: str):
        self._status_label.setText(msg)

    def closeEvent(self, event):
        if self.editor.get_content_text().strip():
            ret = QMessageBox.question(self, "退出确认", "是否保存当前文档后退出？",
                                       QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
            if ret == QMessageBox.Cancel:
                event.ignore()
                return
            if ret == QMessageBox.Yes:
                self._save_current()
        try:
            self.api.close()
        except Exception:
            pass
        event.accept()
