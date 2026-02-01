import serial
import time

def setup_5g_modem(com_port, log_callback=None, baudrate=115200, timeout=1):
    """
    配置5G模块并接入网络
    :param com_port: 串口端口号
    :param log_callback: 日志回调函数 (接收字符串) -> 实现实时显示的关键
    :param baudrate: 波特率
    :param timeout: 超时
    """
    # 辅助函数：同时写入日志列表和触发实时回调
    full_log = []
    def log(msg):
        full_log.append(msg)
        if log_callback:
            log_callback(msg)

    ser = None
    try:
        # 初始化串口
        ser = serial.Serial(
            port=com_port,
            baudrate=baudrate,
            timeout=timeout,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            bytesize=serial.EIGHTBITS
        )

        if not ser.is_open:
            log("❌ 串口未打开，请检查端口是否被占用！")
            return "\n".join(full_log)
        log(f"✅ 串口 {com_port} 已打开，准备配置 5G 模组...")

        # 定义AT指令列表
        at_commands = [
            ("AT+GTUSBMODE=39\r\n", "配置USB模式"),
            ("AT+GTIPPASS=1\r\n", "设置IP密码"),
            ("AT+CPIN?\r\n", "查询SIM卡PIN状态"),
            ("AT+COPS?\r\n", "查询运营商信息"),
            ("AT+CGREG?\r\n", "查询网络注册状态"),
            ("AT+CGDCONT?\r\n", "查询PDP上下文"),
            ("AT+CGDCONT=1,\"IP\",\"CMNET\"\r\n", "配置PDP上下文为CMNET"),
            ("AT+GTRNDIS=1,1\r\n", "启用RNDIS模式（3秒等待）", 3),
            ("AT+GTRNDIS?\r\n", "查询RNDIS模式状态")
        ]

        # 批量发送
        for cmd_info in at_commands:
            cmd = cmd_info[0]
            desc = cmd_info[1]
            wait = cmd_info[2] if len(cmd_info) > 2 else 1

            log(f"\n----- 执行：{desc} -----")
            # log(f"发送：{cmd.strip()}") # 可选：是否显示详细指令

            ser.write(cmd.encode('utf-8'))
            time.sleep(wait)

            response = ser.read_all().decode('utf-8', errors='ignore').strip()
            if response:
                log(f"设备响应：\n{response}")
            else:
                log("⚠️ 设备无响应")

        log("\n✅ 5G模块配置流程结束，串口即将关闭")
        return "\n".join(full_log)

    except serial.SerialException as e:
        log(f"\n❌ 串口通信错误：{str(e)}")
        return "\n".join(full_log)
    except Exception as e:
        log(f"\n❌ 未知错误：{str(e)}")
        return "\n".join(full_log)
    finally:
        if ser and ser.is_open:
            ser.close()
            log("✅ 串口已关闭")