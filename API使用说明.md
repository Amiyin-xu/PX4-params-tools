# PX4 飞控参数 Python API 使用说明

## 1. 文档说明

本文档介绍 `px4_param_tool` 当前提供的 Python API，包括运行环境、串口连接、参数读取、单参数写入、批量写入、进度回调、结果判断和异常处理。

当前 API 面向 Windows 上的 Python 程序，飞控通过串口连接。API 不依赖图形界面，甲方程序可以直接导入 `PX4ParamClient` 完成参数读取和写入。

当前版本采用同步调用方式：调用读取或写入方法后，程序会等待操作完成并返回结果。每次读取或写入都会单独打开 MAVLink 连接，并在成功或失败后关闭连接、释放串口。

## 2. 当前已实现功能

- 通过串口等待飞控 MAVLink 心跳。
- 请求并读取飞控全部参数。
- 按参数名称查询读取结果。
- 写入单个参数。
- 批量写入多个参数。
- 写入后等待飞控返回同名 `PARAM_VALUE`。
- 对比请求值和飞控回传值。
- 返回每个参数的成功、超时、数值不一致或发送失败状态。
- 支持读取和写入过程的进度回调。
- 串口连接异常或操作异常后自动释放串口。
- 缓存最近一次读取结果，为后续写入保留参数类型和组件 ID。

当前版本没有实现 HTTP 服务、DLL、接口鉴权、多飞控并发、长期保持连接或自动重启飞控。

## 3. 运行环境

建议环境：

- 操作系统：Windows 10 或 Windows 11。
- Python：3.11。
- 飞控：PX4 固件。
- 连接方式：USB 虚拟串口或其他 MAVLink 串口。
- Python 依赖：`pymavlink`、`pyserial`。

当前源码使用了 Python 3.11 的 `StrEnum`，因此建议直接使用 Python 3.11，不要使用更早版本。

安装 API 运行依赖：

```powershell
python -m pip install pymavlink pyserial
```

如果电脑上安装了多个 Python，安装依赖和运行代码必须使用同一个解释器。例如：

```powershell
D:\My-Softwares\Anaconda\python.exe -m pip install pymavlink pyserial
```

正式交付时推荐直接安装 SDK wheel：

```powershell
python -m pip install px4_param_tool-0.1.0-py3-none-any.whl
```

安装后可以在任意目录导入 `px4_param_tool.api`。只有参与源码开发或运行仓库内示例时，才需要进入项目根目录：

```powershell
cd D:\My-Work\projects\px4_param_tool
```

## 4. 使用前注意事项

### 4.1 关闭占用串口的软件

Windows 通常不允许两个程序同时独占同一个串口。调用 API 前，应关闭正在连接该飞控的 QGroundControl、串口调试助手和其他 MAVLink 程序。

如果串口已被占用，常见错误为：

```text
permission denied 'COM3'
```

或者：

```text
Access is denied
```

### 4.2 确认串口号

可以在 Windows 设备管理器的“端口（COM 和 LPT）”中查看飞控对应的串口，例如 `COM3`、`COM5`。

### 4.3 确认波特率

USB 虚拟串口常用 `115200`。其他遥测串口也可能使用 `57600`。应以飞控端口配置为准。

### 4.4 写入前保证飞控安全

参数写入测试应在飞控未解锁、螺旋桨已拆除或动力系统已断开的情况下进行。当前 API 不检查飞控是否解锁，也不对参数危险程度进行分级。

## 5. 最小调用示例

```python
from px4_param_tool.api import PX4ParamClient

client = PX4ParamClient(port="COM3", baudrate=115200)

params = client.read_all_params()
print(params["COM_RC_IN_MODE"].value)

result = client.write_params({
    "COM_RC_IN_MODE": 1,
})

for item in result.results:
    print(item.name, item.status, item.confirmed_value, item.message)
```

## 6. 创建客户端

导入公开 API：

