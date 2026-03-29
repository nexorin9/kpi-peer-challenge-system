"""
KPI 统计分析引擎
计算科室间 KPI 对比、排名、均值、方差等统计量
"""

from typing import List, Dict, Optional, Tuple
from collections import defaultdict
import statistics

from .data_models import KPIRecord


def calculate_department_stats(kpi_records: List[KPIRecord]) -> Dict[str, Dict[str, Dict[str, float]]]:
    """
    计算每个科室各指标的均值和总和

    返回结构:
    {
        "dept_id": {
            "kpi_name": {
                "mean": float,
                "sum": float,
                "count": int,
                "values": List[float]
            }
        }
    }
    """
    # 按科室和指标分组
    grouped = defaultdict(lambda: defaultdict(list))

    for record in kpi_records:
        grouped[record.dept_id][record.kpi_name].append(record.value)

    # 计算统计量
    result = {}
    for dept_id, kpi_dict in grouped.items():
        result[dept_id] = {}
        for kpi_name, values in kpi_dict.items():
            if values:
                result[dept_id][kpi_name] = {
                    "mean": statistics.mean(values),
                    "sum": sum(values),
                    "count": len(values),
                    "values": values,
                    "min": min(values),
                    "max": max(values)
                }

    return result


def calculate_cross_department_stats(kpi_records: List[KPIRecord], kpi_name: str) -> Dict[str, float]:
    """
    计算所有科室在指定指标上的全院统计量

    返回: {
        "mean": 全院均值,
        "median": 中位数,
        "std": 标准差,
        "min": 最小值,
        "max": 最大值,
        "count": 记录数,
        "dept_count": 科室数
    }
    """
    values = [r.value for r in kpi_records if r.kpi_name == kpi_name]

    if not values:
        return {
            "mean": 0.0,
            "median": 0.0,
            "std": 0.0,
            "min": 0.0,
            "max": 0.0,
            "count": 0,
            "dept_count": 0
        }

    mean_val = statistics.mean(values)
    median_val = statistics.median(values)
    std_val = statistics.stdev(values) if len(values) > 1 else 0.0

    return {
        "mean": mean_val,
        "median": median_val,
        "std": std_val,
        "min": min(values),
        "max": max(values),
        "count": len(values),
        "dept_count": len(values)  # 每个记录代表一个科室的最新值
    }


def rank_departments(kpi_records: List[KPIRecord], kpi_name: str,
                      time_period: Optional[str] = None,
                      higher_is_better: bool = True) -> List[Dict]:
    """
    对科室在指定指标上进行排名

    参数:
        kpi_records: KPI记录列表
        kpi_name: 指标名称
        time_period: 可选，指定时间周期
        higher_is_better: True表示越高越好（如床位使用率），False表示越低越好（如平均住院日）

    返回: [
        {"rank": 1, "dept_id": "dept1", "dept_name": "内科", "value": 95.5, "unit": "%"},
        ...
    ]
    """
    # 筛选指定指标
    filtered = [r for r in kpi_records if r.kpi_name == kpi_name]

    # 如果指定了时间周期，进一步筛选
    if time_period:
        filtered = [r for r in filtered if r.time_period == time_period]

    # 按科室分组，取最新一条记录（或者平均值）
    dept_values = {}
    for record in filtered:
        if record.dept_id not in dept_values:
            dept_values[record.dept_id] = {
                "value": record.value,
                "unit": record.unit,
                "latest_period": record.time_period
            }
        else:
            # 保留最新的记录
            if record.time_period > dept_values[record.dept_id]["latest_period"]:
                dept_values[record.dept_id] = {
                    "value": record.value,
                    "unit": record.unit,
                    "latest_period": record.time_period
                }

    # 转换为列表并排序
    dept_list = [
        {"dept_id": dept_id, "value": data["value"], "unit": data["unit"]}
        for dept_id, data in dept_values.items()
    ]

    if higher_is_better:
        dept_list.sort(key=lambda x: x["value"], reverse=True)
    else:
        dept_list.sort(key=lambda x: x["value"], reverse=False)

    # 添加排名
    result = []
    for i, item in enumerate(dept_list, 1):
        result.append({
            "rank": i,
            "dept_id": item["dept_id"],
            "value": item["value"],
            "unit": item["unit"]
        })

    return result


