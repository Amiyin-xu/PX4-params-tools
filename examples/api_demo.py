from __future__ import annotations

import argparse
from collections.abc import Sequence

from px4_param_tool.api import PX4ApiError, PX4ParamClient


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read and write PX4 parameters through the Python API")
    parser.add_argument("--port", required=True, help="Serial port, for example COM3")
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument("--show", action="append", default=[], metavar="NAME", help="Display a parameter after reading")
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="Write a parameter; may be repeated")
    parser.add_argument("--yes", action="store_true", help="Skip the write confirmation prompt")
    args = parser.parse_args(argv)

    try:
        targets = _parse_targets(args.set)
        client = PX4ParamClient(args.port, args.baudrate)
        params = client.read_all_params(progress=_print_progress)
        print(f"\n读取完成：{len(params)} 个参数")

        for name in args.show:
            param = client.get_param(name)
            print(f"{param.name} = {param.value} (MAVLink type {param.mav_type})")

        if not targets:
            return 0

        print("\n即将写入：")
        for name, target in targets.items():
            current = client.get_param(name)
            print(f"  {name}: {current.value} -> {target}")
        if not args.yes and input("确认写入？请输入 y 继续：").strip().lower() != "y":
            print("已取消。")
            return 0

        result = client.write_params(targets, progress=_print_progress)
        print(f"\n写入完成：成功 {result.succeeded}，失败 {result.failed}")
        for item in result.results:
            confirmed = item.confirmed_value if item.confirmed_value is not None else "未确认"
            print(f"  {item.name}: {item.status}, 飞控回传={confirmed}, {item.message}")
        return 0 if result.success else 2
    except (PX4ApiError, ValueError) as exc:
        print(f"操作失败：{exc}")
        return 1


def _parse_targets(items: Sequence[str]) -> dict[str, str]:
    targets: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"写入参数格式应为 NAME=VALUE：{item}")
        name, value = item.split("=", 1)
        if not name.strip() or not value.strip():
            raise ValueError(f"写入参数格式应为 NAME=VALUE：{item}")
        targets[name.strip()] = value.strip()
    return targets


def _print_progress(current: int, total: int, message: str) -> None:
    count = f"{current}/{total}" if total else str(current)
    print(f"[{count}] {message}")


if __name__ == "__main__":
    raise SystemExit(main())