```python
from px4_param_tool.api import PX4ParamClient
```

创建客户端：

```python
client = PX4ParamClient(
    port="COM3",
    baudrate=115200,
    heartbeat_timeout=10.0,
    operation_timeout=20.0,
    idle_timeout=3.0,
)
```

构造参数说明：

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `port` | `str` | 必填 | 串口名称，例如 `COM3` |
| `baudrate` | `int` | `115200` | 串口波特率 |
| `heartbeat_timeout` | `float` | `10.0` | 等待飞控 MAVLink 心跳的最大秒数 |
| `operation_timeout` | `float` | `20.0` | 首批参数读取的等待超时秒数 |
| `idle_timeout` | `float` | `3.0` | 已收到参数后，连续无新参数时结束读取的秒数 |

可以查看客户端当前配置：

```python
print(client.port)
print(client.baudrate)
```

创建客户端不会立即打开串口。只有调用读取或写入方法时才会连接飞控。

## 7. 读取全部参数

调用：

```python
params = client.read_all_params()
```

返回值类型为：

```python
dict[str, ParamValue]
```

字典键是参数名称，值是对应的 `ParamValue` 对象。例如：

```python
param = params["COM_RC_IN_MODE"]

print(param.name)
print(param.value)
print(param.mav_type)
print(param.vehicle_id)
print(param.component_id)
```

`ParamValue` 字段说明：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `name` | `str` | 参数名称 |
| `value` | `str` | 当前参数值 |
| `mav_type` | `int` | MAVLink 参数类型编号 |
| `vehicle_id` | `int` | MAVLink 系统 ID |
| `component_id` | `int` | 参数所属组件 ID |

参数值使用字符串保存，这是为了避免整数经过 MAVLink 浮点字段传输时发生错误转换，并保持与 QGroundControl `.params` 文件一致的表示方式。

如果业务代码需要进行数值计算，可以自行转换：

```python
integer_value = int(float(params["COM_RC_IN_MODE"].value))
float_value = float(params["RTL_RETURN_ALT"].value)
```

遍历所有参数：

```python
for name, param in params.items():
    print(name, param.value, param.mav_type)
```

检查参数是否存在：

```python
if "EKF2_GPS_CTRL" in params:
    print(params["EKF2_GPS_CTRL"].value)
```

每次调用 `read_all_params()` 都会重新从飞控读取，并替换客户端内部的参数缓存。

## 8. 查询指定参数

调用：

```python
param = client.get_param("COM_RC_IN_MODE")
print(param.value)
```

如果客户端还没有读取过参数，`get_param()` 会先自动调用一次 `read_all_params()`。

如果飞控返回的参数列表中不存在该名称，API 会抛出 `PX4ParameterError`。

注意：当前 `get_param()` 查询的是客户端最近一次完整读取后的缓存，不会为了每一个参数重新向飞控发送单参数读取请求。

## 9. 写入单个参数

调用：

```python
result = client.write_param("COM_RC_IN_MODE", 1)
```

允许传入的目标值类型为：

```text
str、int、float
```

示例：

```python
client.write_param("COM_RC_IN_MODE", 1)
client.write_param("RTL_RETURN_ALT", 60.0)
client.write_param("EKF2_GPS_CTRL", "7")
```

不接受 Python 布尔值：

```python
# 错误
client.write_param("SOME_PARAM", True)

# 正确
client.write_param("SOME_PARAM", 1)
```

`write_param()` 返回一个 `WriteItemResult`：

```python
print(result.name)
print(result.original_value)
print(result.requested_value)
print(result.confirmed_value)
print(result.mav_type)
print(result.status)
print(result.message)
print(result.success)
```

写入流程为：

