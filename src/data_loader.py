"""
KPI 数据导入模块
支持 CSV 和 Excel 格式的 KPI 数据导入
"""

import csv
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import re

import pandas as pd

try:
    from .data_models import KPIRecord
except ImportError:
    from data_models import KPIRecord


# 列名映射表（支持多种常见命名）
COLUMN_MAPPINGS = {
    "dept_id": ["科室ID", "科室编号", "部门ID", "部门编号", "科室代码", "dept_id", "dept", "department_id"],
    "kpi_name": ["指标名称", "KPI名称", "指标名", "kpi_name", "kpi", "indicator", "metric"],
    "value": ["指标值", "数值", "值", "value", "val", "kpi_value"],
    "unit": ["单位", "unit", "单位名称"],
    "time_period": ["时间周期", "期间", "月份", "年月", "统计周期", "time_period", "period", "month", "date"]
}


def _find_column(df: pd.DataFrame, field_name: str) -> Optional[str]:
    """自动查找匹配的列名"""
    possible_names = COLUMN_MAPPINGS.get(field_name, [])
    for col in df.columns:
        col_clean = col.strip()
        if col_clean in possible_names:
            return col
        # 模糊匹配
        for possible in possible_names:
            if possible in col_clean or col_clean in possible:
                return col
    return None


def _parse_time_period(value: str) -> str:
    """解析时间周期字符串，返回标准格式"""
    if not value:
        return ""

    value = str(value).strip()

    # 已经是标准格式（如 2024-01, 2024/01, 2024年01月）
    if re.match(r"^\d{4}[-/年]\d{1,2}$", value):
        value = re.sub(r"[年/]", "-", value)
        if value.startswith("-"):
            value = "0" + value
        return value

    # 只有年月（如 202401）
    if re.match(r"^\d{6}$", value):
        return f"{value[:4]}-{value[4:]}"

    # 只有月份（如 01）
    if re.match(r"^\d{1,2}$", value) and len(value) <= 2:
        return value

    return value


def _clean_value(val) -> Tuple[Optional[float], Optional[str]]:
    """清理数值，处理 NaN、空格、异常值"""
    if val is None:
        return None, "值为空"

    if isinstance(val, (int, float)):
        if pd.isna(val):
            return None, "值为NaN"
        return float(val), None

    val_str = str(val).strip()

    if not val_str:
        return None, "值为空字符串"

    # 移除逗号、空格等
    val_str = val_str.replace(",", "").replace(" ", "")

    # 处理百分比
    if "%" in val_str:
        val_str = val_str.replace("%", "")
        try:
            return float(val_str), None
        except ValueError:
            return None, f"无效的百分比值: {val}"

    # 处理带单位的数值（如 "123.45元"）
    match = re.match(r"^([-+]?[\d.]+)", val_str)
    if match:
        try:
            return float(match.group(1)), None
        except ValueError:
            return None, f"无效数值: {val}"

    try:
        return float(val_str), None
    except ValueError:
        return None, f"无法解析数值: {val}"


