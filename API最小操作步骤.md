# PX4 参数 API 最小操作步骤

## 1. 目的

本文档用于指导调用方在 Windows 电脑上完成一次最小 API 验收：

1. 连接一台 PX4 飞控。
2. 通过 Python API 读取飞控参数。
3. 修改一个指定参数。
4. 等待飞控回传写入结果。
5. 再次读取并确认参数值。

当前交付形态为 Python SDK wheel，不需要启动图形界面，也不要求安装 PyQt5。

## 2. 准备条件

调用前请确认：

- Windows 10 或 Windows 11。
- 已安装 Python 3.11。
- 已取得 `PX4ParamTool-Python-SDK.zip` 交付包。
- 飞控已经通过 USB 或串口连接电脑。
- 已在设备管理器中确认串口号，例如 `COM3`。
- 飞控保持未解锁状态，并确保动力系统安全。
- QGroundControl 和其他串口软件已经完全关闭。

注意：QGroundControl 和本 API 不能同时占用同一个串口。

## 3. 打开项目目录

解压 `PX4ParamTool-Python-SDK.zip`，打开 PowerShell，进入解压后的SDK目录：

```powershell
cd D:\My-Work\projects\px4_param_tool
```

如果SDK放在其他位置，请将路径替换为实际路径。

确认当前目录中可以看到：

```text
px4_param_tool-0.1.0-py3-none-any.whl
examples/
requirements-api.txt
API使用说明.md
```

## 4. 安装运行依赖

安装 SDK wheel。pip会同时安装 `pymavlink` 和 `pyserial`：

```powershell
python -m pip install .\px4_param_tool-0.1.0-py3-none-any.whl
```

检查SDK和依赖是否安装成功：

```powershell
python -c "import pymavlink, serial; from px4_param_tool.api import PX4ParamClient; print('SDK安装成功')"
```

预期输出：

```text
SDK安装成功
```

如果电脑上有多个 Python，安装依赖和运行 API 必须使用同一个 Python。例如：

```powershell
D:\My-Softwares\Anaconda\python.exe -m pip install .\px4_param_tool-0.1.0-py3-none-any.whl
```

后续命令也应使用同一个 `D:\My-Softwares\Anaconda\python.exe`。

## 5. 第一次只读测试

先不要修改参数，只验证串口和读取功能。

以 `COM3`、`115200` 波特率为例：

```powershell
python -m examples.api_demo --port COM3 --baudrate 115200 --show COM_RC_IN_MODE
```

如果实际串口不是 `COM3`，请替换为设备管理器中显示的端口。

读取成功时可以看到类似输出：

```text
[0] 正在连接飞控...
[0] 已收到心跳，系统 1，开始请求参数...
...
读取完成：1000 个参数
COM_RC_IN_MODE = 1 (MAVLink type 6)
```

参数数量因 PX4 固件版本而异，不要求与示例完全相同。只要成功收到大量参数，并能显示指定参数，即可认为读取链路正常。

## 6. 使用命令完成一次写入测试

选择一个已经确认允许测试的参数及目标值。以下命令仅作为格式示例：

```powershell
python -m examples.api_demo --port COM3 --baudrate 115200 --set COM_RC_IN_MODE=1
```

程序会先读取全部参数，然后显示：

```text
即将写入：
  COM_RC_IN_MODE: 当前值 -> 目标值
确认写入？请输入 y 继续：
```

检查名称、当前值和目标值无误后，输入：

```text
y
```

成功时会显示类似结果：

```text
写入完成：成功 1，失败 0
COM_RC_IN_MODE: success, 飞控回传=1, 写入成功
```

只有同时满足以下条件，才应认为写入成功：

- `status` 为 `success`。
- 成功数量为 `1`。
- 失败数量为 `0`。
- 飞控回传值与目标值一致。

不要仅根据“命令已经执行”判断写入成功。

## 7. 在自己的 Python 程序中调用 API

在项目根目录创建调用程序，例如 `customer_api_demo.py`，内容如下：

