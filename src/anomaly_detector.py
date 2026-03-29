"""
KPI 异常检测模块
检测科室 KPI 的异常值和可疑偏离
"""

from typing import List, Dict, Optional, Tuple
from collections import defaultdict
import statistics

from .data_models import KPIRecord
from .kpi_analyzer import calculate_cross_department_stats, calculate_deviation, normalize_kpi_value


def detect_outliers_by_zscore(values: List[float], threshold: float = 2.0) -> List[int]:
    """
    使用 Z-score 方法检测异常值

    参数:
        values: 数值列表
        threshold: Z-score 阈值，默认 2.0（超过2个标准差视为异常）

    返回:
        异常值的索引列表
    """
    if len(values) < 3:
        return []

    mean_val = statistics.mean(values)
    std_val = statistics.stdev(values)

    if std_val == 0:
        return []

    outlier_indices = []
    for i, value in enumerate(values):
        z_score = abs((value - mean_val) / std_val)
        if z_score > threshold:
            outlier_indices.append(i)

    return outlier_indices


def detect_outliers_by_iqr(values: List[float]) -> List[int]:
    """
    使用 IQR（四分位距）方法检测异常值

    参数:
        values: 数值列表

    返回:
        异常值的索引列表
    """
    if len(values) < 4:
        return []

    sorted_values = sorted(values)
    n = len(sorted_values)

    # 计算四分位数
    q1_index = n // 4
    q3_index = 3 * n // 4

    q1 = sorted_values[q1_index]
    q3 = sorted_values[q3_index]
    iqr = q3 - q1

    # 计算上下界
    lower_bound = q1 - 1.5 * iqr
    upper_bound = q3 + 1.5 * iqr

    # 找出异常值索引
    outlier_indices = []
    for i, value in enumerate(values):
        if value < lower_bound or value > upper_bound:
            outlier_indices.append(i)

    return outlier_indices


def find_significant_deviations(
    dept_kpi: List[KPIRecord],
    all_kpis: List[KPIRecord],
    threshold: float = 0.3
) -> List[Dict]:
    """
    检测科室 KPI 相对于全院的显著偏离

    参数:
        dept_kpi: 该科室的 KPI 记录列表
        all_kpis: 所有科室的 KPI 记录列表
        threshold: 偏离度阈值（百分比），默认 30%

    返回:
        [
            {
                "kpi_name": "床位使用率",
                "dept_value": 98.5,
                "mean_value": 85.0,
                "deviation_percent": 15.88,
                "is_above": true,
                "severity": "high"  # high/medium/low
            },
            ...
        ]
    """
    deviations = []

    # 按指标分组该科室的 KPI
    dept_kpi_dict = {}
    for record in dept_kpi:
        if record.kpi_name not in dept_kpi_dict:
            dept_kpi_dict[record.kpi_name] = {
                "value": record.value,
                "unit": record.unit,
                "time_period": record.time_period
            }

    # 对每个指标计算偏离度
    for kpi_name, dept_data in dept_kpi_dict.items():
        cross_stats = calculate_cross_department_stats(all_kpis, kpi_name)

        if cross_stats["mean"] == 0:
            continue

        dept_value = dept_data["value"]
        mean_value = cross_stats["mean"]
        deviation_percent = calculate_deviation(dept_value, mean_value)

        # 检查是否超过阈值
        if abs(deviation_percent) >= threshold * 100:
            # 判断严重程度
            abs_deviation = abs(deviation_percent)
            if abs_deviation >= 50:
                severity = "high"
            elif abs_deviation >= 35:
                severity = "medium"
            else:
                severity = "low"

            deviations.append({
                "kpi_name": kpi_name,
                "dept_value": dept_value,
                "mean_value": round(mean_value, 2),
                "std_value": round(cross_stats["std"], 2),
                "deviation_percent": round(deviation_percent, 2),
                "is_above": deviation_percent > 0,
                "severity": severity,
                "unit": dept_data["unit"],
                "time_period": dept_data["time_period"]
            })

    # 按严重程度排序
    severity_order = {"high": 0, "medium": 1, "low": 2}
    deviations.sort(key=lambda x: severity_order[x["severity"]])

    return deviations