def calculate_deviation(dept_value: float, mean_value: float) -> float:
    """
    计算科室指标相对于全院均值的偏离度百分比

    公式: (dept_value - mean_value) / mean_value * 100

    返回:
        正数表示高于均值，负数表示低于均值
    """
    if mean_value == 0:
        return 0.0
    return ((dept_value - mean_value) / mean_value) * 100


def calculate_correlation(kpi_records: List[KPIRecord], kpi1: str, kpi2: str,
                          time_period: Optional[str] = None) -> float:
    """
    计算两个指标之间的皮尔逊相关系数

    参数:
        kpi_records: KPI记录列表
        kpi1: 第一个指标名称
        kpi2: 第二个指标名称
        time_period: 可选，指定时间周期

    返回:
        相关系数 (-1 到 1)，0表示无相关性
    """
    # 获取两个指标的数据，按科室匹配
    data1 = {}
    data2 = {}

    filtered = kpi_records
    if time_period:
        filtered = [r for r in kpi_records if r.time_period == time_period]

    for record in filtered:
        if record.kpi_name == kpi1:
            data1[record.dept_id] = record.value
        elif record.kpi_name == kpi2:
            data2[record.dept_id] = record.value

    # 找到共同的科室
    common_depts = set(data1.keys()) & set(data2.keys())

    if len(common_depts) < 2:
        return 0.0

    values1 = [data1[d] for d in common_depts]
    values2 = [data2[d] for d in common_depts]

    # 计算皮尔逊相关系数
    n = len(values1)
    sum1 = sum(values1)
    sum2 = sum(values2)
    sum1_sq = sum(x ** 2 for x in values1)
    sum2_sq = sum(x ** 2 for x in values2)
    p_sum = sum(values1[i] * values2[i] for i in range(n))

    num = p_sum - (sum1 * sum2 / n)
    den = ((sum1_sq - sum1 ** 2 / n) * (sum2_sq - sum2 ** 2 / n)) ** 0.5

    if den == 0:
        return 0.0

    return num / den


def normalize_kpi_value(value: float, mean: float, std: float) -> float:
    """
    使用 Z-score 标准化 KPI 值

    公式: (value - mean) / std

    返回:
        标准化分数，正数表示高于均值，负数表示低于均值
    """
    if std == 0:
        return 0.0
    return (value - mean) / std


def get_top_performers(kpi_records: List[KPIRecord], kpi_name: str, top_n: int = 3,
                       higher_is_better: bool = True) -> List[Dict]:
    """
    获取指定指标排名前N的科室

    参数:
        kpi_records: KPI记录列表
        kpi_name: 指标名称
        top_n: 返回前N名
        higher_is_better: True表示越高越好

    返回: [{"rank": 1, "dept_id": "...", "value": ..., "unit": "..."}, ...]
    """
    ranked = rank_departments(kpi_records, kpi_name, higher_is_better=higher_is_better)
    return ranked[:top_n]


def get_bottom_performers(kpi_records: List[KPIRecord], kpi_name: str, bottom_n: int = 3,
                          higher_is_better: bool = True) -> List[Dict]:
    """
    获取指定指标排名后N的科室

    参数:
        kpi_records: KPI记录列表
        kpi_name: 指标名称
        bottom_n: 返回后N名
        higher_is_better: True表示越高越好

    返回: [{"rank": ..., "dept_id": "...", "value": ..., "unit": "..."}, ...]
    """
    ranked = rank_departments(kpi_records, kpi_name, higher_is_better=higher_is_better)
    return ranked[-bottom_n:] if len(ranked) >= bottom_n else ranked


