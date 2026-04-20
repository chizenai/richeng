import sys, json, os
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QListWidget, QSystemTrayIcon, QMenu, QDateTimeEdit, QSlider, QListWidgetItem, QCheckBox, QDialog, QComboBox, QFileDialog, QGroupBox, QRadioButton, QButtonGroup, QInputDialog, QMessageBox, QScrollArea, QFrame)
from PyQt6.QtCore import Qt, QPoint, QDateTime, QMimeData, QTimer, QDate
from PyQt6.QtGui import QAction, QDrag, QKeySequence, QShortcut

def get_app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))

APP_DIR = get_app_dir()
DATA_FILE = os.path.join(APP_DIR, "todo_data.json")
CONFIG_FILE = os.path.join(APP_DIR, "todo_config.json")
BACKUP_DIR = os.path.join(APP_DIR, "backups")

PRIORITY_HIGH = "high"
PRIORITY_MEDIUM = "medium"
PRIORITY_LOW = "low"

PRIORITY_COLORS = {
    PRIORITY_HIGH: "#ff5555",
    PRIORITY_MEDIUM: "#ffaa00",
    PRIORITY_LOW: "#55aa55"
}

PRIORITY_NAMES = {
    PRIORITY_HIGH: "高",
    PRIORITY_MEDIUM: "中",
    PRIORITY_LOW: "低"
}

DEFAULT_CATEGORIES = ["工作", "学习", "生活", "其他"]
DEFAULT_TAGS = ["重要", "紧急", "待办", "进行中", "已完成"]

DEFAULT_SHORTCUTS = {
    "new_task": "Ctrl+N",
    "add_task": "Enter",
    "search": "Ctrl+F",
    "show_settings": "Ctrl+S",
    "toggle_pin": "Ctrl+P",
    "toggle_task": "Space",
    "delete_task": "Delete",
    "edit_task": "Ctrl+E"
}


class DraggableListWidget(QListWidget):
    def __init__(self, task_type, parent=None):
        super().__init__(parent)
        self.task_type = task_type
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self._parent_app = None
    
    def set_parent_app(self, app):
        self._parent_app = app
    
    def startDrag(self, actions):
        drag = QDrag(self)
        mime_data = QMimeData()
        current_row = self.currentRow()
        mime_data.setData("application/x-qabstractitemmodeldatalist", b'')
        mime_data.setProperty("source_row", current_row)
        mime_data.setProperty("source_type", self.task_type)
        drag.setMimeData(mime_data)
        drag.exec(actions)
    
    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-qabstractitemmodeldatalist"):
            source_type = event.mimeData().property("source_type")
            if source_type == self.task_type:
                event.acceptProposedAction()
            else:
                event.ignore()
        else:
            event.ignore()
    
    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-qabstractitemmodeldatalist"):
            source_type = event.mimeData().property("source_type")
            if source_type == self.task_type:
                event.acceptProposedAction()
            else:
                event.ignore()
        else:
            event.ignore()
    
    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-qabstractitemmodeldatalist"):
            source_type = event.mimeData().property("source_type")
            if source_type == self.task_type:
                source_row = event.mimeData().property("source_row")
                # Qt6中使用position()而不是pos()
                target_row = self.indexAt(event.position().toPoint()).row()
                
                if target_row == -1:
                    target_row = self.count() - 1
                
                if source_row != target_row and self._parent_app:
                    self._parent_app.move_task(self.task_type, source_row, target_row)
                
                event.acceptProposedAction()
            else:
                event.ignore()
        else:
            event.ignore()