def load_kpi_from_csv(csv_path: str) -> List[KPIRecord]:
    """
    从 CSV 文件加载 KPI 数据

    Args:
        csv_path: CSV 文件路径

    Returns:
        List[KPIRecord]: KPI 记录列表

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 数据格式错误
    """
    records = []

    # 读取 CSV
    df = pd.read_csv(csv_path, encoding="utf-8-sig")

    if df.empty:
        return records

    # 自动检测列名映射
    dept_col = _find_column(df, "dept_id")
    kpi_col = _find_column(df, "kpi_name")
    value_col = _find_column(df, "value")
    unit_col = _find_column(df, "unit")
    time_col = _find_column(df, "time_period")

    if not dept_col:
        raise ValueError(f"未找到科室ID列，可选列名: {df.columns.tolist()}")
    if not kpi_col:
        raise ValueError(f"未找到指标名称列，可选列名: {df.columns.tolist()}")
    if not value_col:
        raise ValueError(f"未找到指标值列，可选列名: {df.columns.tolist()}")
    if not time_col:
        raise ValueError(f"未找到时间周期列，可选列名: {df.columns.tolist()}")

    # 解析每行数据
    for idx, row in df.iterrows():
        dept_id = str(row[dept_col]).strip() if pd.notna(row[dept_col]) else ""
        kpi_name = str(row[kpi_col]).strip() if pd.notna(row[kpi_col]) else ""
        value_raw = row[value_col]
        unit = str(row[unit_col]).strip() if pd.notna(row[unit_col]) else "" if unit_col else ""
        time_period = _parse_time_period(row[time_col]) if pd.notna(row[time_col]) else ""

        # 跳过空行
        if not dept_id and not kpi_name:
            continue

        # 清理数值
        value, error = _clean_value(value_raw)
        if error and not dept_id:
            continue  # 跳过无效行

        record = KPIRecord(
            dept_id=dept_id,
            kpi_name=kpi_name,
            value=value if value is not None else 0.0,
            unit=unit,
            time_period=time_period
        )

        # 验证
        errors = record.validate()
        if not errors:
            records.append(record)

    return records


def load_kpi_from_excel(excel_path: str, sheet_name: Optional[str] = None) -> List[KPIRecord]:
    """
    从 Excel 文件加载 KPI 数据

    Args:
        excel_path: Excel 文件路径
        sheet_name: 工作表名称（默认第一个）

    Returns:
        List[KPIRecord]: KPI 记录列表

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 数据格式错误
    """
    records = []

    # 读取 Excel
    if sheet_name:
        df = pd.read_excel(excel_path, sheet_name=sheet_name, engine="openpyxl")
    else:
        df = pd.read_excel(excel_path, engine="openpyxl")

    if df.empty:
        return records

    # 自动检测列名映射
    dept_col = _find_column(df, "dept_id")
    kpi_col = _find_column(df, "kpi_name")
    value_col = _find_column(df, "value")
    unit_col = _find_column(df, "unit")
    time_col = _find_column(df, "time_period")

    if not dept_col:
        raise ValueError(f"未找到科室ID列，可选列名: {df.columns.tolist()}")
    if not kpi_col:
        raise ValueError(f"未找到指标名称列，可选列名: {df.columns.tolist()}")
    if not value_col:
        raise ValueError(f"未找到指标值列，可选列名: {df.columns.tolist()}")
    if not time_col:
        raise ValueError(f"未找到时间周期列，可选列名: {df.columns.tolist()}")

    # 解析每行数据
    for idx, row in df.iterrows():
        dept_id = str(row[dept_col]).strip() if pd.notna(row[dept_col]) else ""
        kpi_name = str(row[kpi_col]).strip() if pd.notna(row[kpi_col]) else ""
        value_raw = row[value_col]
        unit = str(row[unit_col]).strip() if pd.notna(row[unit_col]) else "" if unit_col else ""
        time_period = _parse_time_period(row[time_col]) if pd.notna(row[time_col]) else ""

        # 跳过空行
        if not dept_id and not kpi_name:
            continue

        # 清理数值
        value, error = _clean_value(value_raw)
        if error and not dept_id:
            continue  # 跳过无效行

        record = KPIRecord(
            dept_id=dept_id,
            kpi_name=kpi_name,
            value=value if value is not None else 0.0,
            unit=unit,
            time_period=time_period
        )

        # 验证
        errors = record.validate()
        if not errors:
            records.append(record)

    return records


def load_kpi_auto(file_path: str) -> List[KPIRecord]:
    """
    自动识别文件格式并加载 KPI 数据

    Args:
        file_path: 文件路径（自动根据扩展名判断格式）

    Returns:
        List[KPIRecord]: KPI 记录列表
    """
    file_path_lower = file_path.lower()

    if file_path_lower.endswith(".csv"):
        return load_kpi_from_csv(file_path)
    elif file_path_lower.endswith((".xlsx", ".xls")):
        return load_kpi_from_excel(file_path)
    else:
        raise ValueError(f"不支持的文件格式: {file_path}，仅支持 .csv 和 .xlsx")