#1.在通话时关闭麦克风和摄像头应该采用斜杠的方式，这样更加明显2.还是出现对方可看见双方图像，我只能看到我方图像的问题，这会不会与防火墙和Python版本不同有关
import sys
import re
import datetime
import os
import configparser
import json
import socket
import binascii
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QFrame, QLabel, QLineEdit, QPushButton, QTextEdit,
    QMessageBox, QGraphicsDropShadowEffect, QSizePolicy, QToolButton
)
from PySide6.QtGui import QFont, QColor, QCursor, QIcon
from PySide6.QtCore import Qt, Slot as pyqtSlot, Signal as pyqtSignal, QThread, QObject, QSize, QThreadPool, QRunnable, \
    QTimer, QPoint

# main_UI.py

def get_resource_path(relative_path):
    """ 获取资源绝对路径，适配 PyInstaller 打包后的临时目录 """
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# 依赖检测
try:
    import qtawesome as qta; HAS_ICON = True
except ImportError:
    HAS_ICON = False; print("⚠️ 未安装 qtawesome")
try:
    from vosk import Model, KaldiRecognizer; import pyaudio; HAS_VOICE = True
except ImportError:
    HAS_VOICE = False; print("⚠️ 未安装 vosk/pyaudio")

# 模块导入
try:
    import G_auto; import knife_switch; import relay_control; import remote_volume
except ImportError as e:
    print(f"❌ 硬件模块缺失: {e}")
# 定义一个全局变量存错误信息
CALL_ERROR_MSG = ""
try:
    import call_core; import call_ui; HAS_CALL = True
except Exception as e:
    import traceback
    HAS_CALL = False
    # 捕获完整的错误堆栈，这样我们知道缺了哪个DLL或文件
    CALL_ERROR_MSG = traceback.format_exc()
    print(f"❌ 通话模块缺失: {e}")

HAS_GESTURE = False  # 手势已移除


class StyleConfig:
    LIGHT_BG_COLOR = "#F4F6F9";
    LIGHT_CARD_BG = "#FFFFFF";
    LIGHT_TEXT_MAIN = "#2C3E50";
    LIGHT_TEXT_SUB = "#7F8C8D";
    LIGHT_BTN_BLUE = "#3498DB";
    LIGHT_LOG_BG = "#E8ECEF"
    DARK_BG_COLOR = "#2C3E50";
    DARK_CARD_BG = "#34495E";
    DARK_TEXT_MAIN = "#ECF0F1";
    DARK_TEXT_SUB = "#BDC3C7";
    DARK_BTN_BLUE = "#3498DB";
    DARK_LOG_BG = "#3D566E"
    COLOR_ON = "#2ECC71";
    COLOR_OFF = "#E74C3C";
    COLOR_UNKNOWN = "#95A5A6"

    def __init__(self, theme='light'):
        self.current_theme = theme; self.update_colors()

    def update_colors(self):
        if self.current_theme == 'dark':
            self.BG_COLOR = self.DARK_BG_COLOR;
            self.CARD_BG = self.DARK_CARD_BG
            self.TEXT_MAIN = self.DARK_TEXT_MAIN;
            self.TEXT_SUB = self.DARK_TEXT_SUB
            self.BTN_BLUE = self.DARK_BTN_BLUE;
            self.LOG_BG = self.DARK_LOG_BG
        else:
            self.BG_COLOR = self.LIGHT_BG_COLOR;
            self.CARD_BG = self.LIGHT_CARD_BG
            self.TEXT_MAIN = self.LIGHT_TEXT_MAIN;
            self.TEXT_SUB = self.LIGHT_TEXT_SUB
            self.BTN_BLUE = self.LIGHT_BTN_BLUE;
            self.LOG_BG = self.LIGHT_LOG_BG

    def set_theme(self, theme):
        self.current_theme = theme; self.update_colors()

    def get_sheet(self):
        return f"""
            QMainWindow {{ background-color: {self.BG_COLOR}; }}
            QLabel {{ color: {self.TEXT_MAIN}; font-family: "Microsoft YaHei UI", sans-serif; }}
            QLineEdit {{ border: 1px solid #E0E0E0; border-radius: 8px; padding: 8px; background: {self.CARD_BG}; font-size: 14px; color: {self.TEXT_MAIN}; }}
            QLineEdit:focus {{ border: 2px solid {self.BTN_BLUE}; }}
            QTextEdit {{ border: none; border-radius: 12px; background: {self.LOG_BG}; font-family: "Consolas", "Microsoft YaHei"; font-size: 13px; color: {self.TEXT_MAIN}; padding: 10px; }}
        """


