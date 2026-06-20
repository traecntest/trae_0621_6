from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QTreeWidget, QTreeWidgetItem, QTabWidget, QPushButton, QToolBar, QComboBox,
    QMessageBox, QInputDialog, QMenu, QAbstractItemView,
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QAction, QIcon, QFont, QKeySequence, QShortcut
from typing import Dict, List, Optional, Callable


class DocumentTree(QWidget):
    document_selected = Signal(dict)
    document_created = Signal(str)
    document_deleted = Signal(int)

    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.api = api_client
        self.documents: List[Dict] = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title = QLabel("文档树")
        title.setFont(QFont("", 10, QFont.Bold))
        header.addWidget(title)
        header.addStretch()

        btn_new = QPushButton("新建")
        btn_new.setFixedWidth(56)
        btn_new.clicked.connect(self._on_new_doc)
        btn_refresh = QPushButton("刷新")
        btn_refresh.setFixedWidth(56)
        btn_refresh.clicked.connect(self.refresh)
        header.addWidget(btn_new)
        header.addWidget(btn_refresh)
        layout.addLayout(header)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索文档...")
        self.search_edit.textChanged.connect(self._on_search)
        layout.addWidget(self.search_edit)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.itemDoubleClicked.connect(self._on_item_dbl_clicked)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self.tree, 1)

        shortcut_refresh = QShortcut(QKeySequence("F5"), self)
        shortcut_refresh.activated.connect(self.refresh)

        self.refresh()

    def refresh(self):
        try:
            self.tree.clear()
            keyword = self.search_edit.text().strip()
            self.documents = self.api.list_documents(keyword=keyword)
            if not self.documents:
                item = QTreeWidgetItem(["暂无文档"])
                item.setFlags(item.flags() & ~Qt.ItemIsSelectable)
                self.tree.addTopLevelItem(item)
                return
            for doc in self.documents:
                title = doc.get("title", "未命名")
                item = QTreeWidgetItem([title])
                item.setData(0, Qt.UserRole, doc)
                status = doc.get("status", "draft")
                status_text = "草稿" if status == "draft" else ("已完成" if status == "done" else status)
                item.setToolTip(0, f"ID: {doc['id']}\n状态: {status_text}\n更新: {doc.get('updated_at', '')}")
                self.tree.addTopLevelItem(item)
                tags = doc.get("tags", "")
                if tags:
                    tag_item = QTreeWidgetItem([f"标签: {tags}"])
                    tag_item.setFlags(tag_item.flags() & ~Qt.ItemIsSelectable)
                    item.addChild(tag_item)
        except Exception as e:
            QMessageBox.warning(self, "加载失败", f"文档加载失败: {e}")

    def _on_search(self, _):
        self.refresh()

    def _on_new_doc(self):
        title, ok = QInputDialog.getText(self, "新建文档", "请输入文档标题：", text="未命名文档")
        if ok and title.strip():
            self.document_created.emit(title.strip())
            self.refresh()

    def _on_item_dbl_clicked(self, item: QTreeWidgetItem, column: int):
        doc = item.data(0, Qt.UserRole)
        if doc:
            self.document_selected.emit(doc)

    def _on_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        if not item:
            return
        doc = item.data(0, Qt.UserRole)
        if not doc:
            return
        menu = QMenu(self)
        act_open = QAction("打开", self)
        act_open.triggered.connect(lambda: self.document_selected.emit(doc))
        act_del = QAction("删除", self)
        act_del.triggered.connect(lambda: self._delete_doc(doc))
        menu.addAction(act_open)
        menu.addSeparator()
        menu.addAction(act_del)
        menu.exec(self.tree.mapToGlobal(pos))

    def _delete_doc(self, doc):
        ret = QMessageBox.question(self, "确认删除", f"确定删除文档《{doc.get('title')}》？",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ret == QMessageBox.Yes:
            try:
                self.api.delete_document(doc["id"])
                self.document_deleted.emit(doc["id"])
                self.refresh()
            except Exception as e:
                QMessageBox.warning(self, "删除失败", str(e))


class MaterialLibrary(QWidget):
    material_selected = Signal(dict)
    material_merged = Signal(dict)

    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.api = api_client
        self.materials: List[Dict] = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title = QLabel("素材库")
        title.setFont(QFont("", 10, QFont.Bold))
        header.addWidget(title)
        header.addStretch()

        self.category_box = QComboBox()
        self.category_box.addItem("全部")
        self.category_box.addItems(["未分类", "新闻资讯", "政策文件", "技术文档", "其他"])
        self.category_box.currentTextChanged.connect(lambda _: self.refresh())
        header.addWidget(self.category_box)
        layout.addLayout(header)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索素材...")
        self.search_edit.textChanged.connect(self._on_search)
        layout.addWidget(self.search_edit)

        btn_bar = QHBoxLayout()
        btn_merge = QPushButton("插入到文档")
        btn_merge.clicked.connect(self._on_insert_to_doc)
        btn_refresh = QPushButton("刷新")
        btn_refresh.clicked.connect(self.refresh)
        btn_bar.addStretch()
        btn_bar.addWidget(btn_refresh)
        btn_bar.addWidget(btn_merge)
        layout.addLayout(btn_bar)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._on_item_dbl_clicked)
        layout.addWidget(self.list_widget, 1)

        self.status_label = QLabel("共 0 条")
        self.status_label.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(self.status_label)

        self.refresh()

    def refresh(self):
        try:
            self.list_widget.clear()
            keyword = self.search_edit.text().strip()
            cat = self.category_box.currentText()
            cat_param = "" if cat == "全部" else cat
            self.materials = self.api.list_materials(keyword=keyword, category=cat_param)
            for mat in self.materials:
                title = mat.get("title", "未命名素材")
                domain = mat.get("source_domain", "")
                text = f"{title}"
                if domain:
                    text += f"  [{domain}]"
                item = QListWidgetItem(text)
                item.setData(Qt.UserRole, mat)
                created = mat.get("created_at", "")
                snippet = (mat.get("content_text", "") or "")[:80]
                item.setToolTip(f"来源: {mat.get('source_url', '-')}\n时间: {created}\n\n{snippet}")
                self.list_widget.addItem(item)
            self.status_label.setText(f"共 {len(self.materials)} 条")
        except Exception as e:
            QMessageBox.warning(self, "加载失败", f"素材加载失败: {e}")

    def _on_search(self, _):
        self.refresh()

    def _on_item_dbl_clicked(self, item: QListWidgetItem):
        mat = item.data(Qt.UserRole)
        if mat:
            self.material_selected.emit(mat)

    def _on_insert_to_doc(self):
        item = self.list_widget.currentItem()
        if not item:
            QMessageBox.information(self, "提示", "请先选择素材")
            return
        mat = item.data(Qt.UserRole)
        self.material_merged.emit(mat)


class LeftPanel(QWidget):
    document_selected = Signal(dict)
    document_created = Signal(str)
    document_deleted = Signal(int)
    material_selected = Signal(dict)
    material_merged = Signal(dict)

    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self._build_ui(api_client)

    def _build_ui(self, api_client):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tabs = QTabWidget()
        self.doc_tree = DocumentTree(api_client)
        self.material_lib = MaterialLibrary(api_client)

        self.tabs.addTab(self.doc_tree, "文档")
        self.tabs.addTab(self.material_lib, "素材")

        self.doc_tree.document_selected.connect(self.document_selected)
        self.doc_tree.document_created.connect(self.document_created)
        self.doc_tree.document_deleted.connect(self.document_deleted)
        self.material_lib.material_selected.connect(self.material_selected)
        self.material_lib.material_merged.connect(self.material_merged)

        layout.addWidget(self.tabs)

    def refresh_all(self):
        self.doc_tree.refresh()
        self.material_lib.refresh()

    def refresh_materials(self):
        self.material_lib.refresh()
