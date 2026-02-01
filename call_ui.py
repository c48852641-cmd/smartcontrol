import json
import os
import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QDialog, QFrame,
    QTabWidget, QAbstractItemView, QLineEdit, QGraphicsOpacityEffect,
    QMessageBox, QDialogButtonBox, QFormLayout, QGraphicsDropShadowEffect
)
# [修改] 引入 QGuiApplication 以获取屏幕尺寸
from PySide6.QtGui import QFont, QPixmap, QImage, QColor, QGuiApplication
# [修改] 引入 QEvent 以拦截最大化事件
from PySide6.QtCore import Qt, QTimer, QSize, Signal, QPropertyAnimation, QEasingCurve, QEvent
import qtawesome as qta


# ==============================================================================
# 0. 通用组件: Toast (仿手机提示) & 聊天气泡
# ==============================================================================
class Toast(QLabel):
    def __init__(self, parent, text):
        super().__init__(parent)
        self.setText(text)
        self.setStyleSheet("""
            QLabel {
                background-color: rgba(0, 0, 0, 180);
                color: white;
                padding: 10px 20px;
                border-radius: 20px;
                font-size: 14px;
            }
        """)
        self.adjustSize()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if parent:
            self.move((parent.width() - self.width()) // 2, parent.height() - 80)
        self.show()

        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.anim = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.anim.setDuration(2000)
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.Type.InExpo)
        self.anim.finished.connect(self.close)
        self.anim.start()


class ChatBubble(QWidget):
    def __init__(self, text, is_me, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)

        self.lbl_text = QLabel(text)
        self.lbl_text.setWordWrap(True)
        self.lbl_text.setMaximumWidth(230)
        self.lbl_text.setFont(QFont("Microsoft YaHei", 10))

        bg_color = "#95EC69" if is_me else "#FFFFFF"
        self.lbl_text.setStyleSheet(f"""
            QLabel {{
                background-color: {bg_color};
                color: black;
                border-radius: 10px;
                padding: 10px 12px;
            }}
        """)

        avatar = QLabel()
        avatar.setFixedSize(36, 36)
        icon_str = "fa5s.user" if is_me else "fa5s.user-circle"
        icon_col = "#DDD" if is_me else "#3498DB"
        if hasattr(qta, 'icon'):
            avatar.setPixmap(qta.icon(icon_str, color=icon_col).pixmap(36, 36))

        if is_me:
            layout.addStretch()
            layout.addWidget(self.lbl_text)
            layout.addWidget(avatar)
        else:
            layout.addWidget(avatar)
            layout.addWidget(self.lbl_text)
            layout.addStretch()