def detect_trend_anomaly(kpi_time_series: List[float]) -> bool:
    """
    检测 KPI 时间序列的趋势异常

    参数:
        kpi_time_series: 按时间排序的 KPI 值列表（从早到晚）

    返回:
        True 表示检测到趋势异常（如持续上升或下降）
    """
    if len(kpi_time_series) < 3:
        return False

    # 计算相邻差值
    diffs = []
    for i in range(1, len(kpi_time_series)):
        diffs.append(kpi_time_series[i] - kpi_time_series[i - 1])

    # 检查是否全为正（持续上升）或全为负（持续下降）
    all_positive = all(d > 0 for d in diffs)
    all_negative = all(d < 0 for d in diffs)

    if all_positive or all_negative:
        # 计算变化的标准差相对于均值的比例
        std_val = statistics.stdev(kpi_time_series) if len(kpi_time_series) > 1 else 0
        mean_val = statistics.mean(kpi_time_series)

        # 如果标准差相对于均值的比例小于10%，说明趋势很稳定
        # 同时检查趋势方向是否一致
        if std_val > 0:
            cv = std_val / abs(mean_val) if mean_val != 0 else 0
            # 如果变异系数小（<0.1），说明值比较稳定，此时持续上升/下降就是异常
            if cv < 0.1:
                return True
            # 或者检查是否所有变化都朝同一方向，且平均变化幅度大于标准差
            avg_change = statistics.mean([abs(d) for d in diffs])
            if avg_change > std_val:
                return True

    return False


def detect_seasonal_anomaly(kpi_time_series: List[float], expected_pattern: List[float]) -> bool:
    """
    检测季节性异常（与预期模式偏离）

    参数:
        kpi_time_series: 按时间排序的 KPI 值列表
        expected_pattern: 预期的季节性模式（归一化的比例值）

    返回:
        True 表示与预期季节性模式显著偏离
    """
    if len(kpi_time_series) < len(expected_pattern):
        return False

    # 计算实际值的总和对预期模式进行归一化
    total = sum(kpi_time_series)
    if total == 0:
        return False

    # 计算实际比例
    actual_pattern = [v / total for v in kpi_time_series[:len(expected_pattern)]]

    # 计算比例差异
    total_diff = sum(abs(actual_pattern[i] - expected_pattern[i]) for i in range(len(expected_pattern)))

    # 如果总差异超过0.3，认为是季节性异常
    return total_diff > 0.3


def generate_anomaly_report(
    department_id: str,
    kpi_records: List[KPIRecord],
    deviation_threshold: float = 0.3
) -> Dict:
    """
    生成科室 KPI 异常摘要报告

    参数:
        department_id: 科室ID
        kpi_records: 所有 KPI 记录列表
        deviation_threshold: 偏离度阈值

    返回:
        {
            "department_id": "D001",
            "total_kpis": 10,
            "anomaly_count": 3,
            "anomalies": [
                {
                    "kpi_name": "床位使用率",
                    "anomaly_type": "deviation",
                    "details": {...}
                },
                ...
            ],
            "time_series_anomalies": [
                {
                    "kpi_name": "满意率",
                    "is_trend_anomaly": true
                },
                ...
            ],
            "zscore_outliers": {
                "床位使用率": [0, 2]  # 索引列表
            },
            "iqr_outliers": {
                "药占比": [1]
            },
            "summary": "该科室在3项指标上存在显著异常..."
        }
    """
    # 筛选该科室的记录
    dept_records = [r for r in kpi_records if r.dept_id == department_id]

    if not dept_records:
        return {
            "department_id": department_id,
            "error": "未找到该科室的KPI记录"
        }

    # 按指标分组
    kpi_by_name = defaultdict(list)
    for record in dept_records:
        kpi_by_name[record.kpi_name].append(record)

    anomalies = []
    time_series_anomalies = []
    zscore_outliers = {}
    iqr_outliers = {}

    # 检测每个指标的异常
    for kpi_name, records in kpi_by_name.items():
        # 按时间排序
        records.sort(key=lambda x: x.time_period)
        values = [r.value for r in records]

        # Z-score 异常检测
        zscore_indices = detect_outliers_by_zscore(values, threshold=2.0)
        if zscore_indices:
            zscore_outliers[kpi_name] = zscore_indices

        # IQR 异常检测
        iqr_indices = detect_outliers_by_iqr(values)
        if iqr_indices:
            iqr_outliers[kpi_name] = iqr_indices

        # 趋势异常检测
        if detect_trend_anomaly(values):
            time_series_anomalies.append({
                "kpi_name": kpi_name,
                "is_trend_anomaly": True,
                "values": values
            })

        # 显著偏离检测（使用最新数据）
        latest_records = {}
        for r in records:
            if r.time_period not in latest_records or r.time_period > latest_records[r.time_period].time_period:
                latest_records[r.time_period] = r

        # 取最新的记录进行偏离检测
        if latest_records:
            latest_record = max(latest_records.values(), key=lambda x: x.time_period)
            dept_kpi = [latest_record]
            deviations = find_significant_deviations(dept_kpi, kpi_records, deviation_threshold)

            for dev in deviations:
                anomalies.append({
                    "kpi_name": kpi_name,
                    "anomaly_type": "deviation",
                    "details": dev
                })

    # 生成摘要文本
    anomaly_count = len(anomalies) + len(time_series_anomalies)
    total_kpis = len(kpi_by_name)

    if anomaly_count == 0:
        summary = f"该科室（{department_id}）KPI表现正常，未检测到显著异常。"
    elif anomaly_count == 1:
        summary = f"该科室（{department_id}）在1项指标上存在异常，建议关注。"
    else:
        summary = f"该科室（{department_id}）在{anomaly_count}项指标上存在异常，建议重点关注。"

    return {
        "department_id": department_id,
        "total_kpis": total_kpis,
        "anomaly_count": anomaly_count,
        "anomalies": anomalies,
        "time_series_anomalies": time_series_anomalies,
        "zscore_outliers": zscore_outliers,
        "iqr_outliers": iqr_outliers,
        "summary": summary
    }