1. 检查参数是否存在于最近一次读取结果中。
2. 获取参数的 MAVLink 类型和组件 ID。
3. 检查目标值能否按照该类型编码。
4. 打开串口并等待飞控心跳。
5. 发送 MAVLink `PARAM_SET`。
6. 等待同名 `PARAM_VALUE` 回传，单项等待时间约为 3 秒。
7. 对比目标值和飞控回传值。
8. 返回写入结果并释放串口。

如果写入前没有读取过参数，API 会自动完整读取一次参数，再建立新的连接执行写入。

## 10. 批量写入参数

调用：

```python
result = client.write_params({
    "COM_RC_IN_MODE": 1,
    "EKF2_GPS_CTRL": 7,
    "RTL_RETURN_ALT": 60.0,
})
```

参数按照字典中的顺序逐项写入。一个参数失败后，API 会继续处理后续参数。

批量结果类型为 `WriteBatchResult`：

```python
print(result.total)
print(result.succeeded)
print(result.failed)
print(result.success)
```

字段说明：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `results` | `tuple[WriteItemResult, ...]` | 每个参数的详细结果 |
| `total` | `int` | 本次请求参数总数 |
| `succeeded` | `int` | 成功数量 |
| `failed` | `int` | 失败数量 |
| `success` | `bool` | 是否全部成功 |

处理批量结果：

```python
result = client.write_params({
    "COM_RC_IN_MODE": 1,
    "EKF2_GPS_CTRL": 7,
})

if result.success:
    print("全部写入成功")
else:
    print(f"成功 {result.succeeded}，失败 {result.failed}")

for item in result.results:
    print(
        item.name,
        item.original_value,
        item.requested_value,
        item.confirmed_value,
        item.status,
        item.message,
    )
```

传入空字典不会连接飞控，会返回 `total == 0`、`failed == 0`、`success == True` 的空结果。

## 11. 写入结果状态

`WriteItemResult.status` 当前可能是以下值：

| 状态 | `success` | 说明 |
| --- | --- | --- |
| `success` | `True` | 收到同名参数回传，且回传值与目标值一致 |
| `timeout` | `False` | 发送后没有在规定时间内收到同名参数确认 |
| `value_mismatch` | `False` | 收到同名参数回传，但回传值与目标值不一致 |
| `send_failed` | `False` | 参数编码或 MAVLink 发送过程失败 |

详细结果字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `name` | `str` | 参数名称 |
| `original_value` | `str` | 本次写入前客户端缓存中的值 |
| `requested_value` | `str` | 请求写入的目标值 |
| `confirmed_value` | `str \| None` | 飞控实际回传值；未收到确认时为 `None` |
| `mav_type` | `int` | 飞控确认的 MAVLink 参数类型 |
| `status` | `str` | 写入状态 |
| `message` | `str` | 中文结果说明 |
| `success` | `bool` | 该参数是否写入并确认成功 |

写入成功后，客户端会用飞控回传值更新内部缓存。写入失败时仍保留原缓存值。

## 12. 进度回调

读取和写入方法都支持进度回调：

```python
def on_progress(current: int, total: int, message: str) -> None:
    if total:
        print(f"{current}/{total}: {message}")
    else:
        print(message)


params = client.read_all_params(progress=on_progress)

result = client.write_params(
    {
        "COM_RC_IN_MODE": 1,
        "EKF2_GPS_CTRL": 7,
    },
    progress=on_progress,
)
```

回调字段：

| 参数 | 说明 |
| --- | --- |
| `current` | 当前已读取或已处理数量 |
| `total` | 飞控报告的参数总数或本次写入总数；连接阶段可能为 `0` |
| `message` | 当前步骤说明 |

回调在执行 API 方法的同一个线程中调用。回调函数中不要执行耗时操作，也不要再次调用同一个客户端进行读取或写入。

## 13. 异常处理

公开异常可以这样导入：

```python
from px4_param_tool.api import (
    PX4ApiError,
    PX4ConnectionError,
    PX4ParameterError,
)
```

异常说明：

