#!/usr/bin/env python
# -*- coding: utf-8 -*-
import socket
import binascii

# 闸刀指令/回执常量（去除空格，统一格式）
# 合闸指令
COMMAND_CLOSE_KNIFE = "11050001FF00DF6A"
# 分闸指令
COMMAND_OPEN_KNIFE = "1105000100009E9A"
# 查询指令
COMMAND_QUERY_KNIFE = "1101000000043F59"
# 合闸状态回执
RESPONSE_CLOSED_KNIFE = "1101010AD54F"
# 分闸状态回执
RESPONSE_OPEN_KNIFE = "11010108548E"

# 闸刀端口（假设和继电器相同，若不同可修改）
KNIFE_PORT = 1030
BUFSIZ = 1024


def format_hex_with_space(hex_str):
    """格式化16进制字符串（添加空格，增强可读性）"""
    return ' '.join([hex_str[i:i + 2] for i in range(0, len(hex_str), 2)])


def send_knife_command(command_hex, operation_name, host, log_insert):
    """发送闸刀控制指令"""
    if not host:
        log_insert("❌ 错误：闸刀IP不能为空！\n\n")
        return

    log_insert(f"===== 开始执行【{operation_name}】操作 =====\n")
    try:
        tcpCliSock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ADDR = (host, KNIFE_PORT)
        log_insert(f"正在连接闸刀 {host}:{KNIFE_PORT}...\n")
        tcpCliSock.connect(ADDR)
        log_insert("✅ 闸刀连接成功！\n")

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
        log_insert("✅ 闸刀连接已关闭\n")
        log_insert(f"===== 【{operation_name}】操作完成 =====\n\n")
    except Exception as e:
        log_insert(f"❌ 【{operation_name}】失败：{str(e)}\n\n")


def query_knife_status(host, log_insert):
    """
    查询闸刀状态并解析回执
    :return: True(合闸/ON), False(分闸/OFF), None(未知)
    """
    if not host:
        log_insert("❌ 错误：闸刀IP不能为空！\n\n")
        return None

    log_insert(f"===== 开始执行【查询闸刀状态】操作 =====\n")
    status = None
    try:
        tcpCliSock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ADDR = (host, KNIFE_PORT)
        log_insert(f"正在连接闸刀 {host}:{KNIFE_PORT}...\n")
        tcpCliSock.connect(ADDR)
        log_insert("✅ 闸刀连接成功！\n")

        # 发送查询指令
        data_out = binascii.a2b_hex(COMMAND_QUERY_KNIFE)
        log_insert(f"发送查询指令（16进制）：{format_hex_with_space(COMMAND_QUERY_KNIFE)}\n")
        tcpCliSock.send(data_out)
        log_insert("✅ 查询指令发送成功！\n")

        # 解析状态
        data = tcpCliSock.recv(BUFSIZ)
        data_hex = binascii.b2a_hex(data).upper().decode('utf-8')

        # 打印回执 (UI会显示这个)
        log_insert(f"收到回执（16进制）：{format_hex_with_space(data_hex)}\n")

        # 使用常量判断状态
        if data_hex == RESPONSE_CLOSED_KNIFE:
            log_insert(f"✅ 状态确认：合闸 (匹配常量 {RESPONSE_CLOSED_KNIFE})\n")
            status = True
        elif data_hex == RESPONSE_OPEN_KNIFE:
            log_insert(f"✅ 状态确认：分闸 (匹配常量 {RESPONSE_OPEN_KNIFE})\n")
            status = False
        else:
            log_insert("❌ 无法识别的回执，状态未知\n")
            status = None

        tcpCliSock.close()
        log_insert("✅ 闸刀连接已关闭\n")
        log_insert(f"===== 【查询闸刀状态】操作完成 =====\n\n")
        return status

    except Exception as e:
        log_insert(f"❌ 【查询闸刀状态】失败：{str(e)}\n\n")
        return None


# 快捷函数（供UI调用）
def close_knife(host, log_insert):
    """合闸"""
    send_knife_command(COMMAND_CLOSE_KNIFE, "合闸", host, log_insert)


def open_knife(host, log_insert):
    """分闸"""
    send_knife_command(COMMAND_OPEN_KNIFE, "分闸", host, log_insert)