def calculate_department_composite_score(
    kpi_records: List[KPIRecord],
    dept_id: str,
    kpi_weights: Optional[Dict[str, float]] = None
) -> Dict[str, float]:
    """
    计算科室综合得分（加权平均）

    参数:
        kpi_records: KPI记录列表
        dept_id: 科室ID
        kpi_weights: 指标权重字典，如 {"平均住院日": -1, "床位使用率": 1}
                      正数表示越高越好，负数表示越低越好

    返回: {
        "composite_score": float,
        "normalized_scores": {kpi_name: float},
        "included_kpis": [kpi_names]
    }
    """
    # 获取该科室的所有KPI记录
    dept_records = [r for r in kpi_records if r.dept_id == dept_id]

    if not dept_records:
        return {"composite_score": 0.0, "normalized_scores": {}, "included_kpis": []}

    # 默认权重：正数表示越高越好
    if kpi_weights is None:
        # 根据指标特性设置默认权重
        negative_kpis = ["平均住院日", "术前平均住院日", "药占比", "耗占比", "院内感染率", "平均费用"]
        kpi_weights = {}
        for record in dept_records:
            if record.kpi_name not in kpi_weights:
                if record.kpi_name in negative_kpis:
                    kpi_weights[record.kpi_name] = -1.0
                else:
                    kpi_weights[record.kpi_name] = 1.0

    # 计算每个指标的标准化分数
    normalized_scores = {}
    included_kpis = []

    for record in dept_records:
        kpi_name = record.kpi_name
        if kpi_name in kpi_weights and kpi_name not in normalized_scores:
            # 计算全院统计量
            cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)
            if cross_stats["std"] > 0:
                normalized = normalize_kpi_value(
                    record.value,
                    cross_stats["mean"],
                    cross_stats["std"]
                )
                # 应用权重方向
                normalized_scores[kpi_name] = normalized * kpi_weights[kpi_name]
                included_kpis.append(kpi_name)

    # 计算加权综合得分
    if normalized_scores:
        composite_score = statistics.mean(normalized_scores.values())
    else:
        composite_score = 0.0

    return {
        "composite_score": composite_score,
        "normalized_scores": normalized_scores,
        "included_kpis": included_kpis
    }


def compare_two_departments(
    kpi_records: List[KPIRecord],
    dept1_id: str,
    dept2_id: str,
    time_period: Optional[str] = None
) -> List[Dict]:
    """
    对比两个科室的各项KPI指标

    返回: [
        {
            "kpi_name": "平均住院日",
            "dept1_value": 5.2,
            "dept2_value": 6.1,
            "dept1_deviation": -5.3,
            "dept2_deviation": 10.2,
            "winner": "dept1"
        },
        ...
    ]
    """
    # 筛选两个科室的记录
    dept1_records = {r.kpi_name: r.value for r in kpi_records if r.dept_id == dept1_id}
    dept2_records = {r.kpi_name: r.value for r in kpi_records if r.dept_id == dept2_id}

    if time_period:
        dept1_records = {r.kpi_name: r.value for r in kpi_records
                         if r.dept_id == dept1_id and r.time_period == time_period}
        dept2_records = {r.kpi_name: r.value for r in kpi_records
                         if r.dept_id == dept2_id and r.time_period == time_period}

    # 找到共同的指标
    common_kpis = set(dept1_records.keys()) & set(dept2_records.keys())

    result = []
    for kpi_name in common_kpis:
        v1 = dept1_records[kpi_name]
        v2 = dept2_records[kpi_name]

        # 计算全院均值
        cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)

        dev1 = calculate_deviation(v1, cross_stats["mean"])
        dev2 = calculate_deviation(v2, cross_stats["mean"])

        # 判断胜负（假设越高越好）
        winner = "dept1" if v1 > v2 else "dept2" if v2 > v1 else "tie"

        result.append({
            "kpi_name": kpi_name,
            "dept1_value": v1,
            "dept2_value": v2,
            "dept1_deviation": dev1,
            "dept2_deviation": dev2,
            "winner": winner
        })

    return result