| 异常 | 说明 |
| --- | --- |
| `PX4ApiError` | API 公开异常的基类 |
| `PX4ConnectionError` | 无法打开串口、未收到心跳、读取超时或缺少通信依赖 |
| `PX4ParameterError` | 参数不存在、参数值无法编码或传入了布尔值 |
| `ValueError` | 客户端端口为空、波特率不合法等构造参数错误 |

推荐写法：

```python
from px4_param_tool.api import (
    PX4ApiError,
    PX4ConnectionError,
    PX4ParamClient,
    PX4ParameterError,
)


try:
    client = PX4ParamClient("COM3", 115200)
    params = client.read_all_params()
    result = client.write_param("COM_RC_IN_MODE", 1)
except PX4ParameterError as exc:
    print(f"参数错误：{exc}")
except PX4ConnectionError as exc:
    print(f"连接错误：{exc}")
except PX4ApiError as exc:
    print(f"API错误：{exc}")
except ValueError as exc:
    print(f"配置错误：{exc}")
```

写入结果中的 `timeout`、`value_mismatch` 和 `send_failed` 属于单参数结果，不会作为 `PX4ParameterError` 抛出。调用方必须检查 `result.success` 或遍历 `result.results`。

## 14. 命令行 Demo

项目提供了 `examples/api_demo.py`，用于在不编写代码的情况下验证 API。

查看帮助：

```powershell
cd D:\My-Work\projects\px4_param_tool
D:\My-Softwares\Anaconda\python.exe -m examples.api_demo --help
```

读取并显示一个参数：

```powershell
D:\My-Softwares\Anaconda\python.exe -m examples.api_demo `
  --port COM3 `
  --baudrate 115200 `
  --show COM_RC_IN_MODE
```

读取并显示多个参数：

```powershell
D:\My-Softwares\Anaconda\python.exe -m examples.api_demo `
  --port COM3 `
  --show COM_RC_IN_MODE `
  --show EKF2_GPS_CTRL
```

写入一个参数：

```powershell
D:\My-Softwares\Anaconda\python.exe -m examples.api_demo `
  --port COM3 `
  --baudrate 115200 `
  --set COM_RC_IN_MODE=1
```

批量写入：

```powershell
D:\My-Softwares\Anaconda\python.exe -m examples.api_demo `
  --port COM3 `
  --baudrate 115200 `
  --set COM_RC_IN_MODE=1 `
  --set EKF2_GPS_CTRL=7
```

默认情况下，命令行 Demo 会先显示当前值和目标值，并要求输入 `y` 确认。自动化测试时可以使用 `--yes` 跳过人工确认：

```powershell
D:\My-Softwares\Anaconda\python.exe -m examples.api_demo `
  --port COM3 `
  --set COM_RC_IN_MODE=1 `
  --yes
```

`--yes` 会直接写入飞控，正式使用时应由上层业务程序完成自己的确认和安全检查。

命令行退出码：

| 退出码 | 说明 |
| --- | --- |
| `0` | 读取成功、用户取消写入，或全部参数写入成功 |
| `1` | 参数格式、连接或 API 调用异常 |
| `2` | 批量写入完成，但至少一个参数失败 |

## 15. 完整业务调用示例

下面的例子先读取并展示当前值，确认后批量写入，再检查每一项结果：

