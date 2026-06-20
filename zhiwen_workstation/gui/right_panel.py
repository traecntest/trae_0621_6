from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QTextEdit,
    QGroupBox, QRadioButton, QButtonGroup, QProgressBar, QMessageBox, QListWidget,
    QListWidgetItem, QFrame, QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget,
    QLineEdit, QCheckBox, QScrollArea, QSplitter, QApplication,
)
from PySide6.QtCore import Qt, Signal, QTimer, QSize
from PySide6.QtGui import QFont, QColor, QBrush, QTextCursor
from typing import Dict, List, Optional, Callable
import re


class AIAssistantPanel(QWidget):
    polish_requested = Signal(str, str, str)
    diff_applied = Signal(str)
    outline_generated = Signal(list)

    STYLE_OPTIONS = [
        ("official", "公文风格"),
        ("formal", "正式书面"),
        ("casual", "轻松自然"),
        ("academic", "学术论文"),
    ]

    ACTION_OPTIONS = [
        ("polish", "润色优化"),
        ("correct", "纠错修正"),
        ("expand", "扩充深化"),
        ("summarize", "摘要提炼"),
    ]

    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.api = api_client
        self.selected_text: str = ""
        self.polish_timer: Optional[QTimer] = None
        self.pending_tasks: Dict[str, str] = {}
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        title = QLabel("AI 智能助手")
        title.setFont(QFont("", 12, QFont.Bold))
        title.setStyleSheet("color: #1e40af;")
        layout.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._build_polish_tab(), "文本润色")
        tabs.addTab(self._build_outline_tab(), "写作大纲")
        tabs.addTab(self._build_models_tab(), "模型配置")
        tabs.addTab(self._build_tasks_tab(), "任务中心")
        layout.addWidget(tabs, 1)

    def _build_polish_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(8)

        group_style = QGroupBox("写作风格")
        grid1 = QVBoxLayout(group_style)
        self.style_group = QButtonGroup(self)
        for i, (key, label) in enumerate(self.STYLE_OPTIONS):
            rb = QRadioButton(label)
            self.style_group.addButton(rb, i)
            if i == 0:
                rb.setChecked(True)
            grid1.addWidget(rb)
        v.addWidget(group_style)

        group_action = QGroupBox("处理类型")
        grid2 = QVBoxLayout(group_action)
        self.action_group = QButtonGroup(self)
        for i, (key, label) in enumerate(self.ACTION_OPTIONS):
            rb = QRadioButton(label)
            self.action_group.addButton(rb, i)
            if i == 0:
                rb.setChecked(True)
            grid2.addWidget(rb)
        v.addWidget(group_action)

        hint = QLabel("选中编辑器中的文字后点击下方按钮，或直接处理全文")
        hint.setStyleSheet("color: #666; font-size: 11px;")
        hint.setWordWrap(True)
        v.addWidget(hint)

        btn_row = QHBoxLayout()
        self.btn_polish_sel = QPushButton("处理选中文字")
        self.btn_polish_sel.clicked.connect(lambda: self._do_polish(use_selection=True))
        self.btn_polish_all = QPushButton("处理全文")
        self.btn_polish_all.clicked.connect(lambda: self._do_polish(use_selection=False))
        btn_row.addWidget(self.btn_polish_sel)
        btn_row.addWidget(self.btn_polish_all)
        v.addLayout(btn_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        v.addWidget(self.progress)

        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setStyleSheet("color: #ddd;")
        v.addWidget(separator)

        res_title = QLabel("处理结果")
        res_title.setFont(QFont("", 10, QFont.Bold))
        v.addWidget(res_title)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setPlaceholderText("AI处理结果将显示在这里...")
        self.result_text.setStyleSheet("""
            QTextEdit {
                background: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 8px;
                font-size: 13px;
            }
        """)
        v.addWidget(self.result_text, 2)

        btn_row2 = QHBoxLayout()
        self.btn_apply = QPushButton("应用修改")
        self.btn_apply.clicked.connect(self._apply_diff)
        self.btn_apply.setEnabled(False)
        self.btn_copy = QPushButton("复制结果")
        self.btn_copy.clicked.connect(self._copy_result)
        self.btn_clear = QPushButton("清空")
        self.btn_clear.clicked.connect(lambda: (self.result_text.clear(), self.btn_apply.setEnabled(False)))
        btn_row2.addWidget(self.btn_apply)
        btn_row2.addWidget(self.btn_copy)
        btn_row2.addWidget(self.btn_clear)
        v.addLayout(btn_row2)

        self._original_for_diff = ""
        return w

    def _build_outline_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(8)

        lbl = QLabel("生成写作大纲")
        lbl.setFont(QFont("", 10, QFont.Bold))
        v.addWidget(lbl)

        self.topic_edit = QLineEdit()
        self.topic_edit.setPlaceholderText("请输入公文主题或标题...")
        v.addWidget(self.topic_edit)

        self.btn_gen_outline = QPushButton("生成大纲")
        self.btn_gen_outline.clicked.connect(self._generate_outline)
        v.addWidget(self.btn_gen_outline)

        self.outline_progress = QProgressBar()
        self.outline_progress.setRange(0, 0)
        self.outline_progress.hide()
        v.addWidget(self.outline_progress)

        v.addWidget(QLabel("大纲结构"))
        self.outline_tree = QListWidget()
        self.outline_tree.setStyleSheet("""
            QListWidget {
                background: white;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 4px;
            }
        """)
        v.addWidget(self.outline_tree, 1)

        btn_row = QHBoxLayout()
        self.btn_outline_apply = QPushButton("插入到文档")
        self.btn_outline_apply.clicked.connect(self._apply_outline)
        self.btn_outline_apply.setEnabled(False)
        btn_row.addWidget(self.btn_outline_apply)
        v.addLayout(btn_row)

        self._last_outline = []
        return w

    def _build_models_tab(self) -> QWidget:
        w = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        v = QVBoxLayout(container)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(10)

        lbl = QLabel("AI 模型配置")
        lbl.setFont(QFont("", 10, QFont.Bold))
        v.addWidget(lbl)

        self.model_list_box = QVBoxLayout()
        v.addLayout(self.model_list_box)

        self.model_widgets: Dict[str, Dict] = {}
        try:
            models = self.api.list_ai_models()
            for m in models:
                self._create_model_card(m)
        except Exception:
            pass

        self.btn_refresh_models = QPushButton("刷新模型列表")
        self.btn_refresh_models.clicked.connect(self._refresh_models)
        v.addWidget(self.btn_refresh_models)

        v.addStretch()
        scroll.setWidget(container)

        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        return w

    def _create_model_card(self, m: Dict):
        key = m["key"]
        frame = QFrame()
        frame.setFrameShape(QFrame.StyledPanel)
        frame.setStyleSheet("""
            QFrame {
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                padding: 10px;
                background: white;
            }
        """)
        card_layout = QVBoxLayout(frame)

        header = QHBoxLayout()
        lbl = QLabel(f"{m['name']}")
        lbl.setFont(QFont("", 10, QFont.Bold))
        header.addWidget(lbl)
        header.addStretch()
        chk = QCheckBox("启用")
        chk.setChecked(m.get("is_active", False))
        chk.stateChanged.connect(lambda s, k=key: self._on_model_toggled(k, s))
        header.addWidget(chk)
        card_layout.addLayout(header)

        form = QVBoxLayout()
        base_edit = QLineEdit(m.get("base_url", ""))
        base_edit.setPlaceholderText("API Base URL")
        form.addWidget(QLabel("Base URL:"))
        form.addWidget(base_edit)

        model_edit = QLineEdit(m.get("model", ""))
        model_edit.setPlaceholderText("模型名称")
        form.addWidget(QLabel("模型:"))
        form.addWidget(model_edit)

        key_edit = QLineEdit(m.get("api_key", ""))
        key_edit.setPlaceholderText("API Key（留空表示使用本地模型）")
        key_edit.setEchoMode(QLineEdit.Password)
        form.addWidget(QLabel("API Key:"))
        form.addWidget(key_edit)
        card_layout.addLayout(form)

        btn_save = QPushButton("保存配置")
        btn_save.clicked.connect(lambda: self._save_model_config(key, base_edit.text(), model_edit.text(), key_edit.text()))
        card_layout.addWidget(btn_save)

        self.model_list_box.addWidget(frame)
        self.model_widgets[key] = {"chk": chk, "base": base_edit, "model": model_edit, "key": key_edit}

    def _build_tasks_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(8)

        top = QHBoxLayout()
        lbl = QLabel("异步任务")
        lbl.setFont(QFont("", 10, QFont.Bold))
        top.addWidget(lbl)
        top.addStretch()
        btn_refresh = QPushButton("刷新")
        btn_refresh.clicked.connect(self._refresh_tasks)
        top.addWidget(btn_refresh)
        v.addLayout(top)

        self.tasks_table = QTableWidget(0, 5)
        self.tasks_table.setHorizontalHeaderLabels(["任务名", "状态", "进度", "消息", "时间"])
        self.tasks_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tasks_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.tasks_table.setAlternatingRowColors(True)
        v.addWidget(self.tasks_table, 1)

        self._refresh_tasks()
        self.task_timer = QTimer()
        self.task_timer.setInterval(3000)
        self.task_timer.timeout.connect(self._refresh_tasks)
        self.task_timer.start()
        return w

    def set_selected_text(self, text: str):
        self.selected_text = text

    def set_get_selection_callback(self, cb: Callable[[], str]):
        self._get_selection = cb

    def set_get_full_text_callback(self, cb: Callable[[], str]):
        self._get_full_text = cb

    def set_editor_reference(self, editor_widget):
        self.editor = editor_widget

    def _do_polish(self, use_selection: bool):
        if use_selection:
            if hasattr(self, "editor"):
                text = self.editor.editor.textCursor().selectedText()
            else:
                text = self.selected_text
            if not text or len(text.strip()) < 2:
                QMessageBox.information(self, "提示", "请先在编辑器中选中至少2个字符")
                return
        else:
            if hasattr(self, "editor"):
                text = self.editor.get_content_text()
            else:
                text = ""
            if not text or len(text.strip()) < 5:
                QMessageBox.information(self, "提示", "文档内容过少")
                return

        self._original_for_diff = text
        style_key = self.STYLE_OPTIONS[self.style_group.checkedId()][0]
        action_key = self.ACTION_OPTIONS[self.action_group.checkedId()][0]

        self.progress.show()
        self.btn_polish_sel.setEnabled(False)
        self.btn_polish_all.setEnabled(False)

        self.polish_requested.emit(text, style_key, action_key)
        try:
            result = self.api.ai_polish(text, style=style_key, action=action_key)
            task_id = result.get("task_id")
            if task_id:
                self.pending_tasks[task_id] = "polish"
                if not self.polish_timer:
                    self.polish_timer = QTimer()
                    self.polish_timer.setInterval(1500)
                    self.polish_timer.timeout.connect(self._check_polish_tasks)
                    self.polish_timer.start()
        except Exception as e:
            self.progress.hide()
            self.btn_polish_sel.setEnabled(True)
            self.btn_polish_all.setEnabled(True)
            QMessageBox.warning(self, "请求失败", str(e))

    def _check_polish_tasks(self):
        done_ids = []
        for task_id in list(self.pending_tasks.keys()):
            try:
                task = self.api.get_task(task_id)
                status = task.get("status")
                if status == "completed":
                    result_data = task.get("result", {})
                    if isinstance(result_data, dict):
                        res_text = result_data.get("result", "")
                    else:
                        res_text = str(result_data)
                    self._show_polish_result(self._original_for_diff, res_text)
                    done_ids.append(task_id)
                elif status == "failed":
                    QMessageBox.warning(self, "处理失败", task.get("error", "未知错误"))
                    done_ids.append(task_id)
            except Exception as e:
                pass
        for tid in done_ids:
            del self.pending_tasks[tid]
        if not self.pending_tasks and self.polish_timer:
            self.polish_timer.stop()
            self.polish_timer = None

    def _show_polish_result(self, original: str, result: str):
        self.progress.hide()
        self.btn_polish_sel.setEnabled(True)
        self.btn_polish_all.setEnabled(True)
        display = f"<h4 style='color:#1e40af;'>📝 处理结果 ({len(result)} 字)</h4>"
        display += f"<div style='background:#ecfdf5; padding:8px; border-radius:6px; margin:8px 0;'>{result.replace(chr(10), '<br>')}</div>"
        if original and original != result:
            diff_stats = self._calc_diff(original, result)
            display += f"<div style='color:#666; font-size:11px; margin-top:8px;'>原文 {len(original)} 字 → 结果 {len(result)} 字（{diff_stats}）</div>"
        self.result_text.setHtml(display)
        self.btn_apply.setEnabled(True)

    def _calc_diff(self, a: str, b: str) -> str:
        delta = len(b) - len(a)
        pct = (delta / len(a) * 100) if a else 0
        sign = "+" if delta >= 0 else ""
        return f"{sign}{delta}字, {sign}{pct:.1f}%"

    def _apply_diff(self):
        if hasattr(self, "editor") and self._original_for_diff:
            cursor = self.editor.editor.textCursor()
            selected = cursor.selectedText()
            if selected and selected == self._original_for_diff:
                cursor.insertText(self._extract_result_text())
                self.editor.editor.setTextCursor(cursor)
                self.btn_apply.setEnabled(False)
            else:
                self.diff_applied.emit(self._extract_result_text())
        else:
            self.diff_applied.emit(self._extract_result_text())

    def _extract_result_text(self) -> str:
        return self.result_text.toPlainText()

    def _copy_result(self):
        text = self._extract_result_text()
        if text:
            QApplication.clipboard().setText(text)

    def _generate_outline(self):
        topic = self.topic_edit.text().strip()
        if not topic:
            QMessageBox.information(self, "提示", "请输入主题")
            return
        self.outline_progress.show()
        self.btn_gen_outline.setEnabled(False)

        try:
            from app.services.ai_dispatcher import get_ai_dispatcher
            from app.core.config import config
            import asyncio

            storage = self._get_storage()
            active_cfg = storage.get_active_ai_config() if storage else None
            if active_cfg:
                model_key = active_cfg.model_key
                model_cfg = {"base_url": active_cfg.base_url, "api_key": active_cfg.api_key, "model": active_cfg.model}
            else:
                model_key = config.DEFAULT_AI_MODEL
                model_cfg = config.AI_MODELS.get(model_key, {})

            dispatcher = get_ai_dispatcher(model_key, model_cfg)

            async def get_outline():
                try:
                    return await dispatcher.generate_outline(topic)
                except Exception as e:
                    return []

            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                outline = loop.run_until_complete(get_outline())
                loop.close()
            except Exception:
                outline = [
                    {"title": "一、概述", "children": [{"title": "（一）背景情况"}, {"title": "（二）目的意义"}]},
                    {"title": "二、主要内容", "children": [{"title": "（一）核心举措"}, {"title": "（二）具体要求"}]},
                    {"title": "三、保障措施", "children": [{"title": "（一）组织领导"}, {"title": "（二）监督检查"}]},
                ]

            self._last_outline = outline
            self._render_outline(outline)
            self.btn_outline_apply.setEnabled(True)
        except Exception as e:
            QMessageBox.warning(self, "生成失败", str(e))
        finally:
            self.outline_progress.hide()
            self.btn_gen_outline.setEnabled(True)

    def _get_storage(self):
        try:
            from app.services.storage_service import get_storage_service
            return get_storage_service()
        except Exception:
            return None

    def _render_outline(self, outline: list):
        self.outline_tree.clear()
        for h1 in outline:
            title = h1.get("title", "")
            item = QListWidgetItem("📌 " + title)
            item.setFont(QFont("", 10, QFont.Bold))
            item.setForeground(QBrush(QColor("#1e3a8a")))
            self.outline_tree.addItem(item)
            for child in h1.get("children", []):
                sub = QListWidgetItem("     📄 " + child.get("title", ""))
                sub.setForeground(QBrush(QColor("#334155")))
                self.outline_tree.addItem(sub)

    def _apply_outline(self):
        if not self._last_outline:
            return
        html = ""
        for h1 in self._last_outline:
            html += f'<h1 style="font-size:22px; font-weight:bold; margin-top:18px;">{h1.get("title", "")}</h1>'
            for child in h1.get("children", []):
                html += f'<h2 style="font-size:16px; font-weight:bold; margin-top:12px;">{child.get("title", "")}</h2>'
                html += '<p style="text-indent:2em; color:#666;">（请在此处填写内容...）</p>'
        self.outline_generated.emit(self._last_outline)
        if hasattr(self, "editor"):
            self.editor.insert_html(html)

    def _refresh_models(self):
        for key, widgets in list(self.model_widgets.items()):
            for w in [widgets["chk"], widgets["base"], widgets["model"], widgets["key"]]:
                w.setParent(None)
            w = widgets["chk"].parent()
            if w:
                w.setParent(None)
        self.model_widgets.clear()

        while self.model_list_box.count():
            item = self.model_list_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        try:
            models = self.api.list_ai_models()
            for m in models:
                self._create_model_card(m)
        except Exception as e:
            pass

    def _on_model_toggled(self, key: str, state: int):
        if state != Qt.Checked:
            return
        for k, widgets in self.model_widgets.items():
            if k != key:
                widgets["chk"].blockSignals(True)
                widgets["chk"].setChecked(False)
                widgets["chk"].blockSignals(False)

        w = self.model_widgets[key]
        try:
            self.api.activate_ai_model(
                key,
                base_url=w["base"].text(),
                api_key=w["key"].text(),
                model=w["model"].text(),
            )
            QMessageBox.information(self, "切换成功", f"已启用模型: {key}")
        except Exception as e:
            QMessageBox.warning(self, "切换失败", str(e))

    def _save_model_config(self, key: str, base_url: str, model: str, api_key: str):
        try:
            w = self.model_widgets[key]
            is_active = w["chk"].isChecked()
            self.api.activate_ai_model(
                key,
                base_url=base_url,
                api_key=api_key,
                model=model,
                name=key,
            )
            if is_active:
                self.api.activate_ai_model(
                    key,
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                )
            QMessageBox.information(self, "保存成功", f"模型配置已保存: {key}")
        except Exception as e:
            QMessageBox.warning(self, "保存失败", str(e))

    def _refresh_tasks(self):
        try:
            tasks = self.api.list_tasks(limit=30)
            self.tasks_table.setRowCount(len(tasks))
            status_color = {"completed": "#059669", "running": "#2563eb", "pending": "#6b7280",
                            "failed": "#dc2626", "cancelled": "#6b7280"}
            status_text = {"completed": "已完成", "running": "执行中", "pending": "等待中",
                           "failed": "失败", "cancelled": "已取消"}
            for i, t in enumerate(tasks):
                vals = [
                    t.get("name", ""),
                    status_text.get(t.get("status"), t.get("status", "")),
                    f"{int(t.get('progress', 0) * 100)}%",
                    t.get("message", ""),
                    t.get("updated_at", "")[5:19] if t.get("updated_at") else "",
                ]
                for j, val in enumerate(vals):
                    item = QTableWidgetItem(val)
                    if j == 1:
                        item.setForeground(QBrush(QColor(status_color.get(t.get("status"), "#333"))))
                        item.setTextAlignment(Qt.AlignCenter)
                    elif j == 2:
                        item.setTextAlignment(Qt.AlignCenter)
                    self.tasks_table.setItem(i, j, item)
        except Exception:
            pass