def get_challenge_opportunities(
    kpi_records: List[KPIRecord],
    deviation_threshold: float = 0.3
) -> List[Dict]:
    """
    生成可挑战的 KPI 异常项

    参数:
        kpi_records: 所有 KPI 记录列表
        deviation_threshold: 偏离度阈值

    返回:
        [
            {
                "target_dept_id": "D006",
                "target_dept_name": "ICU",
                "kpi_name": "院内感染率",
                "dept_value": 3.5,
                "mean_value": 0.9,
                "deviation_percent": 288.89,
                "severity": "high",
                "challenge_rationale": "ICU科室院内感染率显著高于全院平均水平289%，建议核实数据或改善感控措施"
            },
            ...
        ]
    """
    opportunities = []

    # 获取所有科室ID
    dept_ids = set(r.dept_id for r in kpi_records)

    # 对每个科室生成异常报告
    for dept_id in dept_ids:
        report = generate_anomaly_report(dept_id, kpi_records, deviation_threshold)

        if "error" in report:
            continue

        # 分析异常项，找出可挑战的机会
        for anomaly in report.get("anomalies", []):
            details = anomaly["details"]

            # 只关注偏离过高的（高于均值，而非低于均值）
            # 根据指标类型判断方向
            lower_is_better_kpis = ["平均住院日", "术前平均住院日", "药占比", "耗占比", "院内感染率", "平均费用"]

            if details["kpi_name"] in lower_is_better_kpis:
                # 越低越好的指标，高值是问题
                if details["is_above"]:
                    severity = details["severity"]
                    opportunities.append({
                        "target_dept_id": dept_id,
                        "kpi_name": details["kpi_name"],
                        "dept_value": details["dept_value"],
                        "mean_value": details["mean_value"],
                        "deviation_percent": details["deviation_percent"],
                        "severity": severity,
                        "direction": "above_mean",
                        "unit": details.get("unit", "")
                    })
            else:
                # 越高越好的指标，低值是问题
                if not details["is_above"]:
                    severity = details["severity"]
                    opportunities.append({
                        "target_dept_id": dept_id,
                        "kpi_name": details["kpi_name"],
                        "dept_value": details["dept_value"],
                        "mean_value": details["mean_value"],
                        "deviation_percent": details["deviation_percent"],
                        "severity": severity,
                        "direction": "below_mean",
                        "unit": details.get("unit", "")
                    })

    # 按严重程度排序
    severity_order = {"high": 0, "medium": 1, "low": 2}
    opportunities.sort(key=lambda x: severity_order[x["severity"]])

    return opportunities


def detect_data_quality_issues(kpi_records: List[KPIRecord]) -> List[Dict]:
    """
    检测数据质量问题

    参数:
        kpi_records: KPI 记录列表

    返回:
        [
            {
                "issue_type": "zero_value",
                "dept_id": "D007",
                "kpi_name": "平均住院日",
                "value": 0,
                "time_period": "2024-01",
                "description": "手术室平均住院日为0，可能表示数据缺失或不适用"
            },
            ...
        ]
    """
    issues = []

    for record in kpi_records:
        issue = None
        description = ""

        # 检测零值（对某些指标可能正常）
        if record.value == 0:
            # 手术室和门诊部的平均住院日为0可能是正常的
            if record.kpi_name in ["平均住院日", "术前平均住院日"]:
                if record.dept_id not in ["D007", "D008"]:
                    description = f"{record.dept_id}的{record.kpi_name}为0，可能表示数据缺失"
                    issue = "zero_value"
            else:
                description = f"{record.dept_id}的{record.kpi_name}为0，可能表示数据异常"
                issue = "zero_value"

        # 检测异常高的值
        if issue is None and record.value > 0:
            cross_stats = calculate_cross_department_stats(kpi_records, record.kpi_name)
            if cross_stats["std"] > 0:
                z_score = abs(normalize_kpi_value(record.value, cross_stats["mean"], cross_stats["std"]))
                if z_score > 3:
                    description = f"{record.dept_id}的{record.kpi_name}值异常高（Z-score: {z_score:.2f}）"
                    issue = "extreme_high"

        if issue:
            issues.append({
                "issue_type": issue,
                "dept_id": record.dept_id,
                "kpi_name": record.kpi_name,
                "value": record.value,
                "time_period": record.time_period,
                "description": description
            })

    return issues