```python
from px4_param_tool.api import PX4ApiError, PX4ParamClient


def print_progress(current: int, total: int, message: str) -> None:
    print(f"[{current}/{total or '?'}] {message}")


def main() -> int:
    client = PX4ParamClient("COM3", 115200)
    targets = {
        "COM_RC_IN_MODE": 1,
        "EKF2_GPS_CTRL": 7,
    }

    try:
        params = client.read_all_params(progress=print_progress)

        print("即将修改：")
        for name, target in targets.items():
            if name not in params:
                print(f"飞控中不存在参数：{name}")
                return 1
            print(f"{name}: {params[name].value} -> {target}")

        if input("输入 y 确认写入：").strip().lower() != "y":
            print("已取消")
            return 0

        batch = client.write_params(targets, progress=print_progress)
        for item in batch.results:
            print(
                f"{item.name}: status={item.status}, "
                f"requested={item.requested_value}, "
                f"confirmed={item.confirmed_value}, "
                f"message={item.message}"
            )

        return 0 if batch.success else 2
    except PX4ApiError as exc:
        print(f"操作失败：{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

## 16. 哪些参数可以写入

当前 API 不使用 GUI 参数白名单。只要参数出现在飞控本次返回的参数列表中，API 就允许尝试写入。

但是，允许尝试写入不代表飞控一定接受。以下情况可能失败：

- 当前固件不存在该参数。
- 参数属于只读或内部状态参数。
- 目标值超出飞控允许范围。
- 飞控当前状态不允许修改，例如某些参数在解锁后不可修改。
- 参数需要特定校准流程。
- 参数写入后需要重启飞控才生效。
- 特殊或大整数 MAVLink 参数类型超出当前 API 的完整支持范围。
- 飞控没有回传确认，或者回传值与目标值不一致。

当前 API 只检查参数是否存在，以及目标值能否按照 MAVLink 类型编码；不检查 PX4 元数据中的最小值、最大值、危险等级、是否需要重启等信息。

调用方应始终以 `WriteItemResult.status` 和 `confirmed_value` 为写入结果依据。

## 17. 参数是否需要提前定义

不需要提前在 API 中定义参数名称。

API 通过 `read_all_params()` 动态获得参数名称、当前值、MAVLink 类型和组件 ID。只要参数存在于读取结果中，就可以通过名称提交写入。

例如：

```python
params = client.read_all_params()

if "COM_RC_IN_MODE" in params:
    result = client.write_param("COM_RC_IN_MODE", 1)
```

`px4_param_tool/profiles` 中的中文说明、枚举映射和白名单主要服务于 GUI，当前 Python API 不依赖这些定义。

如果以后需要限制甲方只能修改指定参数，可以在甲方业务层或后续 API 版本中增加白名单。

## 18. 串口连接生命周期

当前 API 不长期占用串口：

```text
调用 read_all_params()
    -> 打开串口
    -> 等待心跳
    -> 读取参数
    -> 关闭串口

调用 write_params()
    -> 打开串口
    -> 等待心跳
    -> 逐项写入并确认
    -> 关闭串口