# --- 线程 ---
class Worker(QThread):
    log = pyqtSignal(str);
    status = pyqtSignal(str)

    def __init__(self, func, ip, silent=False):
        super().__init__(); self.func = func; self.ip = ip; self.silent = silent

    def run(self):
        try:
            def cb(msg):
                if not self.silent or "❌" in str(msg): self.log.emit(str(msg).strip())

            result = self.func(self.ip, cb)
            if result is True:
                self.status.emit("ON")
            elif result is False:
                self.status.emit("OFF")
        except Exception as e:
            self.log.emit(f"❌ 异常: {e}")


class StatusWorker(QThread):
    k_status = pyqtSignal(bool);
    l_status = pyqtSignal(bool);
    log = pyqtSignal(str)

    def __init__(self, host, port=1030, silent=False):
        super().__init__(); self.host = host; self.port = port; self.silent = silent

    def run(self):
        s = None
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM);
            s.settimeout(1.5);
            s.connect((self.host, self.port))
            s.sendall(binascii.a2b_hex("1101000000043F59"));
            r = s.recv(1024)
            if "1101010AD54F" in binascii.b2a_hex(r).decode().upper():
                self.k_status.emit(True)
            elif "11010108548E" in binascii.b2a_hex(r).decode().upper():
                self.k_status.emit(False)
            s.sendall(binascii.a2b_hex("12030000000186A9"));
            r = s.recv(1024)
            if "1203020001FC47" in binascii.b2a_hex(r).decode().upper():
                self.l_status.emit(True)
            elif "12030200003D87" in binascii.b2a_hex(r).decode().upper():
                self.l_status.emit(False)
        except:
            pass
        finally:
            if s: s.close()


class VoiceThread(QThread):
    text_received = pyqtSignal(str);
    error = pyqtSignal(str)

    def __init__(self):
        super().__init__(); self.running = False

    def run(self):
        model_path = get_resource_path("model")
        if not HAS_VOICE: self.error.emit("语音库缺失"); return
        try:
            model = Model(model_path);
            p = pyaudio.PyAudio()
            stream = p.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=8000)
            stream.start_stream();
            rec = KaldiRecognizer(model, 16000);
            self.running = True
            while self.running:
                data = stream.read(4000, exception_on_overflow=False)
                if len(data) == 0: break
                if rec.AcceptWaveform(data):
                    res = json.loads(rec.Result());
                    txt = res.get("text", "").replace(" ", "")
                    if txt: self.text_received.emit(txt)
            stream.stop_stream();
            stream.close();
            p.terminate()
        except Exception as e:
            self.error.emit(str(e))

    def stop(self):
        self.running = False


# --- UI组件 ---
class ToggleSwitch(QPushButton):
    toggled_signal = pyqtSignal(bool)

    def __init__(self):
        super().__init__();
        self.is_on = None;
        self.setCursor(Qt.CursorShape.PointingHandCursor);
        self.setFixedSize(55, 30)
        self.clicked.connect(lambda: self.toggled_signal.emit(not self.is_on))

    def set_status(self, on):
        if self.is_on != on: self.is_on = on; self.update_ui()

    def update_ui(self):
        c = StyleConfig.COLOR_ON if self.is_on else (
            StyleConfig.COLOR_OFF if self.is_on is False else StyleConfig.COLOR_UNKNOWN)
        i = "fa5s.toggle-on" if self.is_on else "fa5s.toggle-off"
        if HAS_ICON: self.setIcon(qta.icon(i, color=c)); self.setIconSize(QSize(45, 45))
        self.setStyleSheet("border: none; background: transparent;")