```python
from px4_param_tool.api import PX4ApiError, PX4ParamClient


PORT = "COM3"
BAUDRATE = 115200
PARAM_NAME = "COM_RC_IN_MODE"
TARGET_VALUE = 1


def show_progress(current: int, total: int, message: str) -> None:
    progress = f"{current}/{total}" if total else str(current)
    print(f"[{progress}] {message}")


def main() -> int:
    client = PX4ParamClient(PORT, BAUDRATE)

    try:
        # 第一步：读取飞控全部参数。
        params = client.read_all_params(progress=show_progress)
        print(f"读取完成，共 {len(params)} 个参数")

        # 第二步：确认需要修改的参数确实存在。
        if PARAM_NAME not in params:
            print(f"飞控中不存在参数：{PARAM_NAME}")
            return 1

        current_value = params[PARAM_NAME].value
        print(f"准备修改：{PARAM_NAME}: {current_value} -> {TARGET_VALUE}")

        # 第三步：在上层业务中进行写入确认。
        if input("输入 y 确认写入：").strip().lower() != "y":
            print("已取消写入")
            return 0

        # 第四步：发送参数并等待飞控回传确认。
        result = client.write_param(
            PARAM_NAME,
            TARGET_VALUE,
            progress=show_progress,
        )

        print(f"写入状态：{result.status}")
        print(f"请求值：{result.requested_value}")
        print(f"飞控回传值：{result.confirmed_value}")
        print(f"结果说明：{result.message}")

        if not result.success:
            print("写入未通过飞控确认")
            return 2

        # 第五步：重新读取飞控，进行最终核对。
        verified_params = client.read_all_params(progress=show_progress)
        verified_value = verified_params[PARAM_NAME].value
        print(f"重新读取值：{PARAM_NAME} = {verified_value}")

        if verified_value != result.confirmed_value:
            print("重新读取值与写入确认值不一致")
            return 3

        print("API读取、写入和复核全部成功")
        return 0
    except PX4ApiError as exc:
        print(f"API调用失败：{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

根据实际情况修改文件顶部的四项配置：

```python
PORT = "COM3"
BAUDRATE = 115200
PARAM_NAME = "COM_RC_IN_MODE"
TARGET_VALUE = 1
```

然后在项目根目录运行：

```powershell
python customer_api_demo.py
```

## 8. 批量修改多个参数

单参数测试通过后，可以使用 `write_params()` 批量修改：

```python
from px4_param_tool.api import PX4ParamClient


client = PX4ParamClient("COM3", 115200)

# 先读取参数，获得当前值和正确的 MAVLink 类型。
params = client.read_all_params()

targets = {
    "COM_RC_IN_MODE": 1,
    "EKF2_GPS_CTRL": 7,
}

for name, target in targets.items():
    print(f"{name}: {params[name].value} -> {target}")

result = client.write_params(targets)

print(f"总数：{result.total}")
print(f"成功：{result.succeeded}")
print(f"失败：{result.failed}")

for item in result.results:
    print(
        item.name,
        item.status,
        item.requested_value,
        item.confirmed_value,
        item.message,
    )
```

批量写入时必须检查每一项结果。部分参数成功不代表整批参数全部成功。

## 9. 写入状态判断

| 状态 | 含义 | 是否成功 |
| --- | --- | --- |
| `success` | 飞控回传值与目标值一致 | 是 |
| `timeout` | 未在规定时间内收到同名参数回传 | 否 |
| `value_mismatch` | 收到回传，但回传值与目标值不同 | 否 |
| `send_failed` | 参数发送过程失败 | 否 |

调用方应使用：

```python
if result.success:
    print("成功")
else:
    print("失败")
```

不要只检查程序是否抛出异常。超时和数值不一致会作为结果返回，需要调用方主动检查。

## 10. 最小验收标准

一次完整验收需要同时满足：

- API 能收到飞控心跳。
- API 能读取到完整参数列表。
- 指定参数存在于读取结果中。
- 写入结果为 `success`。
- `confirmed_value` 与目标值一致。
- 再次读取时，该参数值仍与确认值一致。
- API 程序退出后，QGroundControl 可以重新连接飞控，说明串口已释放。

## 11. 常见错误

### `No module named serial`

当前 Python 环境缺少 `pyserial`：

```powershell
python -m pip install pyserial
```

### `No module named pymavlink`

当前 Python 环境缺少 `pymavlink`：

```powershell
python -m pip install pymavlink
```

### `permission denied 'COM3'` 或 `Access is denied`

串口被其他程序占用。关闭 QGroundControl、串口调试工具以及其他 API 进程后重试。

### 未收到心跳

检查飞控是否上电、串口号是否正确、波特率是否正确，以及 USB 驱动是否正常。

### `value_mismatch`

飞控没有接受目标值，或者对目标值进行了限制。记录请求值和飞控回传值，不要将该项视为成功。

## 12. 当前使用边界

- 当前版本以 Windows、Python 3.11、单架 PX4 飞控和串口连接为主要场景。
- 一次只能由一个程序占用飞控串口。
- API 不检查飞控是否解锁。
- API 不检查参数安全等级和参数取值范围。
- 参数出现在飞控读取结果中，只代表 API 可以尝试写入，不代表飞控一定接受。
- 某些参数写入成功后需要重启飞控才会生效，当前 API 不会自动重启。
- 当前版本没有提供 HTTP 服务、DLL 或远程调用接口。

更完整的接口、返回对象和异常说明请参阅项目根目录下的 `API使用说明.md`。
