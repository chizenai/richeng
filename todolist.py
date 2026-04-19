import sys, json, os
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QListWidget, QSystemTrayIcon, QMenu, QDateTimeEdit, QSlider, QListWidgetItem, QCheckBox, QDialog, QComboBox)
from PyQt6.QtCore import Qt, QPoint, QDateTime, QMimeData
from PyQt6.QtGui import QAction, QDrag

def get_app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))

APP_DIR = get_app_dir()
DATA_FILE = os.path.join(APP_DIR, "todo_data.json")
CONFIG_FILE = os.path.join(APP_DIR, "todo_config.json")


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
        self.load_data()
        self.init_window()
        self.init_ui()
        self.init_tray_icon()
        self.dragging = False
        self.offset = QPoint()
        
        # 移除定时器，使用更可靠的日期判断方法
        # 在load_data时会自动检查日期变化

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

        # 第一行：输入框和任务类型按钮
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
        
        # 第二行：日期时间选择器和添加按钮
        date_layout = QHBoxLayout()
        self.date_picker = QDateTimeEdit()
        self.date_picker.setCalendarPopup(True)
        self.date_picker.setDateTime(QDateTime.currentDateTime())
        self.date_picker.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.date_picker.setVisible(False)  # 默认隐藏，因为默认任务类型是每日事务
        
        add_btn = QPushButton("+")
        add_btn.clicked.connect(self.add_task)
        
        date_layout.addWidget(self.date_picker)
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
        self.daily_sort_combo.addItems(["默认顺序", "按完成状态"])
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
        self.recent_sort_combo.addItems(["默认顺序", "按截止日期", "按完成状态", "自动排序（即将到期优先）"])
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

    def add_task(self):
        text = self.input_box.text().strip()
        if not text: return
        if self.recent_btn.isChecked():
            self.data["recent"].append({"text": text, "deadline": self.date_picker.dateTime().toString("yyyy-MM-dd HH:mm"), "done": False})
        else:
            self.data["daily"].append({"text": text, "done": False})
        self.input_box.clear()
        self.save_data()
        self.refresh_lists()

    def refresh_lists(self):
        self.daily_list.clear()
        self.recent_list.clear()
        for idx, task in enumerate(self.data["recent"]):
            item = QListWidgetItem()
            w = self.create_task_widget(task, idx, "recent")
            item.setSizeHint(w.sizeHint())
            self.recent_list.addItem(item)
            self.recent_list.setItemWidget(item, w)
        for idx, task in enumerate(self.data["daily"]):
            item = QListWidgetItem()
            w = self.create_task_widget(task, idx, "daily")
            item.setSizeHint(w.sizeHint())
            self.daily_list.addItem(item)
            self.daily_list.setItemWidget(item, w)

    def create_task_widget(self, task, index, t_type):
        w = QWidget()
        l = QHBoxLayout(w)
        l.setContentsMargins(0, 5, 0, 5)
        cb = QCheckBox()
        cb.setChecked(task["done"])
        cb.stateChanged.connect(lambda state, i=index, t=t_type: self.toggle_task(t, i, state))
        tl = QLabel(task["text"])
        if task["done"]:
            tl.setStyleSheet("text-decoration: line-through; color: gray;")
        elif t_type == "recent":
            # 检查是否需要标红提醒（截止日期在3天内）
            try:
                deadline = QDateTime.fromString(task["deadline"], "yyyy-MM-dd HH:mm")
                current = QDateTime.currentDateTime()
                days_left = current.daysTo(deadline)
                if days_left <= 3 and days_left >= 0:
                    tl.setStyleSheet("color: #ff5555; font-weight: bold;")
            except:
                pass
        l.addWidget(cb)
        l.addWidget(tl)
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

    def edit_task(self, index, t_type):
        # 编辑任务的完整功能
        task = self.data[t_type][index]
        
        # 创建对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("编辑任务")
        dialog.setFixedSize(400, 280)
        # 设置对话框样式，与主界面保持一致
        dialog.setStyleSheet('''
            QDialog { background-color: rgba(30, 30, 35, 230); }
            QLabel { color: #ffffff; font-family: 'Microsoft YaHei'; font-size: 14px; }
            QLineEdit, QDateTimeEdit { background-color: #3b3b45; border: 1px solid #555; border-radius: 5px; padding: 8px; color: #ffffff; font-family: 'Microsoft YaHei'; font-size: 14px; }
            QPushButton { background-color: #4a4a5a; border-radius: 5px; padding: 8px 15px; color: #ffffff; font-family: 'Microsoft YaHei'; font-size: 14px; }
            QPushButton:hover { background-color: #5a5a6a; }
            QPushButton:checked { background-color: #6a6a7a; border: 1px solid #ffffff; }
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
            
            # 获取新的任务类型
            new_type = "recent" if recent_radio.isChecked() else "daily"
            
            # 更新任务数据
            if new_type == t_type:
                # 类型不变，只更新内容和截止时间
                self.data[t_type][index]["text"] = new_text
                if new_type == "recent":
                    new_time = date_picker.dateTime().toString("yyyy-MM-dd HH:mm")
                    self.data[t_type][index]["deadline"] = new_time
            else:
                # 类型改变，需要移动任务
                # 从原类型中移除
                old_task = self.data[t_type].pop(index)
                
                # 创建新任务
                new_task = {"text": new_text, "done": old_task["done"]}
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
            "opacity": self.windowOpacity()
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except:
            pass

    def open_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("设置")
        dialog.setFixedSize(300, 150)
        layout = QVBoxLayout(dialog)
        
        op_l = QHBoxLayout()
        op_l.addWidget(QLabel("透明度:"))
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(20, 100)
        slider.setValue(int(self.windowOpacity() * 100))
        slider.valueChanged.connect(lambda v: self.setWindowOpacity(v / 100))
        op_l.addWidget(slider)
        layout.addLayout(op_l)
        
        btn_l = QHBoxLayout()
        btn_l.addStretch()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(dialog.accept)
        btn_l.addWidget(ok_btn)
        layout.addLayout(btn_l)
        
        dialog.exec()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = TodoApp()
    window.show()
    sys.exit(app.exec())
