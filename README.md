# PX4 参数配置助手 Demo

这是一个独立的 Python demo，用于离线打开、解析、编辑、保存 PX4/QGroundControl `.params` 文件，也可以通过 MAVLink 一键读取飞控当前参数到软件中。

当前 MAVLink 功能处于阶段 1：只读取飞控参数，不写回飞控。读取后可以继续使用搜索、参数编辑、已修改参数列表、另存为 `.params`、导出差异报告等离线功能。

## 功能

- 读取 QGC 导出的 PX4 `.params` 文件
- 通过 MAVLink 读取飞控当前参数
- 识别 `Stack: PX4 Pro`
- 保留参数的 `Vehicle-Id`、`Component-Id`、`Name`、`Value`、`Type`
- 加载中文白名单参数元数据
- 显示枚举/位掩码参数的语义说明
- 搜索参数名、中文名、分组、说明和枚举含义
- 在左侧展示已修改参数，并可点击回到该参数继续修改
- 校验整数、浮点类型和值范围
- 导出 Markdown 差异报告

## 安装依赖

GUI 需要安装 Qt Python 绑定，推荐优先使用当前环境已经可用的 PyQt5 / PyQt6；也兼容 PySide6。

```powershell
python -m pip install PyQt5
```

MAVLink 读取需要额外安装。串口连接依赖 `pyserial`：

```powershell
python -m pip install pymavlink pyserial
```

## 运行测试

```powershell
cd D:\My-Work\projects\qgroundcontrol
D:\My-Softwares\Anaconda\python.exe -m pytest px4_param_tool/tests -q
```

## 运行 GUI

```powershell
cd D:\My-Work\projects\qgroundcontrol
D:\My-Softwares\Anaconda\python.exe -m px4_param_tool.app.main
```

## MAVLink 一键读取参数

1. 启动 GUI。
2. 选择连接方式：`串口`、`UDP监听` 或 `TCP`。
3. 填写连接地址：
   - 串口：`COM3`、`COM5` 等。
   - UDP SITL/仿真常用：`udpin:0.0.0.0:14550`。
   - TCP 常用：`tcp:127.0.0.1:5760`。
4. 串口连接时设置波特率，常见为 `57600` 或 `115200`。
5. 点击 `读取飞控参数`。
6. 等待进度条完成，软件会把飞控当前参数加载到表格中。

读取完成后，当前数据来源会显示为 `MAVLink`。此阶段不会向飞控写入任何参数。


## MAVLink 一键导入已修改参数

当前导入功能只写入左侧 `已修改参数` 列表中的参数，不会全量写入所有参数。

操作流程：

1. 先通过 `读取飞控参数` 获取飞控当前参数。
2. 在表格中修改需要调整的参数目标值。
3. 确认左侧 `已修改参数` 列表中只包含本次准备写入的参数。
4. 点击 `一键导入`。
5. 在确认窗口中检查即将写入的参数列表。
6. 确认后，软件会逐项发送 MAVLink `PARAM_SET`。
7. 每个参数写入后，软件会等待飞控回传同名 `PARAM_VALUE` 并比对目标值。
8. 写入完成后会弹出结果窗口，显示成功和失败参数。

写入成功的参数会更新为新的当前值，并自动从 `已修改参数` 列表中移除。写入失败的参数会继续保留，方便重新检查和再次导入。
## 值语义说明

枚举/位掩码知识库位于：

```text
px4_param_tool/profiles/px4_enum_map.json
```

例如：

```text
COM_RC_IN_MODE = 1
1 - 仅 MAVLink 手柄 / MAVLink only
```

`SDLOG_PROFILE` 这类 bitmask 参数会显示组合含义，例如：

```text
17 - 默认日志集 + 高频日志
```