# ==============================================================================
# 1. 辅助对话框
# ==============================================================================
class ActionSelectionDialog(QDialog):
    def __init__(self, parent, name, ip):
        super().__init__(parent)
        self.setWindowTitle(f"联系: {name}")
        self.setFixedSize(300, 340)
        self.result_action = None
        self.setStyleSheet("QDialog { background-color: white; border-radius: 10px; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        h_info = QHBoxLayout()
        lbl_icon = QLabel()
        if hasattr(qta, 'icon'): lbl_icon.setPixmap(qta.icon('fa5s.user-circle', color='#3498DB').pixmap(60, 60))
        h_info.addWidget(lbl_icon)

        v_text = QVBoxLayout()
        lbl_name = QLabel(name)
        lbl_name.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        lbl_ip = QLabel(ip)
        lbl_ip.setStyleSheet("color: #999; font-size: 12px;")
        v_text.addWidget(lbl_name)
        v_text.addWidget(lbl_ip)
        h_info.addLayout(v_text)
        h_info.addStretch()
        layout.addLayout(h_info)
        layout.addSpacing(20)

        btn_css = """
            QPushButton { background-color: #F8F9FA; border: 1px solid #EEE; border-radius: 8px; padding: 10px; text-align: left; padding-left: 20px; color: #333; }
            QPushButton:hover { background-color: #EBF5FB; border-color: #3498DB; color: #3498DB; }
        """
        b1 = QPushButton("💬  发送消息")
        b1.setStyleSheet(btn_css)
        b1.clicked.connect(lambda: self.finish_action("chat"))
        b2 = QPushButton("📞  语音通话")
        b2.setStyleSheet(btn_css)
        b2.clicked.connect(lambda: self.finish_action("voice"))
        b3 = QPushButton("📹  视频通话")
        b3.setStyleSheet(btn_css)
        b3.clicked.connect(lambda: self.finish_action("video"))

        layout.addWidget(b1)
        layout.addWidget(b2)
        layout.addWidget(b3)
        layout.addStretch()

        h_mgr = QHBoxLayout()
        be = QPushButton("✏️ 修改")
        bd = QPushButton("🗑️ 删除")
        be.setStyleSheet("border:none; color:#999;")
        bd.setStyleSheet("border:none; color:#E74C3C;")
        be.setCursor(Qt.CursorShape.PointingHandCursor)
        bd.setCursor(Qt.CursorShape.PointingHandCursor)
        be.clicked.connect(lambda: self.finish_action("edit"))
        bd.clicked.connect(lambda: self.finish_action("delete"))
        h_mgr.addWidget(be)
        h_mgr.addStretch()
        h_mgr.addWidget(bd)
        layout.addLayout(h_mgr)

    def finish_action(self, act):
        self.result_action = act
        self.accept()


class ContactInputDialog(QDialog):
    def __init__(self, parent=None, name="", ip=""):
        super().__init__(parent)
        self.setWindowTitle("联系人")
        self.setFixedSize(300, 150)
        self.setStyleSheet("background-color:white; color:black;")
        l = QVBoxLayout(self)
        f = QFormLayout()
        self.n = QLineEdit(name)
        self.n.setPlaceholderText("姓名")
        self.n.setStyleSheet("border:1px solid #CCC; padding:5px;")
        self.i = QLineEdit(ip)
        self.i.setPlaceholderText("IP")
        self.i.setStyleSheet("border:1px solid #CCC; padding:5px;")
        f.addRow("姓名:", self.n)
        f.addRow("IP:", self.i)
        l.addLayout(f)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        l.addWidget(b)

    def get_data(self): return self.n.text(), self.i.text()


class IpDialDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("IP直拨")
        self.setFixedSize(300, 150)
        self.setStyleSheet("background-color:white; color:black;")
        l = QVBoxLayout(self)
        self.ip = QLineEdit()
        self.ip.setPlaceholderText("输入对方IP地址")
        self.ip.setStyleSheet("border:1px solid #CCC; padding:5px;")
        l.addWidget(QLabel("请输入目标IP:"))
        l.addWidget(self.ip)
        h = QHBoxLayout()
        b1 = QPushButton("💬 消息")
        b1.clicked.connect(lambda: self.done_act("chat"))
        b2 = QPushButton("📞 语音")
        b2.clicked.connect(lambda: self.done_act("voice"))
        b3 = QPushButton("📹 视频")
        b3.clicked.connect(lambda: self.done_act("video"))
        h.addWidget(b1)
        h.addWidget(b2)
        h.addWidget(b3)
        l.addLayout(h)
        self.act = None
        self.target_ip = ""

    def done_act(self, act):
        self.act = act
        self.target_ip = self.ip.text().strip()
        if self.target_ip: self.accept()


# ==============================================================================
# 2. 聊天窗口
# ==============================================================================
class ChatWindow(QWidget):
    def __init__(self, manager, name, ip):
        super().__init__()
        self.manager = manager
        self.peer_name = name
        self.peer_ip = ip
        safe_ip = ip.replace('.', '_').replace(':', '')
        self.history_file = f"chat_{safe_ip}.json"

        self.setWindowTitle(f"{name}")
        self.resize(400, 600)
        self.setStyleSheet("background-color: #F5F5F5;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QFrame()
        header.setStyleSheet("background-color: #EDEDED; border-bottom: 1px solid #DCDCDC;")
        header.setFixedHeight(50)
        h_layout = QHBoxLayout(header)
        lbl_title = QLabel(f"与 {name} 聊天中")
        lbl_title.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Bold))
        h_layout.addWidget(lbl_title)
        layout.addWidget(header)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("QListWidget { border: none; background: #F5F5F5; }")
        self.list_widget.setSelectionMode(QAbstractItemView.NoSelection)
        self.list_widget.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        layout.addWidget(self.list_widget)

        bottom = QFrame()
        bottom.setStyleSheet("background-color: #F7F7F7; border-top: 1px solid #DCDCDC;")
        bottom.setFixedHeight(70)
        b_layout = QHBoxLayout(bottom)
        b_layout.setContentsMargins(10, 10, 10, 10)

        self.inp = QLineEdit()
        self.inp.setPlaceholderText("发消息...")
        self.inp.setStyleSheet(
            "border: 1px solid #DDD; border-radius: 5px; padding: 8px; background: white; color: black;")
        self.inp.returnPressed.connect(self.send_msg)

        btn_send = QPushButton("发送")
        btn_send.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_send.setFixedSize(60, 36)
        btn_send.setStyleSheet("background-color: #07C160; color: white; border-radius: 5px; font-weight: bold;")
        btn_send.clicked.connect(self.send_msg)

        b_layout.addWidget(self.inp)
        b_layout.addWidget(btn_send)
        layout.addWidget(bottom)

        self.manager.sig_text_received.connect(self.on_recv)
        QTimer.singleShot(100, self.load_history)

    def send_msg(self):
        t = self.inp.text().strip()
        if not t: return
        self.add_msg_item(t, True)
        self.manager.send_text(self.peer_ip, t)
        self.inp.clear()

    def on_recv(self, ip, t):
        if ip == self.peer_ip: self.add_msg_item(t, False)

    def add_msg_item(self, text, is_me):
        bubble_widget = ChatBubble(text, is_me)
        item = QListWidgetItem(self.list_widget)
        item.setSizeHint(bubble_widget.sizeHint() + QSize(0, 20))
        self.list_widget.setItemWidget(item, bubble_widget)
        self.list_widget.scrollToBottom()
        self.save_msg({"text": text, "is_me": is_me, "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})

    def load_history(self):
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    for m in json.load(f): self.add_msg_item(m['text'], m['is_me'])
            except:
                pass

    def save_msg(self, m):
        h = []
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    h = json.load(f)
            except:
                pass
        h.append(m)
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(h[-50:], f, indent=4)
        except:
            pass


# ==============================================================================
# 3. 通话窗口 (核心修改区域)
# ==============================================================================
class CallWindow(QDialog):
    sig_save_log = Signal(dict)

    def __init__(self, manager, name, ip, is_incoming=False, auto_video=False):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        # 允许最大化
        self.setWindowFlags(Qt.Window)

        self.manager = manager
        self.peer_name = name
        self.peer_ip = ip
        self.is_incoming = is_incoming
        self.is_video_mode = auto_video
        self.call_seconds = 0
        self.call_start_time = None
        self.swapped_video = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_timer)
        self.init_ui()
        self.setup_signals()

        if is_incoming:
            self.lbl_status.setText("邀请你进行通话...")
            self.set_state(incoming=True)
        else:
            self.lbl_status.setText("正在呼叫...")
            self.set_state(incoming=False)
            QTimer.singleShot(200, self.start_dial)

    def start_dial(self):
        self.manager.dial(self.peer_ip)
        QTimer.singleShot(800, lambda: self.manager.send_invite(self.is_video_mode))

    def init_ui(self):
        self.setWindowTitle("通话中")
        self.resize(360, 640)
        self.setStyleSheet("background-color: #222; color: white;")

        self.lbl_big = QLabel(self)
        self.lbl_big.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_big.setScaledContents(True)
        self.lbl_big.setStyleSheet("background-color: #111;")

        self.ctrl_panel = QFrame(self)
        self.ctrl_panel.setStyleSheet("background: transparent;")
        v_main = QVBoxLayout(self.ctrl_panel)
        v_main.setContentsMargins(20, 60, 20, 40)

        self.info_container = QWidget()
        v_info = QVBoxLayout(self.info_container)
        self.lbl_av = QLabel()
        self.lbl_av.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if hasattr(qta, 'icon'): self.lbl_av.setPixmap(qta.icon('fa5s.user', color='white').pixmap(100, 100))
        self.lbl_nm = QLabel(self.peer_name)
        self.lbl_nm.setStyleSheet("font-size: 26px; font-weight: bold; color: white;")
        self.lbl_nm.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_status = QLabel("...")
        self.lbl_status.setStyleSheet("color: #CCC; font-size: 14px;")
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v_info.addWidget(self.lbl_av)
        v_info.addWidget(self.lbl_nm)
        v_info.addWidget(self.lbl_status)
        v_main.addWidget(self.info_container)
        v_main.addStretch()

        h_btns = QHBoxLayout()
        h_btns.setSpacing(20)
        h_btns.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_mute = self.mk_btn("fa5s.microphone", "静音", self.toggle_mute, True, checked=True)
        self.btn_video = self.mk_btn("fa5s.video", "摄像头", self.toggle_video, True, checked=self.is_video_mode)

        self.btn_reject = self.mk_btn("fa5s.phone-slash", "拒绝", self.on_reject, False, "#FF4D4F")
        self.btn_hangup = self.mk_btn("fa5s.phone-slash", "挂断", self.on_hangup, False, "#FF4D4F")
        self.btn_accept = self.mk_btn("fa5s.phone", "接听", self.on_accept, False, "#2ECC71")

        h_btns.addWidget(self.btn_mute)
        h_btns.addWidget(self.btn_reject)
        h_btns.addWidget(self.btn_hangup)
        h_btns.addWidget(self.btn_accept)
        h_btns.addWidget(self.btn_video)
        v_main.addLayout(h_btns)

        self.lbl_small = QLabel(self)
        self.lbl_small.setFixedSize(100, 150)
        self.lbl_small.setStyleSheet("border: 2px solid white; background-color: black;")
        self.lbl_small.setScaledContents(True)
        self.lbl_small.hide()

        if not self.is_video_mode: self.btn_video.hide()

    # [核心修改] 拦截最大化事件，执行自定义放大逻辑
    def changeEvent(self, event):
        if event.type() == QEvent.Type.WindowStateChange:
            if self.windowState() & Qt.WindowState.WindowMaximized:
                self.setWindowState(Qt.WindowState.WindowNoState)
                self.custom_maximize()
        super().changeEvent(event)

    def custom_maximize(self):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        default_w, default_h = 360, 640
        # 宽度3倍，高度3倍但限制在屏幕90%高度内
        target_w = default_w * 3
        target_h = min(default_h * 3, int(screen.height() * 0.9))

        # 再次确保宽度不超过屏幕90%
        target_w = min(target_w, int(screen.width() * 0.9))

        self.resize(target_w, target_h)
        # 居中
        new_x = screen.x() + (screen.width() - target_w) // 2
        new_y = screen.y() + (screen.height() - target_h) // 2
        self.move(new_x, new_y)

    def resizeEvent(self, e):
        r = self.rect()
        self.lbl_big.setGeometry(r)
        self.ctrl_panel.setGeometry(r)
        self.lbl_small.move(self.width() - 115, 20)
        super().resizeEvent(e)

    def mousePressEvent(self, e):
        if self.lbl_small.isVisible() and self.lbl_small.geometry().contains(e.pos()):
            self.swapped_video = not self.swapped_video
            self.upd_local(QImage())
            pass

    def mk_btn(self, icon, text, func, toggle=False, bg="rgba(255,255,255,0.2)", checked=False):
        c = QWidget()
        v = QVBoxLayout(c)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        btn = QPushButton()
        btn.setFixedSize(65, 65)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)

        if hasattr(qta, 'icon'):
            btn.setIcon(qta.icon(icon, color='white'))
            btn.setIconSize(QSize(30, 30))

        self.btn_style_base = "border-radius: 32px; border: 1px solid rgba(255,255,255,0.3);"
        btn.setStyleSheet(f"QPushButton {{ background-color: {bg}; {self.btn_style_base} }}")

        if toggle:
            btn.setCheckable(True)
            btn.setChecked(checked)

        btn.clicked.connect(func)

        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: white; font-size: 12px;")

        v.addWidget(btn)
        v.addWidget(lbl)
        c.real_btn = btn
        return c

    def set_state(self, incoming):
        if incoming:
            self.btn_accept.show()
            self.btn_reject.show()
            self.btn_hangup.hide()
            self.btn_mute.hide()
            self.btn_video.hide()
        else:
            self.btn_accept.hide()
            self.btn_reject.hide()
            self.btn_hangup.show()
            self.btn_mute.show()
            if self.is_video_mode:
                self.btn_video.show()
            else:
                self.btn_video.hide()

    def on_peer_ringing(self):
        self.lbl_status.setText("对方手机震动中...")

    def setup_signals(self):
        self.manager.sig_call_accepted.connect(self.on_conn)
        self.manager.sig_call_rejected.connect(self.on_rej)
        self.manager.sig_call_ended.connect(self.on_end)
        self.manager.sig_peer_ringing.connect(self.on_peer_ringing)
        self.manager.sig_remote_video.connect(self.upd_remote)
        self.manager.sig_local_video.connect(self.upd_local)
        self.manager.sig_video_stopped.connect(self.on_remote_video_stop)

    def update_timer(self):
        self.call_seconds += 1
        m, s = divmod(self.call_seconds, 60)
        self.lbl_status.setText(f"{m:02d}:{s:02d}")

    def on_remote_video_stop(self):
        self.info_container.show()
        if self.swapped_video:
            self.lbl_small.clear()
            self.lbl_small.hide()
        else:
            self.lbl_big.clear()

    def upd_remote(self, data):
        if self.info_container.isVisible(): self.info_container.hide()
        target = self.lbl_small if self.swapped_video else self.lbl_big
        try:
            img = QImage.fromData(data)
            if not img.isNull():
                target.setPixmap(
                    QPixmap.fromImage(img).scaled(target.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                                  Qt.TransformationMode.SmoothTransformation))
        except:
            pass

    def upd_local(self, img):
        target = self.lbl_big if self.swapped_video else self.lbl_small
        if img.isNull():
            target.clear()
            if target == self.lbl_small: target.hide()
        else:
            if target == self.lbl_small and not target.isVisible():
                target.show()
            target.setPixmap(QPixmap.fromImage(img).scaled(target.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                                           Qt.TransformationMode.SmoothTransformation))

    def toggle_mute(self):
        btn = self.btn_mute.real_btn
        is_on = btn.isChecked()
        self.manager.set_mute(not is_on)

        if is_on:
            if hasattr(qta, 'icon'): btn.setIcon(qta.icon('fa5s.microphone', color='white'))
            btn.setStyleSheet(f"background-color: rgba(255,255,255,0.2); {self.btn_style_base}")
        else:
            if hasattr(qta, 'icon'): btn.setIcon(qta.icon('fa5s.microphone-slash', color='white'))
            btn.setStyleSheet(f"background-color: #FF4D4F; {self.btn_style_base}")

    def toggle_video(self):
        btn = self.btn_video.real_btn
        is_on = btn.isChecked()
        if is_on:
            self.manager.start_video()
            self.lbl_small.show()
            if hasattr(qta, 'icon'): btn.setIcon(qta.icon('fa5s.video', color='white'))
            btn.setStyleSheet(f"background-color: rgba(255,255,255,0.2); {self.btn_style_base}")
        else:
            self.manager.stop_video()
            if hasattr(qta, 'icon'): btn.setIcon(qta.icon('fa5s.video-slash', color='white'))
            btn.setStyleSheet(f"background-color: #FF4D4F; {self.btn_style_base}")

    def on_conn(self):
        self.lbl_status.setText("00:00")
        self.set_state(incoming=False)
        self.call_start_time = datetime.datetime.now().strftime("%H:%M")
        self.timer.start(1000)

        self.btn_mute.real_btn.setChecked(True)
        self.toggle_mute()

        if self.is_video_mode:
            self.btn_video.real_btn.setChecked(True)
            self.toggle_video()
        else:
            self.btn_video.real_btn.setChecked(False)

    def on_accept(self):
        self.manager.accept_call()
        self.on_conn()

    def on_reject(self):
        self.save_log("拒接")
        self.manager.reject_call()
        self.close_with_toast("已拒绝通话")

    def on_hangup(self):
        self.save_log("挂断")
        self.timer.stop()
        self.manager.stop_video()
        self.manager.hangup_call()
        self.close_with_toast("通话结束")

    def on_rej(self):
        self.save_log("被拒")
        self.close_with_toast("对方已拒绝")

    def on_end(self):
        self.save_log("结束")
        self.close_with_toast("对方已挂断")

    def close_with_toast(self, msg):
        parent = self.parent()
        if parent: Toast(parent, msg)
        self.close()

    def save_log(self, status):
        m, sec = divmod(self.call_seconds, 60)
        direction = "呼入" if self.is_incoming else "呼出"

        log_entry = {
            "name": self.peer_name,
            "direction": direction,
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "duration": f"{m:02d}:{sec:02d}",
            "status": status,
            "type": "视频" if self.is_video_mode else "语音"
        }
        self.sig_save_log.emit(log_entry)

    def closeEvent(self, e):
        self.timer.stop()
        self.manager.stop_video()

        try:
            self.manager.sig_call_accepted.disconnect(self.on_conn)
            self.manager.sig_call_rejected.disconnect(self.on_rej)
            self.manager.sig_call_ended.disconnect(self.on_end)
            self.manager.sig_peer_ringing.disconnect(self.on_peer_ringing)
            self.manager.sig_remote_video.disconnect(self.upd_remote)
            self.manager.sig_local_video.disconnect(self.upd_local)
            self.manager.sig_video_stopped.disconnect(self.on_remote_video_stop)
        except:
            pass

        super().closeEvent(e)