class DeviceCard(QFrame):
    def __init__(self, title, icon, cb, style):
        super().__init__();
        self.icon_name = icon;
        self.style = style;
        self.setGraphicsEffect(self._shadow());
        l = QVBoxLayout(self);
        l.setContentsMargins(5, 15, 5, 15)
        self.lbl_icon = QLabel();
        self.lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter);
        self.update_icon(None);
        l.addWidget(self.lbl_icon)
        lbl_t = QLabel(title);
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter);
        lbl_t.setFont(QFont("Microsoft YaHei UI", 11, QFont.Weight.Bold));
        l.addWidget(lbl_t)
        l.addSpacing(5);
        h = QHBoxLayout();
        h.addStretch()
        lbl_off = QLabel("OFF");
        lbl_off.setStyleSheet(f"color:{style.TEXT_SUB}; font-weight:bold; font-size:10px;");
        h.addWidget(lbl_off);
        h.addSpacing(3)
        self.sw = ToggleSwitch();
        self.sw.toggled_signal.connect(cb);
        self.sw.toggled_signal.connect(self.update_icon);
        h.addWidget(self.sw);
        h.addSpacing(3)
        lbl_on = QLabel("ON");
        lbl_on.setStyleSheet(f"color:{style.TEXT_SUB}; font-weight:bold; font-size:10px;");
        h.addWidget(lbl_on);
        h.addStretch();
        l.addLayout(h)
        self.update_style()

    def _shadow(self): s = QGraphicsDropShadowEffect(); s.setBlurRadius(15); s.setColor(
        QColor(0, 0, 0, 20)); s.setOffset(0, 4); return s

    def update_style(self): self.setStyleSheet(
        f"DeviceCard {{ background-color: {self.style.CARD_BG}; border-radius: 16px; }}"); self.update_icon(
        self.sw.is_on)

    def update_icon(self, on):
        c = StyleConfig.COLOR_ON if on else (StyleConfig.COLOR_OFF if on is False else StyleConfig.COLOR_UNKNOWN)
        if HAS_ICON: self.lbl_icon.setPixmap(qta.icon(self.icon_name, color=c).pixmap(48, 48))

    def set_state(self, on): self.sw.set_status(on); self.update_icon(on)


class VolumeCard(QFrame):
    def __init__(self, cb, style):
        super().__init__();
        self.style = style
        # 修复：使用 (0, 4) 而不是 QSize
        s = QGraphicsDropShadowEffect();
        s.setBlurRadius(15);
        s.setColor(QColor(0, 0, 0, 20));
        s.setOffset(0, 4);
        self.setGraphicsEffect(s)

        l = QHBoxLayout(self);
        l.setContentsMargins(15, 10, 15, 10)
        lbl = QLabel("音量控制");
        lbl.setFont(QFont("Microsoft YaHei UI", 11, QFont.Weight.Bold));
        l.addWidget(lbl);
        l.addStretch()

        def mk_btn(i, c, f):
            b = QToolButton();
            b.setFixedSize(40, 40);
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if HAS_ICON: b.setIcon(qta.icon(i, color=c)); b.setIconSize(QSize(20, 20))
            b.setStyleSheet(
                f"QToolButton {{ background-color: {style.CARD_BG}; border: 2px solid {c}; border-radius: 20px; }} QToolButton:pressed {{ background-color: {c}; border: none; }}")
            b.clicked.connect(lambda: cb(f, "音量调节"));
            return b

        l.addWidget(mk_btn('fa5s.minus', '#9B59B6', remote_volume.volume_down));
        l.addSpacing(10)
        l.addWidget(mk_btn('fa5s.volume-mute', '#E74C3C', remote_volume.volume_mute));
        l.addSpacing(10)
        l.addWidget(mk_btn('fa5s.plus', '#9B59B6', remote_volume.volume_up))
        self.update_style()

    def update_style(self): self.setStyleSheet(f"background-color: {self.style.CARD_BG}; border-radius: 16px;")


