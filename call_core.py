import socket
import threading
import pyaudio
import struct
import time
import cv2
import numpy as np
from PySide6.QtCore import QObject, Signal as pyqtSignal
from PySide6.QtGui import QImage

# --- 协议定义 ---
CMD_INVITE_AUDIO = 0x01
CMD_RINGING = 0x02
CMD_ACCEPT = 0x03
CMD_REJECT = 0x04
CMD_BYE = 0x05
CMD_AUDIO = 0x06
CMD_VIDEO = 0x07
CMD_TEXT = 0x08
CMD_INVITE_VIDEO = 0x09
CMD_VIDEO_STOP = 0x0A

# --- 配置参数 ---
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
PORT_CMD = 12345
PORT_VIDEO = 12346


class CallManager(QObject):
    sig_incoming_call = pyqtSignal(str, str)
    sig_call_accepted = pyqtSignal()
    sig_call_rejected = pyqtSignal()
    sig_call_ended = pyqtSignal()
    sig_peer_ringing = pyqtSignal()
    sig_error = pyqtSignal(str)
    sig_remote_video = pyqtSignal(bytes)
    sig_local_video = pyqtSignal(QImage)
    sig_text_received = pyqtSignal(str, str)
    sig_video_stopped = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.audio = pyaudio.PyAudio()

        self.sock_cmd = None
        self.sock_video = None
        self.current_peer_ip = None

        self.is_in_call = False
        self.is_running = True
        self.is_video_active = False
        self.is_muted = False

        # 线程安全锁，防止 cleanup 重入
        self.cleanup_lock = threading.Lock()
        self.msg_queue = {}

        # 视频线程ID
        self.video_thread_id = 0

        # 启动监听线程
        threading.Thread(target=self._listen_cmd_loop, daemon=True).start()
        threading.Thread(target=self._listen_video_loop, daemon=True).start()

    # ==========================
    # 网络监听部分
    # ==========================
    def _listen_cmd_loop(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(('0.0.0.0', PORT_CMD))
            s.listen(5)
            while self.is_running:
                conn, addr = s.accept()
                ip = addr[0]
                if self.is_in_call and self.current_peer_ip != ip:
                    # 占线中，拒接
                    self._send_packet(conn, CMD_REJECT)
                    conn.close()
                else:
                    self.sock_cmd = conn
                    self.current_peer_ip = ip
                    self.is_in_call = True
                    self._flush_queue(ip)
                    threading.Thread(target=self._recv_cmd_loop, args=(conn, ip), daemon=True).start()
        except Exception as e:
            self.sig_error.emit(f"CMD监听失败: {e}")

    def _listen_video_loop(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(('0.0.0.0', PORT_VIDEO))
            s.listen(5)
            while self.is_running:
                conn, addr = s.accept()
                if self.is_in_call:
                    # 允许连接，覆盖旧连接
                    conn.settimeout(None)
                    if self.sock_video:
                        try:
                            self.sock_video.close()
                        except:
                            pass
                    self.sock_video = conn
                    threading.Thread(target=self._recv_video_loop, args=(conn,), daemon=True).start()
                else:
                    conn.close()
        except:
            pass

    # ==========================
    # 呼叫控制逻辑
    # ==========================
    def dial(self, target_ip):
        if self.is_in_call and self.current_peer_ip == target_ip: return
        threading.Thread(target=self._dial_thread, args=(target_ip,), daemon=True).start()

    def _dial_thread(self, target_ip):
        try:
            s1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s1.settimeout(3.0)
            s1.connect((target_ip, PORT_CMD))
            s1.settimeout(None)

            self.sock_cmd = s1
            self.current_peer_ip = target_ip
            self.is_in_call = True

            threading.Thread(target=self._connect_video, args=(target_ip,), daemon=True).start()
            self._flush_queue(target_ip)
            self._recv_cmd_loop(s1, target_ip)
        except Exception as e:
            print(f"Dial error: {e}")
            self.is_in_call = False
            self.sock_cmd = None

    def _connect_video(self, ip):
        for _ in range(3):
            try:
                if not self.is_in_call: break
                s2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s2.settimeout(3.0)
                s2.connect((ip, PORT_VIDEO))
                s2.settimeout(None)
                self.sock_video = s2
                self._recv_video_loop(s2)
                break
            except:
                time.sleep(1)

    # --- [关键修复] 补回 send_invite 方法 ---
    def send_invite(self, is_video=False):
        cmd = CMD_INVITE_VIDEO if is_video else CMD_INVITE_AUDIO
        self._send_packet(self.sock_cmd, cmd)

    def send_text(self, ip, text):
        if ip not in self.msg_queue: self.msg_queue[ip] = []
        self.msg_queue[ip].append(text)
        if self.sock_cmd and self.current_peer_ip == ip:
            self._flush_queue(ip)
        else:
            self.dial(ip)

    # ==========================
    # 核心交互逻辑
    # ==========================
    def accept_call(self):
        self._send_packet(self.sock_cmd, CMD_ACCEPT)
        self._start_audio()

    def reject_call(self):
        self._send_packet(self.sock_cmd, CMD_REJECT)
        self._cleanup()

    def hangup_call(self):
        self._send_packet(self.sock_cmd, CMD_BYE)
        self._cleanup()

    def start_video(self):
        self.is_video_active = True
        self.video_thread_id += 1
        threading.Thread(target=self._video_loop, args=(self.video_thread_id,), daemon=True).start()

    def stop_video(self):
        self.is_video_active = False
        self._send_packet(self.sock_video, CMD_VIDEO_STOP)
        self.video_thread_id += 1  # 使旧线程失效
        self.sig_local_video.emit(QImage())  # 清空本地画面

    def set_mute(self, m):
        self.is_muted = m

    def _start_audio(self):
        # 启动音频线程
        threading.Thread(target=self._audio_loop, daemon=True).start()

    def _audio_loop(self):
        stream_in = None
        stream_out = None
        try:
            stream_in = self.audio.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                                        input=True, frames_per_buffer=CHUNK)
            stream_out = self.audio.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                                         output=True, frames_per_buffer=CHUNK)

            # 将引用暴露给接收线程(用于简单的写入)
            self.stream_out_ref = stream_out

            while self.is_in_call and self.sock_cmd:
                try:
                    if stream_in:
                        raw_data = stream_in.read(CHUNK, exception_on_overflow=False)
                        data = b'\x00' * CHUNK * 2 if self.is_muted else raw_data
                        self._send_packet(self.sock_cmd, CMD_AUDIO, data)
                except Exception as e:
                    print(f"Audio read error: {e}")
                    break
        except Exception as e:
            print(f"Audio open error: {e}")
        finally:
            self.stream_out_ref = None
            if stream_in:
                try:
                    stream_in.stop_stream(); stream_in.close()
                except:
                    pass
            if stream_out:
                try:
                    stream_out.stop_stream(); stream_out.close()
                except:
                    pass

    def _video_loop(self, my_id):
        cap = cv2.VideoCapture(0)
        try:
            while self.is_in_call and self.is_video_active and self.video_thread_id == my_id:
                if not self.sock_video:
                    time.sleep(0.5)
                    continue

                ret, frame = cap.read()
                if ret:
                    frame = cv2.flip(frame, 1)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape

                    if self.video_thread_id == my_id:
                        self.sig_local_video.emit(QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy())

                        s_frame = cv2.resize(frame, (320, 240))
                        _, enc = cv2.imencode('.jpg', s_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 50])
                        self._send_packet(self.sock_video, CMD_VIDEO, enc.tobytes())

                time.sleep(0.05)
        except Exception as e:
            print(f"Video error: {e}")
        finally:
            cap.release()
            print(f"Video thread {my_id} released.")

    # ==========================
    # 接收处理逻辑
    # ==========================
    stream_out_ref = None

    def _recv_cmd_loop(self, conn, ip):
        try:
            while True:
                head = conn.recv(1)
                if not head: break
                cmd = struct.unpack('!B', head)[0]

                if cmd == CMD_INVITE_AUDIO:
                    self.sig_incoming_call.emit(ip, "audio")
                    self._send_packet(conn, CMD_RINGING)
                elif cmd == CMD_INVITE_VIDEO:
                    self.sig_incoming_call.emit(ip, "video")
                    self._send_packet(conn, CMD_RINGING)
                elif cmd == CMD_RINGING:
                    self.sig_peer_ringing.emit()
                elif cmd == CMD_ACCEPT:
                    self.sig_call_accepted.emit()
                    self._start_audio()
                elif cmd == CMD_REJECT:
                    self.sig_call_rejected.emit()
                    break
                elif cmd == CMD_BYE:
                    self.sig_call_ended.emit()
                    break
                elif cmd == CMD_AUDIO:
                    d = self._read_data(conn)
                    if self.stream_out_ref and d:
                        try:
                            # 简单的抗延迟策略：如果堆积太多就不写了
                            if self.stream_out_ref.get_write_available() >= CHUNK:
                                self.stream_out_ref.write(d)
                        except:
                            pass
                elif cmd == CMD_TEXT:
                    d = self._read_data(conn)
                    if d: self.sig_text_received.emit(ip, d.decode('utf-8', errors='ignore'))
        except:
            pass
        finally:
            self._cleanup()

    def _recv_video_loop(self, conn):
        try:
            while True:
                head = conn.recv(1)
                if not head: break
                cmd = struct.unpack('!B', head)[0]
                if cmd == CMD_VIDEO:
                    d = self._read_data(conn)
                    if d: self.sig_remote_video.emit(d)
                elif cmd == CMD_VIDEO_STOP:
                    self._read_data(conn)
                    self.sig_video_stopped.emit()
                else:
                    self._read_data(conn)
        except:
            pass

    # ==========================
    # 工具函数 & 资源清理
    # ==========================
    def _read_data(self, conn):
        try:
            lb = b''
            while len(lb) < 4:
                p = conn.recv(4 - len(lb))
                if not p: return None
                lb += p
            sz = struct.unpack('!I', lb)[0]
            d = b''
            while len(d) < sz:
                p = conn.recv(min(sz - len(d), 8192))
                if not p: return None
                d += p
            return d
        except:
            return None

    def _send_packet(self, sock, cmd, data=b''):
        try:
            if sock:
                head = struct.pack('!B I', cmd, len(data))
                sock.sendall(head + data)
        except:
            pass

    def _flush_queue(self, ip):
        if ip in self.msg_queue and self.sock_cmd:
            q = self.msg_queue[ip]
            while q:
                try:
                    self._send_packet(self.sock_cmd, CMD_TEXT, q.pop(0).encode('utf-8'))
                    time.sleep(0.05)
                except:
                    break

    def _cleanup(self):
        with self.cleanup_lock:
            if not self.is_in_call: return
            self.is_in_call = False

            self.is_video_active = False
            self.video_thread_id += 1

            if self.sock_cmd:
                try:
                    self.sock_cmd.shutdown(socket.SHUT_RDWR); self.sock_cmd.close()
                except:
                    pass
                self.sock_cmd = None

            if self.sock_video:
                try:
                    self.sock_video.shutdown(socket.SHUT_RDWR); self.sock_video.close()
                except:
                    pass
                self.sock_video = None

            self.current_peer_ip = None