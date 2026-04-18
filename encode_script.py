import base64

code = '''import sys, json, os
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QListWidget, QSystemTrayIcon, QMenu, QTabWidget, QDateEdit, QSlider, QListWidgetItem, QCheckBox)
from PyQt6.QtCore import Qt, QPoint, QDate
from PyQt6.QtGui import QAction

DATA_FILE = "todo_data.json"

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

    def init_window(self):
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(350, 500)
        self.setWindowOpacity(0.9)
        screen = QApplication.primaryScreen().geometry()
        self.move(screen.width() - self.width() - 50, 50)

    def init_ui(self):
        self.setStyleSheet('''
            QWidget { color: #ffffff; font-family: 'Microsoft YaHei'; }
            #MainWindow { background-color: rgba(30, 30, 35, 230); border-radius: 10px; }
            QLineEdit, QDateEdit { background-color: #3b3b45; border: 1px solid #555; border-radius: 5px; padding: 5px; }
            QPushButton { background-color: #4a4a5a; border-radius: 5px; padding: 5px 10px; }
            QPushButton:hover { background-color: #5a5a6a; }
            QTabWidget::pane { border: 0; }
            QTabBar::tab { background: transparent; padding: 8px 20px; color: #888; }
            QTabBar::tab:selected { color: #fff; font-weight: bold; border-bottom: 2px solid #fff; }
            QListWidget { background: transparent; border: none; }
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
        self.pin_btn = QPushButton("🔓")
        self.pin_btn.clicked.connect(self.toggle_pin)
        self.close_btn = QPushButton("✖")
        self.close_btn.clicked.connect(self.hide)
        hl.addWidget(title)
        hl.addStretch()
        hl.addWidget(self.pin_btn)
        hl.addWidget(self.close_btn)
        layout.addLayout(hl)

        op_l = QHBoxLayout()
        op_l.addWidget(QLabel("透明度:"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(20, 100)
        self.slider.setValue(90)
        self.slider.valueChanged.connect(lambda v: self.setWindowOpacity(v / 100))
        op_l.addWidget(self.slider)
        layout.addLayout(op_l)

        in_l = QHBoxLayout()
        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText("输入待办事项...")
        self.date_picker = QDateEdit()
        self.date_picker.setCalendarPopup(True)
        self.date_picker.setDate(QDate.currentDate())
        add_btn = QPushButton("+")
        add_btn.clicked.connect(self.add_task)
        in_l.addWidget(self.input_box)
        in_l.addWidget(self.date_picker)
        in_l.addWidget(add_btn)
        layout.addLayout(in_l)

        self.tabs = QTabWidget()
        self.daily_list = QListWidget()
        self.recent_list = QListWidget()
        self.tabs.addTab(self.recent_list, "最近事务")
        self.tabs.addTab(self.daily_list, "每日事务")
        self.tabs.currentChanged.connect(lambda i: self.date_picker.setVisible(i == 0))
        layout.addWidget(self.tabs)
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

    def add_task(self):
        text = self.input_box.text().strip()
        if not text: return
        if self.tabs.currentIndex() == 0:
            self.data["recent"].append({"text": text, "deadline": self.date_picker.date().toString("yyyy-MM-dd"), "done": False})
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
        if task["done"]: tl.setStyleSheet("text-decoration: line-through; color: gray;")
        l.addWidget(cb)
        l.addWidget(tl)
        if t_type == "recent":
            dl = QLabel(task["deadline"])
            dl.setStyleSheet("color: #aaa; font-size: 10px;")
            l.addStretch()
            l.addWidget(dl)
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

    def load_data(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f: self.data = json.load(f)
            except: pass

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

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = TodoApp()
    window.show()
    sys.exit(app.exec())'''

encoded = base64.b64encode(code.encode('utf-8')).decode('utf-8')
print(encoded)