# --- 主窗口 ---
class MainWindow(QMainWindow):
    CONFIG_FILE = "device_config.ini"

    def __init__(self):
        super().__init__()
        self.style_config = StyleConfig(theme='light')
        self.active_workers = set();
        self.is_5g_running = False;
        self.is_first_run = True;
        self.is_busy_light = False;
        self.is_busy_knife = False

        self.voice_thread = VoiceThread()
        self.voice_thread.text_received.connect(self.handle_voice)
        self.voice_thread.error.connect(lambda e: self.add_log(f"🎤 错误: {e}"))

        if HAS_CALL:
            self.call_manager = call_core.CallManager()
            self.call_manager.sig_incoming_call.connect(self.on_incoming_call)
            self.contact_window = call_ui.ContactWindow(self.call_manager)
        else:
            self.call_manager = None; self.contact_window = None

        self.poll_timer = QTimer(self);
        self.poll_timer.timeout.connect(self.auto_query)
        self.init_ui();
        self.load_config();
        self.add_log("✅ 系统就绪")
        self.poll_timer.start(5000);
        QTimer.singleShot(500, self.auto_query)

    def init_ui(self):
        self.setWindowTitle("智能中控");
        self.resize(400, 850);
        self.setStyleSheet(self.style_config.get_sheet())
        center = QWidget();
        self.setCentralWidget(center);
        main_layout = QVBoxLayout(center);
        main_layout.setContentsMargins(20, 30, 20, 30);
        main_layout.setSpacing(15)
        self.setup_header(main_layout);
        self.create_5g_btn(main_layout)

        btn_contact = QPushButton("💬 即时通讯系统")
        btn_contact.setFixedHeight(60);
        btn_contact.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_contact.setStyleSheet(
            "QPushButton { background-color: #3498DB; color: white; font-size: 16px; font-weight: bold; border-radius: 12px; } QPushButton:hover { background-color: #2980B9; }")
        btn_contact.clicked.connect(self.open_contact_window)
        box = QFrame();
        l = QVBoxLayout(box);
        l.setContentsMargins(0, 0, 0, 0);
        l.addWidget(btn_contact)
        # 修复：使用 (0, 4)
        s = QGraphicsDropShadowEffect();
        s.setBlurRadius(15);
        s.setColor(QColor(52, 152, 219, 80));
        s.setOffset(0, 4);
        box.setGraphicsEffect(s)
        main_layout.addWidget(box)

        h_dev = QHBoxLayout();
        h_dev.setSpacing(10)
        self.card_light = DeviceCard("灯光照明", "fa5s.lightbulb", self.toggle_light, self.style_config)
        self.card_knife = DeviceCard("总闸控制", "fa5s.bolt", self.toggle_knife, self.style_config)
        h_dev.addWidget(self.card_light);
        h_dev.addWidget(self.card_knife);
        main_layout.addLayout(h_dev)

        self.card_vol = VolumeCard(self.start_task, self.style_config);
        self.card_vol.setFixedHeight(70);
        main_layout.addWidget(self.card_vol)
        self.log_box = QTextEdit();
        self.log_box.setPlaceholderText("系统日志...");
        self.log_box.setMinimumHeight(200);
        main_layout.addWidget(self.log_box, stretch=1)
        self.theme_btn = QPushButton("🌙 切换深色主题");
        self.theme_btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.style_config.BTN_BLUE}; color: white; border-radius: 10px; padding: 8px; }}")
        self.theme_btn.clicked.connect(self.toggle_theme);
        main_layout.addWidget(self.theme_btn)

    def setup_header(self, layout):
        frame = QFrame();
        frame.setStyleSheet(f"background-color: {self.style_config.CARD_BG}; border-radius: 12px;")
        vl = QVBoxLayout(frame);
        r1 = QHBoxLayout();
        r1.addWidget(QLabel("IP地址:"));
        self.input_ip = QLineEdit();
        self.input_ip.setPlaceholderText("硬件IP");
        r1.addWidget(self.input_ip)
        r2 = QHBoxLayout();
        r2.addWidget(QLabel("端口:"));
        self.input_com = QLineEdit("8");
        self.input_com.setFixedWidth(40);
        r2.addWidget(self.input_com);
        r2.addStretch()

        self.btn_mic = QToolButton();
        self.btn_mic.setFixedSize(36, 36);
        self.btn_mic.clicked.connect(self.toggle_voice)
        self.btn_mic.setStyleSheet(
            f"border:1px solid #DDD; border-radius:18px; background:{self.style_config.CARD_BG};")
        if HAS_ICON: self.btn_mic.setIcon(qta.icon('fa5s.microphone', color='#999'))
        r2.addWidget(self.btn_mic)

        btn_save = QPushButton("保存");
        btn_save.setFixedSize(50, 36);
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor);
        btn_save.setStyleSheet(f"background-color:{self.style_config.BTN_BLUE}; color:white; border-radius:6px;");
        btn_save.clicked.connect(self.save_config);
        r2.addWidget(btn_save)
        vl.addLayout(r1);
        vl.addLayout(r2);
        layout.addWidget(frame)

    def create_5g_btn(self, layout):
        btn = QPushButton(" 5G 网络接入");
        btn.setFixedHeight(45);
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if HAS_ICON: btn.setIcon(qta.icon('fa5s.rocket', color='white'))
        btn.setStyleSheet(
            "background-color: #FF9800; color: white; border-radius: 10px; font-weight: bold; font-size: 14px;")
        btn.clicked.connect(self.start_5g)
        box = QFrame();
        l = QVBoxLayout(box);
        l.setContentsMargins(0, 0, 0, 0);
        l.addWidget(btn)
        # 修复：使用 (0, 3)
        s = QGraphicsDropShadowEffect();
        s.setBlurRadius(10);
        s.setColor(QColor(255, 152, 0, 100));
        s.setOffset(0, 3);
        box.setGraphicsEffect(s)
        layout.addWidget(box)

    def open_contact_window(self):
        if HAS_CALL and self.contact_window:
            self.contact_window.show(); self.contact_window.raise_()
        else:
            # 弹窗显示具体的错误信息
            QMessageBox.warning(self, "通讯模块加载失败", f"无法加载通讯模块，原因如下：\n\n{CALL_ERROR_MSG}")

    def on_incoming_call(self, ip, type):
        if self.contact_window:
            name = self.contact_window.get_name(ip)
            is_video = (type == "video")
            call_win = call_ui.CallWindow(self.call_manager, name, ip, is_incoming=True, auto_video=is_video)
            call_win.sig_save_log.connect(self.contact_window.add_history)
            call_win.exec()

    def toggle_theme(self):
        self.style_config.set_theme('dark' if self.style_config.current_theme != 'dark' else 'light')
        self.setStyleSheet(self.style_config.get_sheet());
        self.update_all_styles()
        self.theme_btn.setText("☀️ 切换浅色主题" if self.style_config.current_theme == 'dark' else "🌙 切换深色主题")

    def update_all_styles(self):
        for frame in self.centralWidget().findChildren(QFrame):
            if not isinstance(frame, (DeviceCard, VolumeCard)): frame.setStyleSheet(
                f"background-color: {self.style_config.CARD_BG}; border-radius: 12px;")
        self.card_light.update_style();
        self.card_knife.update_style();
        self.card_vol.update_style()
        self.btn_mic.setStyleSheet(
            f"border:1px solid #DDD; border-radius:18px; background:{self.style_config.CARD_BG};")

    def load_config(self):
        cfg = configparser.ConfigParser()
        if os.path.exists(self.CONFIG_FILE):
            cfg.read(self.CONFIG_FILE, encoding='utf-8')
            self.input_ip.setText(cfg.get("SETTINGS", "ip", fallback=""));
            self.input_com.setText(
                re.search(r'\d+', cfg.get("SETTINGS", "com", fallback="COM8")).group() if re.search(r'\d+',
                                                                                                    cfg.get("SETTINGS",
                                                                                                            "com",
                                                                                                            fallback="COM8")) else "8")

    def save_config(self):
        ip = self.input_ip.text().strip();
        com = self.input_com.text().strip()
        if not re.match(r'^((25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(25[0-5]|2[0-4]\d|[01]?\d\d?)$',
                        ip): return QMessageBox.warning(self, "错误", "IP格式无效")
        cfg = configparser.ConfigParser();
        cfg["SETTINGS"] = {"ip": ip, "com": f"COM{com}"}
        with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f: cfg.write(f)
        self.add_log("配置已保存")

    def _start_worker(self, worker):
        self.active_workers.add(worker);
        worker.finished.connect(lambda: self.active_workers.discard(worker));
        worker.start()

    def auto_query(self):
        ip = self.input_ip.text().strip();
        if not ip: return
        w = StatusWorker(ip, silent=not self.is_first_run)
        w.log.connect(self.add_log);
        w.k_status.connect(lambda s: self.card_knife.set_state(s) if not self.is_busy_knife else None)
        w.l_status.connect(lambda s: self.card_light.set_state(s) if not self.is_busy_light else None)
        if self.is_first_run: w.finished.connect(lambda: setattr(self, 'is_first_run', False))
        self._start_worker(w)

    def start_task(self, func, name, cb=None, silent=False):
        ip = self.input_ip.text().strip()
        if not ip: return QMessageBox.warning(self, "错误", "IP未设置")
        if not silent: self.add_log(f"-> {name}")

        w = Worker(func, ip, silent=silent)
        w.log.connect(self.add_log)

        # 注意：因为你的底层脚本可能不返回True/False，这个cb可能不会触发
        # 但我们保留它以防万一
        if cb: w.status.connect(lambda s: cb(s == "ON"))

        self._start_worker(w)
        return w  # <--- 【关键】返回 worker 对象

    def toggle_light(self, on):
        self.is_busy_light = True
        self.card_light.set_state(on)  # 乐观更新：先让开关动起来

        # 定义回调：用于接收 Worker 发出的明确状态（如果有）
        def on_status_received(s):
            self.card_light.set_state(s)

        # 启动任务并获取 worker 对象
        w = self.start_task(
            relay_control.relay_open if on else relay_control.relay_close,
            "开灯" if on else "关灯",
            cb=on_status_received
        )

        # 【核心修复】无论任务成功、失败还是无返回值，
        # 只要线程结束，就强制解除“忙碌锁定”，恢复自动查询更新
        if w: w.finished.connect(lambda: setattr(self, 'is_busy_light', False))

    def toggle_knife(self, on):
        self.is_busy_knife = True
        self.card_knife.set_state(on)

        def on_status_received(s):
            self.card_knife.set_state(s)

        w = self.start_task(
            knife_switch.close_knife if on else knife_switch.open_knife,
            "合闸" if on else "分闸",
            cb=on_status_received
        )

        # 【核心修复】解除忙碌锁定
        if w: w.finished.connect(lambda: setattr(self, 'is_busy_knife', False))

    def start_5g(self):
        self.is_5g_running = True;
        self.add_log(f"-> 5G配置(COM{self.input_com.text()})")
        w = Worker(G_auto.setup_5g_modem, f"COM{self.input_com.text()}");
        w.log.connect(self.add_log)
        w.finished.connect(lambda: setattr(self, 'is_5g_running', False));
        self._start_worker(w)

    def toggle_voice(self):
        if not self.voice_thread.running:
            if not os.path.exists("model"): return QMessageBox.warning(self, "错误", "model缺失")
            self.voice_thread.start();
            self.add_log("🎤 语音开启")
            if HAS_ICON: self.btn_mic.setIcon(
                qta.icon('fa5s.microphone', color=StyleConfig.COLOR_OFF)); self.btn_mic.setStyleSheet(
                f"border:1px solid {StyleConfig.COLOR_OFF}; border-radius:18px; background:#FFF0F0;")
        else:
            self.voice_thread.stop();
            self.voice_thread.wait();
            self.add_log("🎤 语音关闭")
            if HAS_ICON: self.btn_mic.setIcon(qta.icon('fa5s.microphone', color='#999')); self.btn_mic.setStyleSheet(
                f"border:1px solid #DDD; border-radius:18px; background:{self.style_config.CARD_BG};")

    def handle_voice(self, text):
        self.add_log(f"🎤 收到: {text}");
        matched = False
        if "开灯" in text:
            self.toggle_light(True); matched = True
        elif "关灯" in text:
            self.toggle_light(False); matched = True
        elif "打开电源" in text:
            self.toggle_knife(True); matched = True
        elif "关闭电源" in text:
            self.toggle_knife(False); matched = True
        elif "音量" in text:
            if "大" in text:
                self.start_task(remote_volume.volume_up, "音量+"); matched = True
            elif "小" in text:
                self.start_task(remote_volume.volume_down, "音量-"); matched = True
        elif "静音" in text:
            self.start_task(remote_volume.volume_mute, "静音"); matched = True

        if not matched:
            self.add_log("⚠️ 未识别指令，可用指令:")
            self.add_log("  💡 开灯 / 关灯")
            self.add_log("  ⚡ 打开电源/ 关闭电源")
            self.add_log("  🔊 音量大 / 音量小 / 静音")

    def add_log(self, text):
        t = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_box.append(f"<span style='color:{self.style_config.TEXT_SUB}'>[{t}]</span> {text}")
        self.log_box.moveCursor(self.log_box.textCursor().MoveOperation.End)


if __name__ == "__main__":
    try:
        app = QApplication(sys.argv); window = MainWindow(); window.show(); sys.exit(app.exec())
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")