from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QTextEdit, QPushButton,
    QToolBar, QComboBox, QSpinBox, QColorDialog, QFontComboBox, QMessageBox,
    QFileDialog, QFrame, QStatusBar, QSplitter, QApplication, QProgressBar,
    QDockWidget, QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem,
    QHeaderView,
)
from PySide6.QtCore import Qt, Signal, QUrl, QSize, QObject, QEvent
from PySide6.QtGui import (
    QAction, QIcon, QFont, QTextCursor, QTextCharFormat, QTextDocument,
    QTextBlockFormat, QTextFormat, QPalette, QBrush, QColor, QKeySequence, QShortcut, QClipboard,
)
from typing import Optional, Dict, Any, List
import re
from bs4 import BeautifulSoup


class RichTextEditor(QWidget):
    content_changed = Signal(str, str)
    paste_received = Signal(str, str)
    status_updated = Signal(str)

    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.api = api_client
        self.current_doc: Optional[Dict] = None
        self._build_ui()
        self._connect_shortcuts()
        self._install_paste_filter()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        title_bar = QHBoxLayout()
        title_bar.setContentsMargins(12, 10, 12, 6)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("请输入文档标题...")
        self.title_edit.setFont(QFont("", 12, QFont.Bold))
        self.title_edit.setStyleSheet("""
            QLineEdit {
                border: none;
                border-bottom: 2px solid transparent;
                padding: 6px 4px;
                background: transparent;
            }
            QLineEdit:focus {
                border-bottom: 2px solid #2563eb;
            }
        """)
        self.title_edit.textChanged.connect(self._on_title_changed)
        title_bar.addWidget(self.title_edit, 1)

        self.source_label = QLabel("")
        self.source_label.setStyleSheet("color: #888; font-size: 11px;")
        title_bar.addWidget(self.source_label)

        main_layout.addLayout(title_bar)

        self.toolbar = QToolBar("格式工具栏")
        self.toolbar.setIconSize(QSize(16, 16))
        self.toolbar.setMovable(False)
        self._build_toolbar()
        main_layout.addWidget(self.toolbar)

        content_splitter = QSplitter(Qt.Vertical)

        self.editor = QTextEdit()
        self.editor.setAcceptRichText(True)
        self.editor.setStyleSheet("""
            QTextEdit {
                background: white;
                border: none;
                padding: 20px 40px;
                selection-background-color: #bfdbfe;
                font-family: "Microsoft YaHei", "SimSun", sans-serif;
                font-size: 14px;
                line-height: 1.8;
            }
        """)
        self.editor.textChanged.connect(self._on_text_changed)
        self.editor.cursorPositionChanged.connect(self._update_toolbar_state)
        content_splitter.addWidget(self.editor)

        self.issue_table = QTableWidget(0, 4)
        self.issue_table.setHorizontalHeaderLabels(["位置", "问题", "建议", "级别"])
        self.issue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.issue_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.issue_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.issue_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.issue_table.setMaximumHeight(180)
        self.issue_table.setAlternatingRowColors(True)
        self.issue_table.hide()
        content_splitter.addWidget(self.issue_table)

        content_splitter.setStretchFactor(0, 4)
        content_splitter.setStretchFactor(1, 1)

        main_layout.addWidget(content_splitter, 1)

        status_bar = QHBoxLayout()
        status_bar.setContentsMargins(12, 6, 12, 8)

        self.progress = QProgressBar()
        self.progress.setFixedWidth(200)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.hide()
        status_bar.addWidget(self.progress)

        status_bar.addStretch()

        self.char_count = QLabel("字数: 0")
        self.char_count.setStyleSheet("color: #666; font-size: 11px;")
        status_bar.addWidget(self.char_count)

        self.cursor_info = QLabel("行 1, 列 1")
        self.cursor_info.setStyleSheet("color: #888; font-size: 11px; padding-left: 16px;")
        status_bar.addWidget(self.cursor_info)

        main_layout.addLayout(status_bar)

    def _build_toolbar(self):
        tb = self.toolbar

        btn_paste = QPushButton("粘贴清洗")
        btn_paste.clicked.connect(self._on_paste_clean)
        tb.addWidget(btn_paste)
        tb.addSeparator()

        self.font_combo = QFontComboBox()
        self.font_combo.setFixedWidth(150)
        self.font_combo.currentFontChanged.connect(self._on_font_changed)
        tb.addWidget(self.font_combo)

        self.font_size = QSpinBox()
        self.font_size.setRange(8, 72)
        self.font_size.setValue(14)
        self.font_size.setFixedWidth(56)
        self.font_size.valueChanged.connect(self._on_font_size_changed)
        tb.addWidget(self.font_size)
        tb.addSeparator()

        act_bold = QAction("B", self)
        f = QFont()
        f.setBold(True)
        act_bold.setFont(f)
        act_bold.setCheckable(True)
        act_bold.triggered.connect(self._on_bold)
        tb.addAction(act_bold)

        act_italic = QAction("I", self)
        fi = QFont()
        fi.setItalic(True)
        act_italic.setFont(fi)
        act_italic.setCheckable(True)
        act_italic.triggered.connect(self._on_italic)
        tb.addAction(act_italic)

        act_underline = QAction("U", self)
        fu = QFont()
        fu.setUnderline(True)
        act_underline.setFont(fu)
        act_underline.setCheckable(True)
        act_underline.triggered.connect(self._on_underline)
        tb.addAction(act_underline)
        tb.addSeparator()

        act_color = QAction("颜色", self)
        act_color.triggered.connect(self._on_color)
        tb.addAction(act_color)
        tb.addSeparator()

        self.heading_combo = QComboBox()
        self.heading_combo.addItems(["正文", "一级标题", "二级标题", "三级标题", "四级标题"])
        self.heading_combo.setFixedWidth(110)
        self.heading_combo.currentIndexChanged.connect(self._on_heading)
        tb.addWidget(self.heading_combo)

        act_left = QAction("左", self)
        act_left.triggered.connect(lambda: self._on_align(Qt.AlignLeft))
        tb.addAction(act_left)
        act_center = QAction("中", self)
        act_center.triggered.connect(lambda: self._on_align(Qt.AlignCenter))
        tb.addAction(act_center)
        act_right = QAction("右", self)
        act_right.triggered.connect(lambda: self._on_align(Qt.AlignRight))
        tb.addAction(act_right)
        act_justify = QAction("齐", self)
        act_justify.triggered.connect(lambda: self._on_align(Qt.AlignJustify))
        tb.addAction(act_justify)
        tb.addSeparator()

        act_ul = QAction("• 列表", self)
        act_ul.triggered.connect(self._on_bullet)
        tb.addAction(act_ul)
        act_ol = QAction("1. 列表", self)
        act_ol.triggered.connect(self._on_number)
        tb.addAction(act_ol)
        tb.addSeparator()

        btn_check = QPushButton("格式校验")
        btn_check.clicked.connect(self._on_format_check)
        tb.addWidget(btn_check)

        btn_fix = QPushButton("一键修正")
        btn_fix.clicked.connect(self._on_auto_fix)
        tb.addWidget(btn_fix)
        tb.addSeparator()

        btn_import = QPushButton("导入DOCX")
        btn_import.clicked.connect(self._on_import)
        tb.addWidget(btn_import)

        btn_export = QPushButton("导出DOCX")
        btn_export.clicked.connect(self._on_export)
        tb.addWidget(btn_export)

    def _connect_shortcuts(self):
        sc_paste = QShortcut(QKeySequence("Ctrl+Shift+V"), self)
        sc_paste.activated.connect(self._on_paste_clean)

        sc_save = QShortcut(QKeySequence("Ctrl+S"), self)
        sc_save.activated.connect(self._on_save)

        sc_bold = QShortcut(QKeySequence("Ctrl+B"), self)
        sc_bold.activated.connect(self._on_bold)

        sc_italic = QShortcut(QKeySequence("Ctrl+I"), self)
        sc_italic.activated.connect(self._on_italic)

    def _install_paste_filter(self):
        class PasteFilter(QObject):
            def __init__(self, callback):
                super().__init__()
                self.callback = callback

            def eventFilter(self, obj, event):
                if event.type() == QEvent.Paste:
                    clipboard = QApplication.clipboard()
                    mime = clipboard.mimeData()
                    if mime.hasHtml():
                        html = mime.html()
                        text = mime.text()
                        self.callback(html, text)
                        return True
                return False

        self._paste_filter = PasteFilter(self._handle_paste)
        self.editor.installEventFilter(self._paste_filter)

    def _handle_paste(self, html: str, text: str):
        self.paste_received.emit(html, text)

    def load_document(self, doc: Dict):
        self.current_doc = doc
        self.title_edit.setText(doc.get("title", ""))
        html = doc.get("content_html", "") or ""
        self._set_html_safe(html)
        self.source_label.setText(f"来源: {doc.get('source_url', '-')[:40]}")
        self._update_char_count()
        self._update_cursor_info()

    def new_document(self, title: str):
        self.current_doc = None
        self.title_edit.setText(title)
        self.editor.clear()
        self.source_label.setText("")
        self.issue_table.hide()
        self._update_char_count()

    def _set_html_safe(self, html: str):
        if not html:
            self.editor.clear()
            return
        soup = BeautifulSoup(html, "lxml")
        body = soup.body if soup.body else soup
        if body is not None:
            html_clean = str(body)
        else:
            html_clean = html
        self.editor.setHtml(html_clean)

    def get_content_html(self) -> str:
        html = self.editor.toHtml()
        soup = BeautifulSoup(html, "lxml")
        body = soup.body
        if body:
            div = body.find("div", class_="doc-container")
            if div:
                return str(div)
            return str(body)
        return html

    def get_content_text(self) -> str:
        return self.editor.toPlainText()

    def get_title(self) -> str:
        return self.title_edit.text().strip() or "未命名文档"

    def insert_material(self, mat: Dict):
        cursor = self.editor.textCursor()
        content = mat.get("content_html", "")
        title = mat.get("title", "")
        html = f'<h3 style="color:#1e40af;">【素材】{title}</h3>{content}<hr/>'
        cursor.insertHtml(html)
        self._update_char_count()

    def insert_html(self, html: str):
        cursor = self.editor.textCursor()
        cursor.insertHtml(html)
        self._update_char_count()

    def replace_content(self, html: str, text: str = ""):
        self._set_html_safe(html)
        self._update_char_count()

    def show_progress(self, value: int, text: str = ""):
        self.progress.show()
        self.progress.setValue(value)
        if text:
            self.progress.setFormat(f"%p% - {text}")
        else:
            self.progress.setFormat("%p%")

    def hide_progress(self):
        self.progress.hide()

    def show_issues(self, issues: List[Dict]):
        if not issues:
            self.issue_table.hide()
            return
        self.issue_table.setRowCount(len(issues))
        for i, issue in enumerate(issues):
            sev = issue.get("severity", "info")
            color_map = {"error": "#dc2626", "warning": "#f59e0b", "info": "#3b82f6"}
            for j, key in enumerate(["location", "issue", "suggestion", "severity"]):
                val = issue.get(key, "")
                item = QTableWidgetItem(str(val))
                if j == 3:
                    sev_text = {"error": "严重", "warning": "警告", "info": "提示"}.get(sev, sev)
                    item.setText(sev_text)
                    item.setForeground(QBrush(QColor(color_map.get(sev, "#333"))))
                if j == 3:
                    item.setTextAlignment(Qt.AlignCenter)
                self.issue_table.setItem(i, j, item)
        self.issue_table.show()

    def _on_title_changed(self):
        pass

    def _on_text_changed(self):
        html = self.get_content_html()
        text = self.get_content_text()
        self.content_changed.emit(html, text)
        self._update_char_count()

    def _update_char_count(self):
        text = self.editor.toPlainText()
        cn_chars = len(re.findall(r"[\u4e00-\u9fa5]", text))
        total = len(text.replace("\n", "").replace(" ", ""))
        self.char_count.setText(f"字数: {cn_chars}(中) / {total}(总)")

    def _update_cursor_info(self):
        cursor = self.editor.textCursor()
        block = cursor.block()
        line = block.blockNumber() + 1
        col = cursor.columnNumber() + 1
        self.cursor_info.setText(f"行 {line}, 列 {col}")

    def _on_paste_clean(self):
        clipboard = QApplication.clipboard()
        mime = clipboard.mimeData()
        html = mime.html() if mime.hasHtml() else ""
        text = mime.text() if mime.hasText() else ""
        if not html and not text:
            QMessageBox.information(self, "提示", "剪贴板为空")
            return
        self.paste_received.emit(html, text)

    def _on_save(self):
        self._auto_save()

    def _auto_save(self):
        if not self.current_doc:
            try:
                doc = self.api.create_document(
                    title=self.get_title(),
                    content_html=self.get_content_html(),
                    content_text=self.get_content_text(),
                )
                self.current_doc = doc
                self.status_updated.emit(f"已创建新文档: {doc['id']}")
            except Exception as e:
                self.status_updated.emit(f"保存失败: {e}")
        else:
            try:
                self.api.update_document(
                    self.current_doc["id"],
                    title=self.get_title(),
                    content_html=self.get_content_html(),
                    content_text=self.get_content_text(),
                )
                self.status_updated.emit("已保存")
            except Exception as e:
                self.status_updated.emit(f"保存失败: {e}")

    def _on_font_changed(self, font):
        fmt = QTextCharFormat()
        fmt.setFontFamilies([font.family()])
        self._merge_format(fmt)

    def _on_font_size_changed(self, size):
        fmt = QTextCharFormat()
        fmt.setFontPointSize(size)
        self._merge_format(fmt)

    def _on_bold(self):
        fmt = QTextCharFormat()
        cursor = self.editor.textCursor()
        current = cursor.charFormat().fontWeight()
        fmt.setFontWeight(QFont.Bold if current != QFont.Bold else QFont.Normal)
        self._merge_format(fmt)

    def _on_italic(self):
        fmt = QTextCharFormat()
        cursor = self.editor.textCursor()
        fmt.setFontItalic(not cursor.charFormat().fontItalic())
        self._merge_format(fmt)

    def _on_underline(self):
        fmt = QTextCharFormat()
        cursor = self.editor.textCursor()
        fmt.setFontUnderline(not cursor.charFormat().fontUnderline())
        self._merge_format(fmt)

    def _on_color(self):
        color = QColorDialog.getColor(Qt.black, self, "选择文字颜色")
        if color.isValid():
            fmt = QTextCharFormat()
            fmt.setForeground(color)
            self._merge_format(fmt)

    def _on_heading(self, index: int):
        cursor = self.editor.textCursor()
        block_fmt = cursor.blockFormat()
        font = cursor.charFormat()
        if index == 0:
            block_fmt.setProperty(QTextFormat.UserProperty, None)
            font.setFontPointSize(14)
            font.setFontWeight(QFont.Normal)
        elif index == 1:
            block_fmt.setHeadingLevel(1)
            font.setFontPointSize(22)
            font.setFontWeight(QFont.Bold)
        elif index == 2:
            block_fmt.setHeadingLevel(2)
            font.setFontPointSize(16)
            font.setFontWeight(QFont.Bold)
        elif index == 3:
            block_fmt.setHeadingLevel(3)
            font.setFontPointSize(16)
            font.setFontWeight(QFont.Bold)
        else:
            block_fmt.setHeadingLevel(4)
            font.setFontPointSize(14)
            font.setFontWeight(QFont.Bold)
        cursor.setBlockFormat(block_fmt)
        cursor.mergeCharFormat(font)
        self.editor.setTextCursor(cursor)

    def _on_align(self, align):
        cursor = self.editor.textCursor()
        block_fmt = cursor.blockFormat()
        block_fmt.setAlignment(align)
        cursor.setBlockFormat(block_fmt)
        self.editor.setTextCursor(cursor)

    def _on_bullet(self):
        cursor = self.editor.textCursor()
        block_fmt = cursor.blockFormat()
        if block_fmt.indent() == 0:
            block_fmt.setIndent(1)
            block_fmt.setStyle(QTextFormat.ListDisc)
            cursor.setBlockFormat(block_fmt)
        else:
            block_fmt.setIndent(0)
            cursor.setBlockFormat(block_fmt)

    def _on_number(self):
        cursor = self.editor.textCursor()
        block_fmt = cursor.blockFormat()
        if block_fmt.indent() == 0:
            block_fmt.setIndent(1)
            block_fmt.setStyle(QTextFormat.ListDecimal)
            cursor.setBlockFormat(block_fmt)
        else:
            block_fmt.setIndent(0)
            cursor.setBlockFormat(block_fmt)

    def _on_format_check(self):
        try:
            html = self.get_content_html()
            result = self.api.format_check(html)
            self.show_issues(result.get("issues", []))
            issue_count = len(result.get("issues", []))
            if issue_count == 0:
                self.status_updated.emit("格式校验通过，未发现问题")
            else:
                self.status_updated.emit(f"发现 {issue_count} 个格式问题")
        except Exception as e:
            QMessageBox.warning(self, "校验失败", str(e))

    def _on_auto_fix(self):
        try:
            html = self.get_content_html()
            result = self.api.format_check(html)
            fixed = result.get("fixed_html", "")
            if fixed and fixed != html:
                self.replace_content(fixed)
                self.show_issues([])
                self.status_updated.emit("已自动修正格式问题")
            else:
                self.status_updated.emit("无需修正")
        except Exception as e:
            QMessageBox.warning(self, "修正失败", str(e))

    def _on_import(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "导入DOCX文档", "", "Word文档 (*.docx)")
        if not file_path:
            return
        try:
            result = self.api.import_docx(file_path)
            doc_id = result.get("document_id")
            doc = self.api.get_document(doc_id)
            self.load_document(doc)
            self.status_updated.emit(f"导入成功: {result.get('title')}")
        except Exception as e:
            QMessageBox.warning(self, "导入失败", str(e))

    def _on_export(self):
        if not self.current_doc:
            self._auto_save()
        if not self.current_doc:
            QMessageBox.warning(self, "导出失败", "请先保存文档")
            return
        save_path, _ = QFileDialog.getSaveFileName(self, "导出DOCX文档", f"{self.get_title()}.docx", "Word文档 (*.docx)")
        if not save_path:
            return
        try:
            self.api.export_docx(self.current_doc["id"], save_path)
            self.status_updated.emit(f"已导出到: {save_path}")
            QMessageBox.information(self, "导出成功", f"文档已保存到:\n{save_path}")
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))

    def _merge_format(self, fmt: QTextCharFormat):
        cursor = self.editor.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.WordUnderCursor)
        cursor.mergeCharFormat(fmt)
        self.editor.setTextCursor(cursor)

    def _update_toolbar_state(self):
        self._update_cursor_info()
        try:
            cursor = self.editor.textCursor()
            fmt = cursor.charFormat()
            self.font_combo.setCurrentFont(QFont(fmt.fontFamilies()[0] if fmt.fontFamilies() else ""))
            self.font_size.setValue(int(fmt.fontPointSize()) if fmt.fontPointSize() > 0 else 14)
        except Exception:
            pass