# ==============================================================================
# 4. 通讯录主窗口
# ==============================================================================
class ContactWindow(QWidget):
    def __init__(self, manager):
        super().__init__()
        self.manager = manager
        self.contacts = {}
        self.history = []
        self.chat_wins = {}
        self.init_ui()
        self.load_data()

    def init_ui(self):
        self.setWindowTitle("即时通讯")
        self.resize(380, 600)
        self.setStyleSheet("""
            QWidget { background-color: #F5F7FA; color: #333; }
            QTabWidget::pane { border: 1px solid #DDD; background: white; }
            QListWidget { border: none; background: white; font-size: 15px; }
            QListWidget::item { padding: 15px; border-bottom: 1px solid #F0F0F0; color: #333; }
            QListWidget::item:selected { background-color: #E3F2FD; color: #1565C0; }
        """)
        l = QVBoxLayout(self)
        self.tabs = QTabWidget()
        l.addWidget(self.tabs)

        t1 = QWidget()
        v1 = QVBoxLayout(t1)
        h_tool = QHBoxLayout()
        b_add = QPushButton("+联系人")
        b_add.clicked.connect(self.add_c)
        b_ip = QPushButton("🌐 IP直拨")
        b_ip.clicked.connect(self.ip_dial)
        b_add.setStyleSheet("background:#3498DB; color:white; border-radius:4px; padding:6px;")
        b_ip.setStyleSheet("background:#2ECC71; color:white; border-radius:4px; padding:6px;")
        h_tool.addWidget(b_add)
        h_tool.addWidget(b_ip)
        v1.addLayout(h_tool)
        self.lst_c = QListWidget()
        self.lst_c.itemClicked.connect(self.on_click_c)
        v1.addWidget(self.lst_c)
        self.tabs.addTab(t1, "联系人")

        t2 = QWidget()
        v2 = QVBoxLayout(t2)
        b_clr = QPushButton("清空记录")
        b_clr.clicked.connect(self.clr_h)
        v2.addWidget(b_clr)
        self.lst_h = QListWidget()
        v2.addWidget(self.lst_h)
        self.tabs.addTab(t2, "最近通话")

    def load_data(self):
        try:
            if os.path.exists("contacts.json"):
                with open("contacts.json", 'r', encoding='utf-8') as f: self.contacts = json.load(f)
            if os.path.exists("call_history.json"):
                with open("call_history.json", 'r', encoding='utf-8') as f: self.history = json.load(f)
        except:
            pass
        self.ref_c()
        self.ref_h()

    def ref_c(self):
        self.lst_c.clear()
        for n, i in self.contacts.items():
            it = QListWidgetItem(f"{n}\n{i}")
            it.setData(Qt.UserRole, i)
            it.setData(Qt.UserRole + 1, n)
            if hasattr(qta, 'icon'): it.setIcon(qta.icon('fa5s.user-circle', color='#1565C0'))
            self.lst_c.addItem(it)

    def ref_h(self):
        self.lst_h.clear()
        for h in reversed(self.history):
            direction = h.get('direction', '未知')
            time_str = h.get('time', '未知时间')
            duration = h.get('duration', '00:00')

            display_text = f"[{direction}] {h['name']} ({h['type']})\n{time_str} | 时长:{duration} | {h['status']}"

            it = QListWidgetItem(display_text)

            c = "#FF4D4F" if "拒" in h['status'] or "挂" in h['status'] else "#2ECC71"
            if hasattr(qta, 'icon'): it.setIcon(qta.icon('fa5s.history', color=c))
            self.lst_h.addItem(it)

    def on_click_c(self, it):
        n = it.data(Qt.UserRole + 1)
        i = it.data(Qt.UserRole)
        dlg = ActionSelectionDialog(self, n, i)
        if dlg.exec(): self.do_action(dlg.result_action, n, i)

    def ip_dial(self):
        dlg = IpDialDialog(self)
        if dlg.exec(): self.do_action(dlg.act, f"IP用户({dlg.target_ip})", dlg.target_ip)

    def do_action(self, act, name, ip):
        if act == "chat":
            w = ChatWindow(self.manager, name, ip)
            w.show()
            self.chat_wins[ip] = w
        elif act == "voice":
            self.launch(name, ip, False)
        elif act == "video":
            self.launch(name, ip, True)
        elif act == "edit":
            self.edit_c(name, ip)
        elif act == "delete":
            self.del_c(name)

    def launch(self, n, i, v):
        try:
            win = CallWindow(self.manager, n, i, False, v)
            win.sig_save_log.connect(self.add_history)
            win.setParent(self)
            # [核心修改] 允许最大化
            win.setWindowFlags(Qt.Window)
            win.exec()
        except Exception as e:
            QMessageBox.critical(self, "错误", str(e))

    def add_history(self, log):
        self.history.append(log)
        with open("call_history.json", 'w', encoding='utf-8') as f: json.dump(self.history[-50:], f, indent=4)
        self.ref_h()

    def add_c(self):
        d = ContactInputDialog(self)
        if d.exec():
            n, i = d.get_data()
            if n and i: self.contacts[n] = i; self.save_c(); self.ref_c()

    def edit_c(self, on, oi):
        d = ContactInputDialog(self, on, oi)
        if d.exec():
            n, i = d.get_data()
            if n and i:
                if n != on: del self.contacts[on]
                self.contacts[n] = i;
                self.save_c();
                self.ref_c()

    def del_c(self, n):
        if QMessageBox.Yes == QMessageBox.question(self, "删", f"确认删除 {n}?", QMessageBox.Yes | QMessageBox.No):
            del self.contacts[n];
            self.save_c();
            self.ref_c()

    def clr_h(self):
        self.history = [];
        self.save_all();
        self.ref_h()

    def save_c(self):
        with open("contacts.json", 'w', encoding='utf-8') as f: json.dump(self.contacts, f, indent=4)

    def save_all(self):
        self.save_c();
        with open("call_history.json", 'w', encoding='utf-8') as f: json.dump(self.history, f, indent=4)

    def get_name(self, ip):
        for n, i in self.contacts.items():
            if i == ip: return n
        return f"用户 {ip}"