#!/usr/bin/env python
# -*- coding: utf-8 -*-
import socket
import binascii

# 继电器常量配置
RELAY_PORT = 1030
BUFSIZ = 1024

# 继电器指令/回执常量（去除空格，统一格式）
COMMAND_OPEN = "12050000FF008E99"  # 打开继电器
COMMAND_CLOSE = "120500000000CF69"  # 关闭继电器
COMMAND_QUERY = "12030000000186A9"  # 查询继电器状态
RESPONSE_CLOSED = "1203020001FC47"  # 继电器闭合回执
RESPONSE_OPEN = "12030200003D87"  # 继电器分开回执


def format_hex_with_space(hex_str):
    """格式化16进制字符串（添加空格，增强可读性）"""
    return ' '.join([hex_str[i:i + 2] for i in range(0, len(hex_str), 2)])


def send_relay_command(command_hex, operation_name, host, log_insert):
    """发送继电器控制指令（通用函数）"""
    if not host:
        log_insert("❌ 错误：继电器IP不能为空！\n\n")
        return

    log_insert(f"===== 开始执行【{operation_name}】操作 =====\n")
    try:
        tcpCliSock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ADDR = (host, RELAY_PORT)
        log_insert(f"正在连接继电器 {host}:{RELAY_PORT}...\n")
        tcpCliSock.connect(ADDR)
        log_insert("✅ 继电器连接成功！\n")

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
        log_insert("✅ 继电器连接已关闭\n")
        log_insert(f"===== 【{operation_name}】操作完成 =====\n\n")
    except Exception as e:
        log_insert(f"❌ 【{operation_name}】失败：{str(e)}\n\n")


def query_relay_status(host, log_insert):
    """
    查询继电器状态并解析回执
    :return: True(闭合/ON), False(分开/OFF), None(未知)
    """
    if not host:
        log_insert("❌ 错误：继电器IP不能为空！\n\n")
        return None

    log_insert(f"===== 开始执行【查询继电器状态】操作 =====\n")
    status = None
    try:
        tcpCliSock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ADDR = (host, RELAY_PORT)
        log_insert(f"正在连接继电器 {host}:{RELAY_PORT}...\n")
        tcpCliSock.connect(ADDR)
        log_insert("✅ 继电器连接成功！\n")

        # 发送查询指令
        data_out = binascii.a2b_hex(COMMAND_QUERY)
        log_insert(f"发送查询指令（16进制）：{format_hex_with_space(COMMAND_QUERY)}\n")
        tcpCliSock.send(data_out)
        log_insert("✅ 查询指令发送成功！\n")

        # 解析状态
        data = tcpCliSock.recv(BUFSIZ)
        data_hex = binascii.b2a_hex(data).upper().decode('utf-8')

        # 打印回执 (UI会显示这个)
        log_insert(f"收到回执（16进制）：{format_hex_with_space(data_hex)}\n")

        # 使用常量判断状态
        if data_hex == RESPONSE_CLOSED:
            log_insert(f"✅ 状态确认：闭合 (匹配常量 {RESPONSE_CLOSED})\n")
            status = True
        elif data_hex == RESPONSE_OPEN:
            log_insert(f"✅ 状态确认：断开 (匹配常量 {RESPONSE_OPEN})\n")
            status = False
        else:
            log_insert("❌ 无法识别的回执，状态未知\n")
            status = None

        tcpCliSock.close()
        log_insert("✅ 继电器连接已关闭\n")
        log_insert(f"===== 【查询继电器状态】操作完成 =====\n\n")
        return status

    except Exception as e:
        log_insert(f"❌ 【查询继电器状态】失败：{str(e)}\n\n")
        return None


# 快捷函数（供UI调用）
def relay_open(host, log_insert):
    """打开继电器"""
    send_relay_command(COMMAND_OPEN, "打开继电器", host, log_insert)


def relay_close(host, log_insert):
    """关闭继电器"""
    send_relay_command(COMMAND_CLOSE, "关闭继电器", host, log_insert)