class TodoApp(QWidget):
    def __init__(self):
        super().__init__()
        self.data = {"daily": [], "recent": []}
        self.categories = DEFAULT_CATEGORIES.copy()
        self.tags = DEFAULT_TAGS.copy()
        self.shortcuts = DEFAULT_SHORTCUTS.copy()
        self.search_text = ""
        self.current_category_filter = "全部"
        self.current_tag_filter = "全部"
        self.load_data()
        self.init_window()
        self.init_ui()
        self.init_tray_icon()
        self.init_shortcuts()
        self.dragging = False
        self.offset = QPoint()
        
        # 自动备份设置
        self.auto_backup_timer = None
        self.init_auto_backup()
        
        # 移除定时器，使用更可靠的日期判断方法
        # 在load_data时会自动检查日期变化

    def init_auto_backup(self):
        # 初始化自动备份
        self.ensure_backup_dir()
        
        # 检查上次备份时间，决定是否需要立即备份
        last_backup_date = self.get_last_auto_backup_date()
        current_date = QDate.currentDate()
        
        # 如果配置中没有自动备份设置，默认启用每日备份
        backup_enabled, backup_interval = self.get_backup_config()
        
        if backup_enabled:
            # 检查是否需要备份
            need_backup = False
            if backup_interval == "daily":
                if last_backup_date is None or last_backup_date < current_date:
                    need_backup = True
            elif backup_interval == "weekly":
                if last_backup_date is None or (current_date.daysTo(last_backup_date) < -7):
                    need_backup = True
            
            if need_backup:
                self.create_auto_backup()
                self.update_last_backup_date()
                self.cleanup_old_backups()
        
        # 启动定时器，每天检查一次
        self.auto_backup_timer = QTimer(self)
        self.auto_backup_timer.timeout.connect(self.check_auto_backup)
        # 每小时检查一次
        self.auto_backup_timer.start(60 * 60 * 1000)

    def init_shortcuts(self):
        # 初始化快捷键
        self.shortcuts_list = []
        
        # 快捷键名称到描述的映射
        self.shortcut_descriptions = {
            "new_task": "新建任务",
            "add_task": "添加任务",
            "search": "搜索任务",
            "show_settings": "打开设置",
            "toggle_pin": "切换置顶",
            "toggle_task": "切换任务完成状态",
            "delete_task": "删除选中任务",
            "edit_task": "编辑选中任务"
        }
        
        # 绑定快捷键
        self.bind_shortcuts()
    
    def bind_shortcuts(self):
        # 清除旧的快捷键
        for shortcut in self.shortcuts_list:
            shortcut.setEnabled(False)
        self.shortcuts_list.clear()
        
        # 新建任务（聚焦到输入框）
        if "new_task" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["new_task"]), self)
                shortcut.activated.connect(lambda: self.input_box.setFocus())
                self.shortcuts_list.append(shortcut)
            except:
                pass
        
        # 添加任务
        if "add_task" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["add_task"]), self.input_box)
                shortcut.activated.connect(self.add_task)
                self.shortcuts_list.append(shortcut)
            except:
                pass
        
        # 搜索任务
        if "search" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["search"]), self)
                shortcut.activated.connect(lambda: self.search_box.setFocus())
                self.shortcuts_list.append(shortcut)
            except:
                pass
        
        # 打开设置
        if "show_settings" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["show_settings"]), self)
                shortcut.activated.connect(self.open_settings)
                self.shortcuts_list.append(shortcut)
            except:
                pass
        
        # 切换置顶
        if "toggle_pin" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["toggle_pin"]), self)
                shortcut.activated.connect(self.toggle_pin)
                self.shortcuts_list.append(shortcut)
            except:
                pass
        
        # 切换任务完成状态（对选中的任务）
        if "toggle_task" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["toggle_task"]), self)
                shortcut.activated.connect(self.toggle_selected_task)
                self.shortcuts_list.append(shortcut)
            except:
                pass
        
        # 删除选中任务
        if "delete_task" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["delete_task"]), self)
                shortcut.activated.connect(self.delete_selected_task)
                self.shortcuts_list.append(shortcut)
            except:
                pass
        
        # 编辑选中任务
        if "edit_task" in self.shortcuts:
            try:
                shortcut = QShortcut(QKeySequence(self.shortcuts["edit_task"]), self)
                shortcut.activated.connect(self.edit_selected_task)
                self.shortcuts_list.append(shortcut)
            except:
                pass
    
    def toggle_selected_task(self):
        # 切换选中任务的完成状态
        # 先检查每日事务列表
        if self.daily_list.currentRow() >= 0:
            index = self.daily_list.currentRow()
            # 找到实际的数据索引（考虑筛选）
            actual_index = self.get_actual_task_index("daily", index)
            if actual_index is not None:
                task = self.data["daily"][actual_index]
                task["done"] = not task["done"]
                self.save_data()
                self.refresh_lists()
        # 再检查最近事务列表
        elif self.recent_list.currentRow() >= 0:
            index = self.recent_list.currentRow()
            actual_index = self.get_actual_task_index("recent", index)
            if actual_index is not None:
                task = self.data["recent"][actual_index]
                task["done"] = not task["done"]
                self.save_data()
                self.refresh_lists()
    
    def delete_selected_task(self):
        # 删除选中的任务
        if self.daily_list.currentRow() >= 0:
            index = self.daily_list.currentRow()
            actual_index = self.get_actual_task_index("daily", index)
            if actual_index is not None:
                self.data["daily"].pop(actual_index)
                self.save_data()
                self.refresh_lists()
        elif self.recent_list.currentRow() >= 0:
            index = self.recent_list.currentRow()
            actual_index = self.get_actual_task_index("recent", index)
            if actual_index is not None:
                self.data["recent"].pop(actual_index)
                self.save_data()
                self.refresh_lists()
    
    def edit_selected_task(self):
        # 编辑选中的任务
        if self.daily_list.currentRow() >= 0:
            index = self.daily_list.currentRow()
            actual_index = self.get_actual_task_index("daily", index)
            if actual_index is not None:
                self.edit_task(actual_index, "daily")
        elif self.recent_list.currentRow() >= 0:
            index = self.recent_list.currentRow()
            actual_index = self.get_actual_task_index("recent", index)
            if actual_index is not None:
                self.edit_task(actual_index, "recent")
    
    def get_actual_task_index(self, t_type, display_index):
        # 根据显示索引获取实际的数据索引（考虑筛选条件）
        visible_count = 0
        for idx, task in enumerate(self.data[t_type]):
            if self.should_show_task(task):
                if visible_count == display_index:
                    return idx
                visible_count += 1
        return None

    def get_backup_config(self):
        # 从配置文件获取备份设置
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                    enabled = config.get("auto_backup_enabled", True)
                    interval = config.get("auto_backup_interval", "daily")
                    return enabled, interval
        except:
            pass
        return True, "daily"

    def get_last_auto_backup_date(self):
        # 从配置文件获取上次备份日期
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                    last_date_str = config.get("last_auto_backup_date")
                    if last_date_str:
                        return QDate.fromString(last_date_str, "yyyy-MM-dd")
        except:
            pass
        return None

    def update_last_backup_date(self):
        # 更新配置文件中的上次备份日期
        try:
            config = {}
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
            
            config["last_auto_backup_date"] = QDate.currentDate().toString("yyyy-MM-dd")
            
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except:
            pass

    def check_auto_backup(self):
        # 定时器触发的备份检查
        backup_enabled, backup_interval = self.get_backup_config()
        if not backup_enabled:
            return
        
        last_backup_date = self.get_last_auto_backup_date()
        current_date = QDate.currentDate()
        
        need_backup = False
        if backup_interval == "daily":
            if last_backup_date is None or last_backup_date < current_date:
                need_backup = True
        elif backup_interval == "weekly":
            if last_backup_date is None or (current_date.daysTo(last_backup_date) < -7):
                need_backup = True
        
        if need_backup:
            self.create_auto_backup()
            self.update_last_backup_date()
            self.cleanup_old_backups()

    def init_window(self):
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(300, 400)
        loaded = self.load_config()
        if not loaded:
            self.resize(350, 500)
            screen = QApplication.primaryScreen().geometry()
            self.move(screen.width() - self.width() - 50, 50)
            self.setWindowOpacity(0.9)

    def init_ui(self):
        self.setStyleSheet('''
            QWidget { color: #ffffff; font-family: 'Microsoft YaHei'; }
            #MainWindow { background-color: rgba(30, 30, 35, 230); border-radius: 10px; }
            QLineEdit, QDateTimeEdit { background-color: #3b3b45; border: 1px solid #555; border-radius: 5px; padding: 5px; color: #ffffff; }
            QPushButton { background-color: #4a4a5a; border-radius: 5px; padding: 5px 10px; }
            QPushButton:hover { background-color: #5a5a6a; }
            QPushButton:checked { background-color: #6a6a7a; border: 1px solid #ffffff; }
            QListWidget { background: transparent; border: none; }
            QLabel { color: #ffffff; }
            
            /* 下拉框样式 */
            QComboBox {
                background-color: #3b3b45;
                color: #ffffff;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 2px 25px 2px 8px;
                font-size: 12px;
                min-height: 20px;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: right center;
                width: 25px;
                border-left: 1px solid #555;
                border-top-right-radius: 3px;
                border-bottom-right-radius: 3px;
                background-color: #4a4a5a;
            }
            QComboBox::down-arrow {
                subcontrol-origin: content;
                subcontrol-position: center center;
                width: 10px;
                height: 10px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid #ffffff;
            }
            QComboBox::drop-down:hover {
                background-color: #5a5a6a;
            }
            QComboBox QAbstractItemView {
                background-color: #3b3b45;
                color: #ffffff;
                border: 1px solid #555;
                selection-background-color: #5a5a6a;
                selection-color: #ffffff;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 8px 10px;
                min-height: 20px;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: #5a5a6a;
            }
            
            /* 日历组件样式 */
            QCalendarWidget { background-color: #3b3b45; color: #ffffff; }
            QCalendarWidget QAbstractItemView { background-color: #3b3b45; color: #ffffff; }
            QCalendarWidget QHeaderView { background-color: #4a4a5a; color: #ffffff; }
            QCalendarWidget QToolButton { background-color: #4a4a5a; color: #ffffff; }
            QCalendarWidget QToolButton:hover { background-color: #5a5a6a; }
            QCalendarWidget QAbstractItemView:selected { background-color: #5a5a6a; color: #ffffff; }
        ''')
        main_widget = QWidget(self)
        main_widget.setObjectName("MainWindow")
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(main_widget)
        layout = QVBoxLayout(main_widget)

        hl = QHBoxLayout()
        title = QLabel("待办事项")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.settings_btn = QPushButton("⚙")
        self.settings_btn.clicked.connect(self.open_settings)
        self.pin_btn = QPushButton("🔓")
        self.pin_btn.clicked.connect(self.toggle_pin)
        self.close_btn = QPushButton("✖")
        self.close_btn.clicked.connect(self.hide)
        hl.addWidget(title)
        hl.addStretch()
        hl.addWidget(self.settings_btn)
        hl.addWidget(self.pin_btn)
        hl.addWidget(self.close_btn)
        layout.addLayout(hl)

        # 第一行：搜索框
        search_layout = QHBoxLayout()
        search_label = QLabel("🔍 搜索:")
        search_label.setStyleSheet("color: #ffffff; font-size: 12px;")
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("输入关键词搜索任务...")
        self.search_box.textChanged.connect(self.on_search_changed)
        search_layout.addWidget(search_label)
        search_layout.addWidget(self.search_box)
        layout.addLayout(search_layout)
        
        # 第二行：分类和标签筛选
        filter_layout = QHBoxLayout()
        
        category_label = QLabel("分类:")
        category_label.setStyleSheet("color: #ffffff; font-size: 12px;")
        self.category_filter_combo = QComboBox()
        self.category_filter_combo.addItem("全部")
        self.category_filter_combo.addItems(self.categories)
        self.category_filter_combo.setStyleSheet("background-color: #3b3b45; color: #ffffff; border: 1px solid #555; border-radius: 3px; padding: 2px; font-size: 10px;")
        self.category_filter_combo.currentIndexChanged.connect(lambda: self.on_filter_changed())
        
        tag_label = QLabel("标签:")
        tag_label.setStyleSheet("color: #ffffff; font-size: 12px;")
        self.tag_filter_combo = QComboBox()
        self.tag_filter_combo.addItem("全部")
        self.tag_filter_combo.addItems(self.tags)
        self.tag_filter_combo.setStyleSheet("background-color: #3b3b45; color: #ffffff; border: 1px solid #555; border-radius: 3px; padding: 2px; font-size: 10px;")
        self.tag_filter_combo.currentIndexChanged.connect(lambda: self.on_filter_changed())
        
        filter_layout.addWidget(category_label)
        filter_layout.addWidget(self.category_filter_combo)
        filter_layout.addWidget(tag_label)
        filter_layout.addWidget(self.tag_filter_combo)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # 第三行：输入框和任务类型按钮
        input_layout = QHBoxLayout()
        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText("输入待办事项...")
        self.input_box.returnPressed.connect(self.add_task)
        
        # 添加任务类型按钮
        self.daily_btn = QPushButton("每日事务")
        self.daily_btn.setCheckable(True)
        self.daily_btn.setChecked(True)
        self.daily_btn.clicked.connect(lambda: self.set_task_type("daily"))
        
        self.recent_btn = QPushButton("最近事务")
        self.recent_btn.setCheckable(True)
        self.recent_btn.clicked.connect(lambda: self.set_task_type("recent"))
        
        input_layout.addWidget(self.input_box)
        input_layout.addWidget(self.daily_btn)
        input_layout.addWidget(self.recent_btn)
        layout.addLayout(input_layout)
        
        # 第四行：分类选择器、标签选择器、日期时间选择器、优先级选择器和添加按钮
        date_layout = QHBoxLayout()
        
        # 分类选择器
        self.category_combo = QComboBox()
        self.category_combo.addItems(self.categories)
        self.category_combo.setStyleSheet("background-color: #3b3b45; color: #ffffff; border: 1px solid #555; border-radius: 3px; padding: 2px; font-size: 12px;")
        date_layout.addWidget(QLabel("分类:"))
        date_layout.addWidget(self.category_combo)
        
        # 标签选择器（多个标签，用逗号分隔）
        self.tag_input = QLineEdit()
        self.tag_input.setPlaceholderText("标签（逗号分隔）")
        self.tag_input.setStyleSheet("background-color: #3b3b45; color: #ffffff; border: 1px solid #555; border-radius: 3px; padding: 2px; font-size: 12px;")
        date_layout.addWidget(QLabel("标签:"))
        date_layout.addWidget(self.tag_input)
        
        self.date_picker = QDateTimeEdit()
        self.date_picker.setCalendarPopup(True)
        self.date_picker.setDateTime(QDateTime.currentDateTime())
        self.date_picker.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.date_picker.setVisible(False)  # 默认隐藏，因为默认任务类型是每日事务
        
        # 优先级选择器
        self.priority_combo = QComboBox()
        self.priority_combo.addItems(["高优先级", "中优先级", "低优先级"])
        self.priority_combo.setCurrentIndex(1)  # 默认中优先级
        self.priority_combo.setStyleSheet("background-color: #3b3b45; color: #ffffff; border: 1px solid #555; border-radius: 3px; padding: 2px; font-size: 12px;")
        
        add_btn = QPushButton("+")
        add_btn.clicked.connect(self.add_task)
        
        date_layout.addWidget(self.date_picker)
        date_layout.addWidget(self.priority_combo)
        date_layout.addWidget(add_btn)
        layout.addLayout(date_layout)

        # 创建水平布局，将每日事务和最近事务放在同一页
        h_layout = QHBoxLayout()
        
        # 每日事务部分
        daily_widget = QWidget()
        daily_layout = QVBoxLayout(daily_widget)
        
        # 每日事务标题和排序
        daily_header_layout = QHBoxLayout()
        daily_label = QLabel("每日事务")
        daily_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        
        # 排序下拉框
        self.daily_sort_combo = QComboBox()
        self.daily_sort_combo.addItems(["默认顺序", "按完成状态", "按优先级（高到低）", "按优先级（低到高）"])
        self.daily_sort_combo.setStyleSheet("background-color: #3b3b45; color: #ffffff; border: 1px solid #555; border-radius: 3px; padding: 2px; font-size: 10px;")
        self.daily_sort_combo.currentIndexChanged.connect(lambda: self.on_daily_sort_changed())
        
        daily_header_layout.addWidget(daily_label)
        daily_header_layout.addStretch()
        daily_header_layout.addWidget(self.daily_sort_combo)
        
        daily_layout.addLayout(daily_header_layout)
        self.daily_list = DraggableListWidget("daily")
        self.daily_list.set_parent_app(self)
        daily_layout.addWidget(self.daily_list)
        h_layout.addWidget(daily_widget)
        
        # 最近事务部分
        recent_widget = QWidget()
        recent_layout = QVBoxLayout(recent_widget)
        
        # 最近事务标题和排序
        recent_header_layout = QHBoxLayout()
        recent_label = QLabel("最近事务")
        recent_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        
        # 排序下拉框
        self.recent_sort_combo = QComboBox()
        self.recent_sort_combo.addItems(["默认顺序", "按截止日期", "按完成状态", "自动排序（即将到期优先）", "按优先级（高到低）", "按优先级（低到高）"])
        self.recent_sort_combo.setStyleSheet("background-color: #3b3b45; color: #ffffff; border: 1px solid #555; border-radius: 3px; padding: 2px; font-size: 10px;")
        self.recent_sort_combo.currentIndexChanged.connect(lambda: self.on_recent_sort_changed())
        
        recent_header_layout.addWidget(recent_label)
        recent_header_layout.addStretch()
        recent_header_layout.addWidget(self.recent_sort_combo)
        
        recent_layout.addLayout(recent_header_layout)
        self.recent_list = DraggableListWidget("recent")
        self.recent_list.set_parent_app(self)
        recent_layout.addWidget(self.recent_list)
        h_layout.addWidget(recent_widget)
        
        # 设置比例
        h_layout.setStretch(0, 1)
        h_layout.setStretch(1, 1)
        
        layout.addLayout(h_layout)
        self.refresh_lists()

    def init_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon))
        tray_menu = QMenu()
        show_act = QAction("显示主界面", self)
        quit_act = QAction("退出程序", self)
        show_act.triggered.connect(self.showNormal)
        quit_act.triggered.connect(QApplication.instance().quit)
        tray_menu.addAction(show_act)
        tray_menu.addAction(quit_act)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()
        self.tray_icon.activated.connect(lambda r: self.showNormal() if r == QSystemTrayIcon.ActivationReason.DoubleClick else None)

    def toggle_pin(self):
        f = self.windowFlags()
        if bool(f & Qt.WindowType.WindowStaysOnTopHint):
            self.setWindowFlags(f & ~Qt.WindowType.WindowStaysOnTopHint)
            self.pin_btn.setText("🔒")
        else:
            self.setWindowFlags(f | Qt.WindowType.WindowStaysOnTopHint)
            self.pin_btn.setText("🔓")
        self.show()

    def set_task_type(self, task_type):
        if task_type == "daily":
            self.daily_btn.setChecked(True)
            self.recent_btn.setChecked(False)
            self.date_picker.setVisible(False)
        else:
            self.daily_btn.setChecked(False)
            self.recent_btn.setChecked(True)
            self.date_picker.setVisible(True)

    def get_priority_from_index(self, index):
        if index == 0:
            return PRIORITY_HIGH
        elif index == 2:
            return PRIORITY_LOW
        return PRIORITY_MEDIUM

    def add_task(self):
        text = self.input_box.text().strip()
        if not text: return
        
        # 获取分类和标签
        category = self.category_combo.currentText()
        tags_str = self.tag_input.text().strip()
        tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []
        
        priority = self.get_priority_from_index(self.priority_combo.currentIndex())
        
        # 创建任务对象
        task = {
            "text": text,
            "done": False,
            "priority": priority,
            "category": category,
            "tags": tags
        }
        
        if self.recent_btn.isChecked():
            task["deadline"] = self.date_picker.dateTime().toString("yyyy-MM-dd HH:mm")
            self.data["recent"].append(task)
        else:
            self.data["daily"].append(task)
        
        self.input_box.clear()
        self.priority_combo.setCurrentIndex(1)
        self.tag_input.clear()
        self.save_data()
        self.refresh_lists()

    def should_show_task(self, task):
        # 检查任务是否应该显示（基于搜索和筛选条件）
        # 搜索条件
        if self.search_text:
            search_lower = self.search_text.lower()
            if search_lower not in task.get("text", "").lower():
                # 也搜索标签
                tags = task.get("tags", [])
                if not any(search_lower in tag.lower() for tag in tags):
                    return False
        
        # 分类筛选
        if self.current_category_filter != "全部":
            if task.get("category", "其他") != self.current_category_filter:
                return False
        
        # 标签筛选
        if self.current_tag_filter != "全部":
            tags = task.get("tags", [])
            if self.current_tag_filter not in tags:
                return False
        
        return True
    
    def refresh_lists(self):
        self.daily_list.clear()
        self.recent_list.clear()
        
        # 显示符合条件的任务
        for idx, task in enumerate(self.data["recent"]):
            if self.should_show_task(task):
                item = QListWidgetItem()
                w = self.create_task_widget(task, idx, "recent")
                item.setSizeHint(w.sizeHint())
                self.recent_list.addItem(item)
                self.recent_list.setItemWidget(item, w)
        
        for idx, task in enumerate(self.data["daily"]):
            if self.should_show_task(task):
                item = QListWidgetItem()
                w = self.create_task_widget(task, idx, "daily")
                item.setSizeHint(w.sizeHint())
                self.daily_list.addItem(item)
                self.daily_list.setItemWidget(item, w)
    
    def on_search_changed(self, text):
        # 搜索框内容改变时更新搜索条件并刷新列表
        self.search_text = text
        self.refresh_lists()
    
    def on_filter_changed(self):
        # 筛选条件改变时更新筛选条件并刷新列表
        self.current_category_filter = self.category_filter_combo.currentText()
        self.current_tag_filter = self.tag_filter_combo.currentText()
        self.refresh_lists()

    def get_priority(self, task):
        return task.get("priority", PRIORITY_MEDIUM)

    def get_priority_index(self, priority):
        if priority == PRIORITY_HIGH:
            return 0
        elif priority == PRIORITY_LOW:
            return 2
        return 1

    def create_task_widget(self, task, index, t_type):
        w = QWidget()
        l = QHBoxLayout(w)
        l.setContentsMargins(0, 5, 0, 5)
        
        priority = self.get_priority(task)
        priority_color = PRIORITY_COLORS.get(priority, PRIORITY_COLORS[PRIORITY_MEDIUM])
        priority_name = PRIORITY_NAMES.get(priority, PRIORITY_NAMES[PRIORITY_MEDIUM])
        
        cb = QCheckBox()
        cb.setChecked(task["done"])
        cb.stateChanged.connect(lambda state, i=index, t=t_type: self.toggle_task(t, i, state))
        
        # 优先级标签
        priority_label = QLabel(f"[{priority_name}]")
        priority_label.setStyleSheet(f"color: {priority_color}; font-weight: bold; font-size: 10px;")
        
        tl = QLabel(task["text"])
        
        # 设置任务文本样式
        if task["done"]:
            tl.setStyleSheet("text-decoration: line-through; color: gray;")
        else:
            # 基础样式：根据优先级设置颜色
            base_style = f"color: {priority_color};"
            
            # 高优先级任务加粗
            if priority == PRIORITY_HIGH:
                base_style += " font-weight: bold;"
            
            # 检查最近事务是否需要标红提醒（截止日期在3天内）
            if t_type == "recent":
                try:
                    deadline = QDateTime.fromString(task["deadline"], "yyyy-MM-dd HH:mm")
                    current = QDateTime.currentDateTime()
                    days_left = current.daysTo(deadline)
                    if days_left <= 3 and days_left >= 0:
                        # 即将到期的任务优先显示红色提醒
                        base_style = "color: #ff5555; font-weight: bold;"
                except:
                    pass
            
            tl.setStyleSheet(base_style)
        
        l.addWidget(cb)
        l.addWidget(priority_label)
        
        # 分类标签
        category = task.get("category", "其他")
        category_label = QLabel(f"[{category}]")
        category_label.setStyleSheet("color: #88ccff; font-size: 10px;")
        l.addWidget(category_label)
        
        l.addWidget(tl)
        
        # 标签显示
        tags = task.get("tags", [])
        if tags:
            tags_str = ", ".join(tags)
            tags_label = QLabel(f"🏷️ {tags_str}")
            tags_label.setStyleSheet("color: #aa88ff; font-size: 9px;")
            l.addWidget(tags_label)
        
        if t_type == "recent":
            dl = QLabel(task["deadline"])
            dl.setStyleSheet("color: #aaa; font-size: 10px;")
            l.addStretch()
            l.addWidget(dl)
        # 添加编辑按钮
        edit_btn = QPushButton("编辑")
        edit_btn.setStyleSheet("background: transparent; color: #aaaaaa; text-decoration: underline; font-size: 10px;")
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.clicked.connect(lambda _, i=index, t=t_type: self.edit_task(i, t))
        l.addWidget(edit_btn)
        db = QPushButton("删除")
        db.setStyleSheet("background: transparent; color: #ff5555; text-decoration: underline;")
        db.setCursor(Qt.CursorShape.PointingHandCursor)
        db.clicked.connect(lambda _, i=index, t=t_type: self.delete_task(t, i))
        l.addWidget(db)
        return w

    def toggle_task(self, t_type, index, state):
        self.data[t_type][index]["done"] = (state == 2)
        self.save_data()
        self.refresh_lists()

    def delete_task(self, t_type, index):
        self.data[t_type].pop(index)
        self.save_data()
        self.refresh_lists()

    def move_task(self, t_type, source_index, target_index):
        # 移动任务
        if source_index < 0 or source_index >= len(self.data[t_type]):
            return
        if target_index < 0 or target_index >= len(self.data[t_type]):
            return
        
        # 从源位置移除并插入到目标位置
        task = self.data[t_type].pop(source_index)
        # 调整目标索引（如果源索引在目标索引之前，移除后目标索引需要减1）
        if source_index < target_index:
            target_index -= 1
        self.data[t_type].insert(target_index, task)
        
        self.save_data()
        self.refresh_lists()

    def get_priority_order(self, priority):
        if priority == PRIORITY_HIGH:
            return 0
        elif priority == PRIORITY_MEDIUM:
            return 1
        else:
            return 2

    def sort_tasks(self, t_type, sort_by):
        # 排序任务
        if sort_by == "deadline":
            # 按截止日期排序（仅对最近事务）
            if t_type == "recent":
                self.data["recent"].sort(key=lambda x: QDateTime.fromString(x.get("deadline", ""), "yyyy-MM-dd HH:mm") if x.get("deadline") else QDateTime())
        elif sort_by == "deadline_desc":
            # 按截止日期倒序排序（即将到期的排在前面）
            if t_type == "recent":
                self.data["recent"].sort(key=lambda x: QDateTime.fromString(x.get("deadline", ""), "yyyy-MM-dd HH:mm") if x.get("deadline") else QDateTime(), reverse=True)
        elif sort_by == "status":
            # 按完成状态排序（未完成的在前）
            self.data[t_type].sort(key=lambda x: x.get("done", False))
        elif sort_by == "status_desc":
            # 按完成状态倒序排序（已完成的在前）
            self.data[t_type].sort(key=lambda x: x.get("done", False), reverse=True)
        elif sort_by == "priority_asc":
            # 按优先级从低到高排序
            self.data[t_type].sort(key=lambda x: self.get_priority_order(self.get_priority(x)), reverse=True)
        elif sort_by == "priority_desc":
            # 按优先级从高到低排序
            self.data[t_type].sort(key=lambda x: self.get_priority_order(self.get_priority(x)))
        
        self.save_data()
        self.refresh_lists()

    def sort_recent_by_deadline(self):
        # 最近事务按截止日期自动排序（即将到期的排在前面）
        if self.data["recent"]:
            # 过滤出有截止日期的任务
            tasks_with_deadline = [task for task in self.data["recent"] if task.get("deadline")]
            tasks_without_deadline = [task for task in self.data["recent"] if not task.get("deadline")]
            
            # 按截止日期排序（即将到期的排在前面）
            tasks_with_deadline.sort(key=lambda x: QDateTime.fromString(x.get("deadline", ""), "yyyy-MM-dd HH:mm"))
            
            # 合并排序后的任务
            self.data["recent"] = tasks_with_deadline + tasks_without_deadline
            
            self.save_data()
            self.refresh_lists()

    def on_daily_sort_changed(self):
        # 每日事务排序改变
        index = self.daily_sort_combo.currentIndex()
        if index == 0:
            # 默认顺序，不做处理
            pass
        elif index == 1:
            # 按完成状态排序（未完成的在前）
            self.sort_tasks("daily", "status")
        elif index == 2:
            # 按优先级从高到低排序
            self.sort_tasks("daily", "priority_desc")
        elif index == 3:
            # 按优先级从低到高排序
            self.sort_tasks("daily", "priority_asc")

    def on_recent_sort_changed(self):
        # 最近事务排序改变
        index = self.recent_sort_combo.currentIndex()
        if index == 0:
            # 默认顺序，不做处理
            pass
        elif index == 1:
            # 按截止日期排序（即将到期的在前）
            self.sort_tasks("recent", "deadline")
        elif index == 2:
            # 按完成状态排序（未完成的在前）
            self.sort_tasks("recent", "status")
        elif index == 3:
            # 自动排序（即将到期优先）
            self.sort_recent_by_deadline()
        elif index == 4:
            # 按优先级从高到低排序
            self.sort_tasks("recent", "priority_desc")
        elif index == 5:
            # 按优先级从低到高排序
            self.sort_tasks("recent", "priority_asc")

    def edit_task(self, index, t_type):
        # 编辑任务的完整功能
        task = self.data[t_type][index]
        
        # 创建对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("编辑任务")
        dialog.setFixedSize(450, 550)
        # 设置对话框样式，与主界面保持一致
        dialog.setStyleSheet('''
            QDialog { background-color: rgba(30, 30, 35, 230); }
            QLabel { color: #ffffff; font-family: 'Microsoft YaHei'; font-size: 14px; }
            QLineEdit, QDateTimeEdit { background-color: #3b3b45; border: 1px solid #555; border-radius: 5px; padding: 8px; color: #ffffff; font-family: 'Microsoft YaHei'; font-size: 14px; }
            QPushButton { background-color: #4a4a5a; border-radius: 5px; padding: 8px 15px; color: #ffffff; font-family: 'Microsoft YaHei'; font-size: 14px; }
            QPushButton:hover { background-color: #5a5a6a; }
            QPushButton:checked { background-color: #6a6a7a; border: 1px solid #ffffff; }
            QComboBox { 
                background-color: #3b3b45; 
                color: #ffffff; 
                border: 1px solid #555; 
                border-radius: 3px; 
                padding: 2px 25px 2px 8px; 
                font-size: 12px; 
                min-height: 20px;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: right center;
                width: 25px;
                border-left: 1px solid #555;
                border-top-right-radius: 3px;
                border-bottom-right-radius: 3px;
                background-color: #4a4a5a;
            }
            QComboBox::down-arrow {
                subcontrol-origin: content;
                subcontrol-position: center center;
                width: 10px;
                height: 10px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid #ffffff;
            }
            QComboBox::drop-down:hover {
                background-color: #5a5a6a;
            }
            QComboBox QAbstractItemView {
                background-color: #3b3b45;
                color: #ffffff;
                border: 1px solid #555;
                selection-background-color: #5a5a6a;
                selection-color: #ffffff;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 8px 10px;
                min-height: 20px;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: #5a5a6a;
            }
        ''')
        
        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 任务内容输入
        content_label = QLabel("任务内容:")
        layout.addWidget(content_label)
        
        content_edit = QLineEdit()
        content_edit.setText(task["text"])
        layout.addWidget(content_edit)
        
        # 分类和标签选择
        category_label = QLabel("分类:")
        layout.addWidget(category_label)
        
        category_combo = QComboBox()
        category_combo.addItems(self.categories)
        current_category = task.get("category", "其他")
        # 设置当前分类
        for i in range(category_combo.count()):
            if category_combo.itemText(i) == current_category:
                category_combo.setCurrentIndex(i)
                break
        layout.addWidget(category_combo)
        
        tags_label = QLabel("标签（逗号分隔）:")
        layout.addWidget(tags_label)
        
        tags_edit = QLineEdit()
        current_tags = task.get("tags", [])
        tags_edit.setText(", ".join(current_tags) if current_tags else "")
        layout.addWidget(tags_edit)
        
        # 任务类型选择
        type_label = QLabel("任务类型:")
        layout.addWidget(type_label)
        
        type_layout = QHBoxLayout()
        type_layout.setSpacing(20)
        
        daily_radio = QPushButton("每日事务")
        daily_radio.setCheckable(True)
        daily_radio.setChecked(t_type == "daily")
        daily_radio.setMinimumHeight(40)
        
        recent_radio = QPushButton("最近事务")
        recent_radio.setCheckable(True)
        recent_radio.setChecked(t_type == "recent")
        recent_radio.setMinimumHeight(40)
        
        # 互斥选择
        def toggle_daily():
            daily_radio.setChecked(True)
            recent_radio.setChecked(False)
            date_picker.setVisible(recent_radio.isChecked())
            
        def toggle_recent():
            recent_radio.setChecked(True)
            daily_radio.setChecked(False)
            date_picker.setVisible(recent_radio.isChecked())
        
        daily_radio.clicked.connect(toggle_daily)
        recent_radio.clicked.connect(toggle_recent)
        
        type_layout.addWidget(daily_radio)
        type_layout.addWidget(recent_radio)
        layout.addLayout(type_layout)
        
        # 优先级选择
        priority_label = QLabel("优先级:")
        layout.addWidget(priority_label)
        
        priority_layout = QHBoxLayout()
        priority_layout.setSpacing(20)
        
        # 获取当前任务的优先级
        current_priority = self.get_priority(task)
        
        high_radio = QRadioButton("高")
        medium_radio = QRadioButton("中")
        low_radio = QRadioButton("低")
        
        # 设置样式
        high_radio.setStyleSheet("QRadioButton { color: #ff5555; }")
        medium_radio.setStyleSheet("QRadioButton { color: #ffaa00; }")
        low_radio.setStyleSheet("QRadioButton { color: #55aa55; }")
        
        # 设置选中状态
        if current_priority == PRIORITY_HIGH:
            high_radio.setChecked(True)
        elif current_priority == PRIORITY_LOW:
            low_radio.setChecked(True)
        else:
            medium_radio.setChecked(True)
        
        priority_layout.addWidget(high_radio)
        priority_layout.addWidget(medium_radio)
        priority_layout.addWidget(low_radio)
        priority_layout.addStretch()
        layout.addLayout(priority_layout)
        
        # 截止日期选择（仅对最近事务）
        date_label = QLabel("截止时间:")
        layout.addWidget(date_label)
        
        date_picker = QDateTimeEdit()
        date_picker.setCalendarPopup(True)
        date_picker.setMinimumHeight(40)
        if t_type == "recent" and "deadline" in task:
            try:
                current_time = QDateTime.fromString(task["deadline"], "yyyy-MM-dd HH:mm")
                date_picker.setDateTime(current_time)
            except:
                date_picker.setDateTime(QDateTime.currentDateTime())
        else:
            date_picker.setDateTime(QDateTime.currentDateTime())
        date_picker.setDisplayFormat("yyyy-MM-dd HH:mm")
        date_picker.setVisible(t_type == "recent")
        layout.addWidget(date_picker)
        
        # 添加按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.setSpacing(15)
        
        cancel_btn = QPushButton("取消")
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setMinimumWidth(100)
        cancel_btn.clicked.connect(dialog.reject)
        btn_layout.addWidget(cancel_btn)
        
        ok_btn = QPushButton("确定")
        ok_btn.setMinimumHeight(40)
        ok_btn.setMinimumWidth(100)
        ok_btn.clicked.connect(dialog.accept)
        btn_layout.addWidget(ok_btn)
        
        layout.addLayout(btn_layout)
        
        # 显示对话框
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # 获取新的任务内容
            new_text = content_edit.text().strip()
            if not new_text:
                return  # 如果内容为空，不做修改
            
            # 获取新的分类和标签
            new_category = category_combo.currentText()
            new_tags_str = tags_edit.text().strip()
            new_tags = [t.strip() for t in new_tags_str.split(",") if t.strip()] if new_tags_str else []
            
            # 获取新的优先级
            if high_radio.isChecked():
                new_priority = PRIORITY_HIGH
            elif low_radio.isChecked():
                new_priority = PRIORITY_LOW
            else:
                new_priority = PRIORITY_MEDIUM
            
            # 获取新的任务类型
            new_type = "recent" if recent_radio.isChecked() else "daily"
            
            # 更新任务数据
            if new_type == t_type:
                # 类型不变，只更新内容、优先级和截止时间
                self.data[t_type][index]["text"] = new_text
                self.data[t_type][index]["priority"] = new_priority
                self.data[t_type][index]["category"] = new_category
                self.data[t_type][index]["tags"] = new_tags
                if new_type == "recent":
                    new_time = date_picker.dateTime().toString("yyyy-MM-dd HH:mm")
                    self.data[t_type][index]["deadline"] = new_time
            else:
                # 类型改变，需要移动任务
                # 从原类型中移除
                old_task = self.data[t_type].pop(index)
                
                # 创建新任务
                new_task = {
                    "text": new_text, 
                    "done": old_task["done"], 
                    "priority": new_priority,
                    "category": new_category,
                    "tags": new_tags
                }
                if new_type == "recent":
                    new_time = date_picker.dateTime().toString("yyyy-MM-dd HH:mm")
                    new_task["deadline"] = new_time
                
                # 添加到新类型
                self.data[new_type].append(new_task)
            
            # 保存数据并刷新列表
            self.save_data()
            self.refresh_lists()

    def load_data(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    loaded_data = json.load(f)
                self.data = {
                    "daily": loaded_data.get("daily", []),
                    "recent": loaded_data.get("recent", []),
                }
                
                # 为旧数据添加默认的分类和标签（向后兼容）
                for task_type in ["daily", "recent"]:
                    for task in self.data[task_type]:
                        if "category" not in task:
                            task["category"] = "其他"  # 默认分类
                        if "tags" not in task:
                            task["tags"] = []  # 默认空标签
                
                # 检查是否需要刷新每日事务
                self.check_daily_refresh()
            except Exception:
                self.data = {"daily": [], "recent": []}
        else:
            # 初始化数据
            self.data = {"daily": [], "recent": []}
            self.save_data()

    def check_daily_refresh(self):
        # 检查是否需要刷新每日事务（启动时检查）
        last_refresh = None
        
        # 加载上次刷新日期
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                    last_refresh = config.get("last_daily_refresh")
            except Exception as e:
                print(f"加载配置文件失败: {e}")
        
        # 获取当前日期
        current_date = QDateTime.currentDateTime().toString("yyyy-MM-dd")
        
        # 更新上次刷新日期（无论是否刷新每日事务）
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
            except:
                config = {}
        else:
            config = {}
        
        # 如果上次刷新日期存在且不是今天，则刷新每日事务
        # 如果last_refresh为None（第一次运行或配置文件不存在），不应该刷新每日事务
        if last_refresh is not None and last_refresh != current_date:
            print(f"每日事务刷新: 上次刷新日期={last_refresh}, 当前日期={current_date}")
            # 将所有每日事务标记为未完成，而不是清空列表
            for task in self.data["daily"]:
                task["done"] = False
            self.save_data()
        
        # 始终更新配置文件中的last_refresh为当前日期
        config["last_daily_refresh"] = current_date
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置文件失败: {e}")



    def save_data(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f: json.dump(self.data, f, ensure_ascii=False, indent=2)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self.offset = e.pos()

    def mouseMoveEvent(self, e):
        if self.dragging: self.move(self.pos() + e.pos() - self.offset)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton: self.dragging = False

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.save_config()

    def moveEvent(self, e):
        super().moveEvent(e)
        self.save_config()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                    if "width" in config and "height" in config:
                        self.resize(config["width"], config["height"])
                    if "x" in config and "y" in config:
                        self.move(config["x"], config["y"])
                    if "opacity" in config:
                        self.setWindowOpacity(config["opacity"])
                    
                    # 加载分类和标签
                    if "categories" in config:
                        self.categories = config["categories"]
                    if "tags" in config:
                        self.tags = config["tags"]
                    
                    # 加载快捷键配置
                    if "shortcuts" in config:
                        # 合并默认快捷键和用户自定义快捷键
                        for key, value in config["shortcuts"].items():
                            if key in DEFAULT_SHORTCUTS:
                                self.shortcuts[key] = value
                return True
            except Exception:
                return False
        return False

    def save_config(self):
        config = {
            "width": self.width(),
            "height": self.height(),
            "x": self.x(),
            "y": self.y(),
            "opacity": self.windowOpacity(),
            "categories": self.categories,
            "tags": self.tags,
            "shortcuts": self.shortcuts
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except:
            pass

    def ensure_backup_dir(self):
        if not os.path.exists(BACKUP_DIR):
            os.makedirs(BACKUP_DIR)

    def get_backup_filename(self, prefix="backup"):
        timestamp = QDateTime.currentDateTime().toString("yyyyMMdd_HHmmss")
        return f"{prefix}_{timestamp}.json"

    def export_backup(self):
        self.ensure_backup_dir()
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出备份文件",
            os.path.join(BACKUP_DIR, self.get_backup_filename()),
            "JSON文件 (*.json)"
        )
        
        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(self.data, f, ensure_ascii=False, indent=2)
                return True, f"备份已导出到: {file_path}"
            except Exception as e:
                return False, f"导出失败: {str(e)}"
        return False, "用户取消操作"

    def import_backup(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "导入备份文件",
            BACKUP_DIR,
            "JSON文件 (*.json)"
        )
        
        if file_path:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    imported_data = json.load(f)
                
                # 验证数据格式
                if "daily" not in imported_data or "recent" not in imported_data:
                    return False, "无效的备份文件格式"
                
                # 自动备份当前数据
                self.ensure_backup_dir()
                auto_backup_path = os.path.join(
                    BACKUP_DIR, 
                    self.get_backup_filename("auto_before_import")
                )
                try:
                    with open(auto_backup_path, "w", encoding="utf-8") as f:
                        json.dump(self.data, f, ensure_ascii=False, indent=2)
                except:
                    pass
                
                # 导入新数据
                self.data = imported_data
                self.save_data()
                self.refresh_lists()
                
                return True, f"导入成功！当前数据已自动备份到: {auto_backup_path}"
            except Exception as e:
                return False, f"导入失败: {str(e)}"
        return False, "用户取消操作"

    def create_auto_backup(self):
        self.ensure_backup_dir()
        backup_path = os.path.join(
            BACKUP_DIR, 
            self.get_backup_filename("auto")
        )
        try:
            with open(backup_path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            print(f"自动备份已创建: {backup_path}")
            return True
        except Exception as e:
            print(f"自动备份失败: {str(e)}")
            return False

    def cleanup_old_backups(self, keep_days=7):
        self.ensure_backup_dir()
        try:
            cutoff_date = QDate.currentDate().addDays(-keep_days)
            for filename in os.listdir(BACKUP_DIR):
                if filename.endswith(".json"):
                    file_path = os.path.join(BACKUP_DIR, filename)
                    file_mtime = QDateTime.fromSecsSinceEpoch(
                        int(os.path.getmtime(file_path))
                    )
                    if file_mtime.date() < cutoff_date:
                        os.remove(file_path)
                        print(f"已删除旧备份: {file_path}")
        except Exception as e:
            print(f"清理旧备份失败: {str(e)}")

    def open_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("设置")
        dialog.setFixedSize(500, 600)
        
        # 设置对话框整体样式
        dialog.setStyleSheet('''
            QDialog { 
                background-color: rgba(30, 30, 35, 255); 
            }
            QLabel { 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QSlider::groove:horizontal {
                border: 1px solid #555;
                background: #3b3b45;
                height: 8px;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #6a6a7a;
                border: 1px solid #888;
                width: 18px;
                margin: -5px 0;
                border-radius: 9px;
            }
            QSlider::handle:horizontal:hover {
                background: #8a8a9a;
            }
            QPushButton { 
                background-color: #4a4a5a; 
                border-radius: 5px; 
                padding: 8px 15px; 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QPushButton:hover { 
                background-color: #5a5a6a; 
            }
            QLineEdit { 
                background-color: #3b3b45; 
                border: 1px solid #555; 
                border-radius: 5px; 
                padding: 8px; 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QListWidget {
                background-color: #3b3b45;
                border: 1px solid #555;
                border-radius: 5px;
                color: #ffffff;
            }
            QComboBox {
                background-color: #3b3b45;
                color: #ffffff;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 2px 25px 2px 8px;
                font-size: 12px;
                min-height: 20px;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: right center;
                width: 25px;
                border-left: 1px solid #555;
                border-top-right-radius: 3px;
                border-bottom-right-radius: 3px;
                background-color: #4a4a5a;
            }
            QComboBox::down-arrow {
                subcontrol-origin: content;
                subcontrol-position: center center;
                width: 10px;
                height: 10px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid #ffffff;
            }
            QComboBox::drop-down:hover {
                background-color: #5a5a6a;
            }
            QComboBox QAbstractItemView {
                background-color: #3b3b45;
                color: #ffffff;
                border: 1px solid #555;
                selection-background-color: #5a5a6a;
                selection-color: #ffffff;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 8px 10px;
                min-height: 20px;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: #5a5a6a;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: #3b3b45;
                width: 10px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background: #6a6a7a;
                border-radius: 5px;
                min-height: 20px;
            }
        ''')
        
        main_layout = QVBoxLayout(dialog)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        scroll_content = QWidget()
        # 设置滚动内容区域的背景色，与对话框一致
        scroll_content.setStyleSheet("""
            QWidget {
                background-color: rgba(30, 30, 35, 255);
            }
        """)
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setSpacing(15)
        scroll_layout.setContentsMargins(10, 10, 10, 10)
        
        # 透明度设置标题
        opacity_title = QLabel("透明度设置")
        opacity_title.setStyleSheet("font-weight: bold; font-size: 16px; color: #ffffff;")
        scroll_layout.addWidget(opacity_title)
        
        # 透明度设置
        op_l = QHBoxLayout()
        opacity_label = QLabel("透明度:")
        opacity_label.setStyleSheet("color: #ffffff; font-size: 14px;")
        op_l.addWidget(opacity_label)
        
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(20, 100)
        slider.setValue(int(self.windowOpacity() * 100))
        slider.valueChanged.connect(lambda v: self.setWindowOpacity(v / 100))
        op_l.addWidget(slider)
        scroll_layout.addLayout(op_l)
        
        # 添加分隔线
        separator1 = QLabel("")
        separator1.setStyleSheet("border-top: 1px solid #555;")
        scroll_layout.addWidget(separator1)
        
        # 快捷键设置标题
        shortcut_title = QLabel("快捷键设置")
        shortcut_title.setStyleSheet("font-weight: bold; font-size: 16px; color: #ffffff;")
        scroll_layout.addWidget(shortcut_title)
        
        # 快捷键说明
        shortcut_note = QLabel("点击快捷键输入框，然后按下新的快捷键组合")
        shortcut_note.setStyleSheet("color: #aaaaaa; font-size: 11px;")
        scroll_layout.addWidget(shortcut_note)
        
        # 存储快捷键输入框的引用，以便保存时读取
        shortcut_edits = {}
        
        # 为每个快捷键创建输入项
        for shortcut_key in DEFAULT_SHORTCUTS.keys():
            if shortcut_key in self.shortcut_descriptions:
                shortcut_layout = QHBoxLayout()
                
                # 快捷键描述标签
                desc_label = QLabel(self.shortcut_descriptions[shortcut_key] + ":")
                desc_label.setStyleSheet("color: #ffffff; font-size: 13px;")
                desc_label.setMinimumWidth(120)
                shortcut_layout.addWidget(desc_label)
                
                # 快捷键输入框
                shortcut_edit = QLineEdit()
                shortcut_edit.setText(self.shortcuts.get(shortcut_key, DEFAULT_SHORTCUTS[shortcut_key]))
                shortcut_edit.setReadOnly(True)  # 只读，通过事件捕获按键
                shortcut_edit.setMinimumWidth(120)
                shortcut_edit.setProperty("shortcut_key", shortcut_key)
                
                # 重置按钮
                reset_btn = QPushButton("重置")
                reset_btn.setMinimumWidth(60)
                reset_btn.setMinimumHeight(30)
                reset_btn.setStyleSheet("font-size: 12px; padding: 5px;")
                reset_btn.clicked.connect(lambda checked, key=shortcut_key, edit=shortcut_edit: self.reset_shortcut(key, edit))
                
                shortcut_layout.addWidget(shortcut_edit)
                shortcut_layout.addWidget(reset_btn)
                shortcut_layout.addStretch()
                
                shortcut_edits[shortcut_key] = shortcut_edit
                scroll_layout.addLayout(shortcut_layout)
        
        # 添加分隔线
        separator2 = QLabel("")
        separator2.setStyleSheet("border-top: 1px solid #555;")
        scroll_layout.addWidget(separator2)
        
        # 分类管理标题
        category_title = QLabel("分类管理")
        category_title.setStyleSheet("font-weight: bold; font-size: 16px; color: #ffffff;")
        scroll_layout.addWidget(category_title)
        
        # 分类列表
        category_list = QListWidget()
        category_list.addItems(self.categories)
        category_list.setMaximumHeight(100)
        scroll_layout.addWidget(category_list)
        
        # 分类操作按钮
        category_btn_layout = QHBoxLayout()
        
        add_category_btn = QPushButton("添加分类")
        add_category_btn.setMinimumHeight(30)
        add_category_btn.clicked.connect(lambda: self.add_category(category_list))
        category_btn_layout.addWidget(add_category_btn)
        
        remove_category_btn = QPushButton("删除选中")
        remove_category_btn.setMinimumHeight(30)
        remove_category_btn.clicked.connect(lambda: self.remove_category(category_list))
        category_btn_layout.addWidget(remove_category_btn)
        
        scroll_layout.addLayout(category_btn_layout)
        
        # 添加分隔线
        separator3 = QLabel("")
        separator3.setStyleSheet("border-top: 1px solid #555;")
        scroll_layout.addWidget(separator3)
        
        # 标签管理标题
        tag_title = QLabel("标签管理")
        tag_title.setStyleSheet("font-weight: bold; font-size: 16px; color: #ffffff;")
        scroll_layout.addWidget(tag_title)
        
        # 标签列表
        tag_list = QListWidget()
        tag_list.addItems(self.tags)
        tag_list.setMaximumHeight(100)
        scroll_layout.addWidget(tag_list)
        
        # 标签操作按钮
        tag_btn_layout = QHBoxLayout()
        
        add_tag_btn = QPushButton("添加标签")
        add_tag_btn.setMinimumHeight(30)
        add_tag_btn.clicked.connect(lambda: self.add_tag(tag_list))
        tag_btn_layout.addWidget(add_tag_btn)
        
        remove_tag_btn = QPushButton("删除选中")
        remove_tag_btn.setMinimumHeight(30)
        remove_tag_btn.clicked.connect(lambda: self.remove_tag(tag_list))
        tag_btn_layout.addWidget(remove_tag_btn)
        
        scroll_layout.addLayout(tag_btn_layout)
        
        # 添加分隔线
        separator4 = QLabel("")
        separator4.setStyleSheet("border-top: 1px solid #555;")
        scroll_layout.addWidget(separator4)
        
        # 数据备份与恢复标题
        backup_title = QLabel("数据备份与恢复")
        backup_title.setStyleSheet("font-weight: bold; font-size: 16px; color: #ffffff;")
        scroll_layout.addWidget(backup_title)
        
        # 备份恢复容器
        backup_container = QWidget()
        backup_container.setStyleSheet("""
            QWidget {
                background-color: rgba(50, 50, 55, 200);
                border: 1px solid #555;
                border-radius: 8px;
            }
        """)
        
        backup_layout = QVBoxLayout(backup_container)
        backup_layout.setSpacing(15)
        backup_layout.setContentsMargins(20, 20, 20, 20)
        
        # 导出备份按钮
        export_btn = QPushButton("导出备份")
        export_btn.setMinimumHeight(40)
        export_btn.clicked.connect(lambda: self.handle_export_backup(dialog))
        backup_layout.addWidget(export_btn)
        
        # 导入备份按钮
        import_btn = QPushButton("导入备份")
        import_btn.setMinimumHeight(40)
        import_btn.clicked.connect(lambda: self.handle_import_backup(dialog))
        backup_layout.addWidget(import_btn)
        
        # 状态标签
        self.backup_status_label = QLabel("")
        self.backup_status_label.setStyleSheet("color: #55aa55; font-size: 12px;")
        self.backup_status_label.setWordWrap(True)
        self.backup_status_label.setMinimumHeight(30)
        backup_layout.addWidget(self.backup_status_label)
        
        scroll_layout.addWidget(backup_container)
        
        # 添加伸缩空间
        scroll_layout.addStretch()
        
        # 设置滚动区域内容
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area)
        
        # 按钮区域
        btn_l = QHBoxLayout()
        btn_l.addStretch()
        
        cancel_btn = QPushButton("取消")
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setMinimumWidth(80)
        cancel_btn.clicked.connect(dialog.reject)
        btn_l.addWidget(cancel_btn)
        
        ok_btn = QPushButton("确定")
        ok_btn.setMinimumHeight(40)
        ok_btn.setMinimumWidth(80)
        ok_btn.clicked.connect(lambda: self.save_settings_and_close(dialog, shortcut_edits, category_list, tag_list))
        btn_l.addWidget(ok_btn)
        
        main_layout.addLayout(btn_l)
        
        dialog.exec()
    
    def reset_shortcut(self, shortcut_key, edit_widget):
        # 重置快捷键为默认值
        default_value = DEFAULT_SHORTCUTS.get(shortcut_key, "")
        edit_widget.setText(default_value)
    
    def add_category(self, list_widget):
        # 添加新分类
        text = self.show_input_dialog("添加分类", "请输入分类名称:")
        if text and text.strip():
            if text.strip() not in self.categories:
                list_widget.addItem(text.strip())
    
    def remove_category(self, list_widget):
        # 删除选中的分类
        current_item = list_widget.currentItem()
        if current_item:
            category = current_item.text()
            # 不允许删除所有分类，至少保留一个
            if list_widget.count() > 1:
                list_widget.takeItem(list_widget.row(current_item))
            else:
                self.show_warning_dialog("警告", "至少需要保留一个分类！")
    
    def add_tag(self, list_widget):
        # 添加新标签
        text = self.show_input_dialog("添加标签", "请输入标签名称:")
        if text and text.strip():
            if text.strip() not in self.tags:
                list_widget.addItem(text.strip())
    
    def show_input_dialog(self, title, label_text):
        # 自定义输入对话框，使用与应用一致的样式
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setFixedSize(300, 150)
        dialog.setStyleSheet('''
            QDialog { 
                background-color: rgba(30, 30, 35, 255); 
            }
            QLabel { 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QLineEdit { 
                background-color: #3b3b45; 
                border: 1px solid #555; 
                border-radius: 5px; 
                padding: 8px; 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QPushButton { 
                background-color: #4a4a5a; 
                border-radius: 5px; 
                padding: 8px 15px; 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QPushButton:hover { 
                background-color: #5a5a6a; 
            }
        ''')
        
        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 标签
        label = QLabel(label_text)
        layout.addWidget(label)
        
        # 输入框
        input_edit = QLineEdit()
        layout.addWidget(input_edit)
        
        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        cancel_btn = QPushButton("取消")
        cancel_btn.setMinimumWidth(80)
        cancel_btn.clicked.connect(dialog.reject)
        btn_layout.addWidget(cancel_btn)
        
        ok_btn = QPushButton("确定")
        ok_btn.setMinimumWidth(80)
        ok_btn.clicked.connect(dialog.accept)
        btn_layout.addWidget(ok_btn)
        
        layout.addLayout(btn_layout)
        
        # 显示对话框
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return input_edit.text()
        return None
    
    def show_warning_dialog(self, title, message):
        # 自定义警告对话框，使用与应用一致的样式
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setFixedSize(350, 120)
        dialog.setStyleSheet('''
            QDialog { 
                background-color: rgba(30, 30, 35, 255); 
            }
            QLabel { 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QPushButton { 
                background-color: #4a4a5a; 
                border-radius: 5px; 
                padding: 8px 15px; 
                color: #ffffff; 
                font-family: 'Microsoft YaHei'; 
                font-size: 14px; 
            }
            QPushButton:hover { 
                background-color: #5a5a6a; 
            }
        ''')
        
        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 消息标签
        label = QLabel(message)
        label.setWordWrap(True)
        layout.addWidget(label)
        
        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        ok_btn = QPushButton("确定")
        ok_btn.setMinimumWidth(80)
        ok_btn.clicked.connect(dialog.accept)
        btn_layout.addWidget(ok_btn)
        
        layout.addLayout(btn_layout)
        
        dialog.exec()
    
    def remove_tag(self, list_widget):
        # 删除选中的标签
        current_item = list_widget.currentItem()
        if current_item:
            list_widget.takeItem(list_widget.row(current_item))
    
    def save_settings_and_close(self, dialog, shortcut_edits, category_list, tag_list):
        # 保存快捷键设置
        for key, edit in shortcut_edits.items():
            self.shortcuts[key] = edit.text()
        
        # 保存分类设置
        new_categories = []
        for i in range(category_list.count()):
            new_categories.append(category_list.item(i).text())
        self.categories = new_categories
        
        # 保存标签设置
        new_tags = []
        for i in range(tag_list.count()):
            new_tags.append(tag_list.item(i).text())
        self.tags = new_tags
        
        # 重新绑定快捷键
        self.bind_shortcuts()
        
        # 保存配置
        self.save_config()
        
        # 更新主界面的分类和标签选择器
        if hasattr(self, 'category_combo'):
            current_category = self.category_combo.currentText()
            self.category_combo.clear()
            self.category_combo.addItems(self.categories)
            # 尝试恢复之前的选择
            index = self.category_combo.findText(current_category)
            if index >= 0:
                self.category_combo.setCurrentIndex(index)
        
        if hasattr(self, 'category_filter_combo'):
            current_filter = self.category_filter_combo.currentText()
            self.category_filter_combo.clear()
            self.category_filter_combo.addItem("全部")
            self.category_filter_combo.addItems(self.categories)
            # 尝试恢复之前的选择
            index = self.category_filter_combo.findText(current_filter)
            if index >= 0:
                self.category_filter_combo.setCurrentIndex(index)
        
        if hasattr(self, 'tag_filter_combo'):
            current_tag_filter = self.tag_filter_combo.currentText()
            self.tag_filter_combo.clear()
            self.tag_filter_combo.addItem("全部")
            self.tag_filter_combo.addItems(self.tags)
            # 尝试恢复之前的选择
            index = self.tag_filter_combo.findText(current_tag_filter)
            if index >= 0:
                self.tag_filter_combo.setCurrentIndex(index)
        
        dialog.accept()

    def handle_export_backup(self, dialog):
        success, message = self.export_backup()
        if hasattr(self, 'backup_status_label'):
            if success:
                self.backup_status_label.setStyleSheet("color: #55aa55; font-size: 12px;")
            else:
                self.backup_status_label.setStyleSheet("color: #ff5555; font-size: 12px;")
            self.backup_status_label.setText(message)

    def handle_import_backup(self, dialog):
        success, message = self.import_backup()
        if hasattr(self, 'backup_status_label'):
            if success:
                self.backup_status_label.setStyleSheet("color: #55aa55; font-size: 12px;")
            else:
                self.backup_status_label.setStyleSheet("color: #ff5555; font-size: 12px;")
            self.backup_status_label.setText(message)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = TodoApp()
    window.show()
    sys.exit(app.exec())
