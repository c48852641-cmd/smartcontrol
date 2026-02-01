#!/usr/bin/env python
# -*- coding: utf-8 -*-
import socket
import binascii

# 音量控制指令常量（去除空格，统一格式）
COMMAND_VOLUME_UP = "01060001000119CA"    # 音量+
COMMAND_VOLUME_DOWN = "01060001000259CB"  # 音量-
COMMAND_MUTE = "010600010003980B"         # 静音

# 音量控制设备端口（假设和继电器/闸刀相同，若不同可修改）
VOLUME_PORT = 1030
BUFSIZ = 1024


def format_hex_with_space(hex_str):
    """格式化16进制字符串（添加空格，增强可读性）"""
    return ' '.join([hex_str[i:i + 2] for i in range(0, len(hex_str), 2)])


def send_volume_command(command_hex, operation_name, host, log_insert):
    """发送音量控制指令"""
    if not host:
        log_insert("❌ 错误：音量控制设备IP不能为空！\n\n")
        return

    log_insert(f"===== 开始执行【{operation_name}】操作 =====\n")
    try:
        tcpCliSock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ADDR = (host, VOLUME_PORT)
        log_insert(f"正在连接音量控制设备 {host}:{VOLUME_PORT}...\n")
        tcpCliSock.connect(ADDR)
        log_insert("✅ 音量控制设备连接成功！\n")

        # 发送指令
        data_out = binascii.a2b_hex(command_hex)
        log_insert(f"发送指令（16进制）：{format_hex_with_space(command_hex)}\n")
        log_insert(f"发送指令（字节流）：{data_out}\n")
        tcpCliSock.send(data_out)
        log_insert(f"✅ 【{operation_name}】指令发送成功！\n")

        # 接收回执
        data = tcpCliSock.recv(BUFSIZ)
        data_hex = binascii.b2a_hex(data).upper().decode('utf-8')
        log_insert(f"收到回执（字节流）：{data}\n")
        log_insert(f"收到回执（16进制）：{format_hex_with_space(data_hex)}\n")

        tcpCliSock.close()
        log_insert("✅ 音量控制设备连接已关闭\n")
        log_insert(f"===== 【{operation_name}】操作完成 =====\n\n")
    except Exception as e:
        log_insert(f"❌ 【{operation_name}】失败：{str(e)}\n\n")


# 快捷函数（供UI调用）
def volume_up(host, log_insert):
    """音量+"""
    send_volume_command(COMMAND_VOLUME_UP, "音量+", host, log_insert)


def volume_down(host, log_insert):
    """音量-"""
    send_volume_command(COMMAND_VOLUME_DOWN, "音量-", host, log_insert)


def volume_mute(host, log_insert):
    """静音"""
    send_volume_command(COMMAND_MUTE, "静音", host, log_insert)