```

如果写入前客户端没有参数缓存，`write_params()` 会先执行一次完整读取，因此会先后建立两次串口连接：一次读取，一次写入。

即使连接、读取或写入过程中出现异常，底层代码也会在 `finally` 中尝试关闭连接。

当前客户端不是线程安全设计。不要在多个线程中同时使用同一个客户端，也不要让多个客户端同时访问同一个串口。

## 19. 常见问题排查

### 19.1 `No module named serial`

原因：运行 API 的 Python 环境没有安装 `pyserial`。

解决：

```powershell
D:\My-Softwares\Anaconda\python.exe -m pip install pyserial
```

### 19.2 `No module named pymavlink`

解决：

```powershell
D:\My-Softwares\Anaconda\python.exe -m pip install pymavlink
```

### 19.3 `permission denied 'COM3'`

原因通常是 QGroundControl、另一个 API 进程或串口工具正在占用 `COM3`。

处理方式：

1. 关闭 QGroundControl。
2. 关闭所有可能连接飞控的终端和串口工具。
3. 等待几秒后重试。
4. 如果仍然失败，重新插拔飞控 USB。

### 19.4 未收到心跳

检查：

- 串口号是否正确。
- 波特率是否正确。
- 飞控是否正常上电。
- USB 或串口驱动是否正常。
- 是否选择了实际发送 MAVLink 数据的串口。

### 19.5 参数读取超时

如果完全没有收到参数，检查连接和波特率。如果已经收到部分参数后结束，可能是链路较慢或丢包，可以适当增加 `operation_timeout` 和 `idle_timeout`：

```python
client = PX4ParamClient(
    "COM3",
    115200,
    operation_timeout=40.0,
    idle_timeout=5.0,
)
```

### 19.6 `value_mismatch`

表示飞控返回了同名参数，但回传值与请求值不同。可能原因包括：

- 目标值超出允许范围。
- 参数在当前飞控状态下不允许修改。
- 参数类型或固件实现与预期不同。
- 飞控对目标值进行了限制或调整。

应记录 `requested_value` 和 `confirmed_value`，不要把该项当作成功。

### 19.7 写入成功但功能没有立即变化

部分 PX4 参数需要重启飞控后才生效。当前 API 只写入参数，不会自动重启飞控，也不会根据元数据判断参数是否需要重启。

## 20. 当前限制

- 主要验证环境为 Windows 串口和单架 PX4 飞控。
- 一次只应有一个程序访问飞控串口。
- API 使用同步阻塞调用，没有异步任务接口。
- 不长期保持 MAVLink 连接。
- 不提供 HTTP、WebSocket 或局域网远程调用。
- 不提供 DLL。
- 不提供用户鉴权。
- 不检查飞控解锁状态和参数安全级别。
- 不执行参数范围和枚举合法性校验。
- 不自动重启飞控。
- 不保证所有 PX4 参数都能被飞控接受。
- `UINT64`、`INT64` 等特殊类型尚未完整支持。
- 当前 API 使用经典 MAVLink 参数协议，不是 `PARAM_EXT_*` 扩展参数协议。

## 21. 推荐的甲方接入流程

建议甲方程序按照以下顺序调用：

1. 创建 `PX4ParamClient`。
2. 调用 `read_all_params()`，确认连接正常并获得参数快照。
3. 检查准备修改的参数是否存在。
4. 在甲方界面或业务流程中展示当前值和目标值。
5. 由用户或上层流程确认写入。
6. 调用 `write_params()` 批量写入。
7. 检查 `WriteBatchResult.success`。
8. 保存每个 `WriteItemResult`，特别是失败状态和飞控回传值。
9. 必要时重新调用 `read_all_params()`，再次核对飞控当前值。
10. 对需要重启生效的参数，由甲方流程明确提示或单独执行重启。

## 22. 当前源码位置

API 公开入口：

```text
px4_param_tool/api/__init__.py
```

客户端实现：

```text
px4_param_tool/api/client.py
```

公开数据模型：

```text
px4_param_tool/api/models.py
```

公开异常：

```text
px4_param_tool/api/exceptions.py
```

MAVLink读取实现：

```text
px4_param_tool/mavlink/param_reader.py
```

MAVLink写入实现：

```text
px4_param_tool/mavlink/param_writer.py
```

命令行示例：

```text
examples/api_demo.py
```

## 23. 测试建议

首次接入时建议按以下顺序测试：

1. 关闭 QGroundControl。
2. 只调用 `read_all_params()`，确认能读取到参数。
3. 查询并记录一个准备测试的参数当前值。
4. 在飞控未解锁且动力安全的状态下修改一个参数。
5. 检查写入结果是否为 `success`。
6. 再次读取，确认值与 `confirmed_value` 一致。
7. 打开 QGroundControl，再次核对参数。
8. 测试不存在的参数名，确认 API 在发送前拒绝。
9. 测试串口被占用时的异常处理。
10. 测试失败后 QGroundControl 是否能重新连接串口，确认串口已经释放。

运行项目自动化测试：

```powershell
cd D:\My-Work\projects\px4_param_tool
D:\My-Softwares\Anaconda\python.exe -m pytest px4_param_tool/tests -q
```

当前 API Demo 已通过项目自动化测试，但真实飞控、固件版本和参数约束仍应以实际硬件验收结果为准。
