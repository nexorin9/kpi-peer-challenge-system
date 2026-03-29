"""
科室画像生成模块
为每个科室生成多维度 KPI 画像，包括优势/弱势指标、百分位排名、改进建议等
"""

from typing import List, Dict, Optional
from collections import defaultdict
import pandas as pd

from .data_models import KPIRecord, Challenge, Department
from .kpi_analyzer import (
    calculate_cross_department_stats,
    calculate_department_stats,
    rank_departments,
    calculate_deviation,
    normalize_kpi_value
)
from .anomaly_detector import find_significant_deviations


def generate_department_profile(
    dept_id: str,
    kpi_records: List[KPIRecord],
    challenge_history: Optional[List[Challenge]] = None
) -> Dict:
    """
    为指定科室生成多维度 KPI 画像

    参数:
        dept_id: 科室ID
        kpi_records: 所有 KPI 记录列表
        challenge_history: 可选的挑战历史记录列表

    返回:
        {
            "department_id": "D001",
            "total_kpis": 10,
            "kpi_stats": {...},  # 该科室各指标统计
            "strengths": [...],   # 优势指标
            "weaknesses": [...],  # 弱势指标
            "percentile_ranks": {...},  # 各指标百分位
            "challenge_summary": {
                "initiated": 2,
                "received": 1,
                "upheld": 0,
                "rejected": 1
            },
            "composite_score": 0.85,
            "overall_percentile": 75.5,
            "summary": "该科室综合表现良好，在床位使用率和满意率方面表现突出..."
        }
    """
    # 筛选该科室的记录
    dept_records = [r for r in kpi_records if r.dept_id == dept_id]

    if not dept_records:
        return {
            "department_id": dept_id,
            "error": "未找到该科室的KPI记录"
        }

    # 计算该科室各指标的统计数据
    dept_stats = calculate_department_stats(dept_records)

    # 获取优势指标和弱势指标
    strengths = extract_strengths(dept_id, kpi_records)
    weaknesses = extract_weaknesses(dept_id, kpi_records)

    # 计算各指标的百分位排名
    percentile_ranks = {}
    kpi_names = set(r.kpi_name for r in dept_records)
    for kpi_name in kpi_names:
        percentile = calculate_peer_percentile(dept_id, kpi_name, kpi_records)
        percentile_ranks[kpi_name] = percentile

    # 挑战历史摘要
    challenge_summary = {"initiated": 0, "received": 0, "upheld": 0, "rejected": 0, "pending": 0}
    if challenge_history:
        for ch in challenge_history:
            if ch.initiator_dept == dept_id:
                challenge_summary["initiated"] += 1
                if ch.verdict == "upheld":
                    challenge_summary["upheld"] += 1
                elif ch.verdict == "rejected":
                    challenge_summary["rejected"] += 1
                elif ch.verdict == "pending" or ch.verdict is None:
                    challenge_summary["pending"] += 1
            if ch.target_dept == dept_id:
                challenge_summary["received"] += 1

    # 计算综合得分
    all_kpi_names = list(kpi_names)
    total_score = 0
    count = 0
    for kpi_name in all_kpi_names:
        pct = percentile_ranks.get(kpi_name, 50)
        total_score += pct
        count += 1
    composite_score = total_score / count if count > 0 else 0

    # 计算整体百分位（综合得分）
    overall_percentile = composite_score

    # 生成摘要文本
    summary_parts = []
    if strengths:
        top_strength = strengths[0]
        strength_direction = "高于" if top_strength['deviation_percent'] > 0 else "低于"
        summary_parts.append(f"优势指标：{top_strength['kpi_name']}（{strength_direction}均值{abs(top_strength['deviation_percent']):.1f}%）")
    if weaknesses:
        top_weakness = weaknesses[0]
        weakness_direction = "高于" if top_weakness.get("is_above", False) else "低于"
        summary_parts.append(f"弱势指标：{top_weakness['kpi_name']}（{weakness_direction}均值{abs(top_weakness['deviation_percent']):.1f}%）")
    if challenge_summary["initiated"] > 0:
        summary_parts.append(f"累计发起挑战{challenge_summary['initiated']}次")
    if challenge_summary["received"] > 0:
        summary_parts.append(f"累计接收挑战{challenge_summary['received']}次")

    summary = f"该科室综合百分位排名{overall_percentile:.1f}%。" + "。".join(summary_parts) if summary_parts else f"该科室综合百分位排名{overall_percentile:.1f}%。"

    return {
        "department_id": dept_id,
        "total_kpis": len(kpi_names),
        "kpi_stats": dept_stats.get(dept_id, {}),
        "strengths": strengths,
        "weaknesses": weaknesses,
        "percentile_ranks": percentile_ranks,
        "challenge_summary": challenge_summary,
        "composite_score": round(composite_score, 2),
        "overall_percentile": round(overall_percentile, 2),
        "summary": summary
    }


def extract_strengths(dept_id: str, kpi_records: List[KPIRecord]) -> List[Dict]:
    """
    提取科室的优势指标（表现显著高于同类或全院均值的指标）

    参数:
        dept_id: 科室ID
        kpi_records: 所有 KPI 记录列表

    返回:
        [
            {
                "kpi_name": "床位使用率",
                "dept_value": 98.5,
                "mean_value": 85.0,
                "deviation_percent": 15.88,
                "percentile": 85.0,
                "rank": 2,
                "total_depts": 8
            },
            ...
        ]
    """
    strengths = []

    # 筛选该科室的记录
    dept_records = [r for r in kpi_records if r.dept_id == dept_id]

    if not dept_records:
        return strengths

    # 按指标分组，取最新记录
    kpi_latest = {}
    for record in dept_records:
        if record.kpi_name not in kpi_latest:
            kpi_latest[record.kpi_name] = record
        else:
            if record.time_period > kpi_latest[record.kpi_name].time_period:
                kpi_latest[record.kpi_name] = record

    # 定义越高越好的指标
    higher_is_better_kpis = [
        "床位使用率", "满意率", "危急值报告率", "归档率", "床位周转次数"
    ]

    # 定义越低越好的指标
    lower_is_better_kpis = [
        "平均住院日", "术前平均住院日", "药占比", "耗占比", "院内感染率", "平均费用"
    ]

    for kpi_name, record in kpi_latest.items():
        cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)
        mean_val = cross_stats["mean"]

        if mean_val == 0:
            continue

        dept_value = record.value
        deviation_percent = calculate_deviation(dept_value, mean_val)

        # 判断是否显著优于均值
        is_strength = False
        if kpi_name in higher_is_better_kpis:
            # 越高越好的指标，高于均值是优势
            if deviation_percent > 15:
                is_strength = True
        elif kpi_name in lower_is_better_kpis:
            # 越低越好的指标，低于均值是优势
            if deviation_percent < -15:
                is_strength = True

        if is_strength:
            # 计算百分位
            percentile = calculate_peer_percentile(dept_id, kpi_name, kpi_records)

            # 获取排名
            ranked = rank_departments(kpi_records, kpi_name)
            rank = next((r["rank"] for r in ranked if r["dept_id"] == dept_id), 0)
            total_depts = len(ranked)

            strength = {
                "kpi_name": kpi_name,
                "dept_value": dept_value,
                "mean_value": round(mean_val, 2),
                "deviation_percent": round(deviation_percent, 2),
                "percentile": round(percentile, 1),
                "rank": rank,
                "total_depts": total_depts,
                "unit": record.unit
            }
            strengths.append(strength)

    # 按偏离度排序
    strengths.sort(key=lambda x: x["deviation_percent"], reverse=True)

    return strengths


def extract_weaknesses(dept_id: str, kpi_records: List[KPIRecord]) -> List[Dict]:
    """
    提取科室的弱势指标（表现显著低于同类或全院均值的指标）

    参数:
        dept_id: 科室ID
        kpi_records: 所有 KPI 记录列表

    返回:
        [
            {
                "kpi_name": "药占比",
                "dept_value": 45.0,
                "mean_value": 35.0,
                "deviation_percent": -28.57,
                "is_above": True,  # 越低越好的指标，当前值高于均值
                "percentile": 25.0,
                "rank": 6,
                "total_depts": 8
            },
            ...
        ]
    """
    weaknesses = []

    # 筛选该科室的记录
    dept_records = [r for r in kpi_records if r.dept_id == dept_id]

    if not dept_records:
        return weaknesses

    # 按指标分组，取最新记录
    kpi_latest = {}
    for record in dept_records:
        if record.kpi_name not in kpi_latest:
            kpi_latest[record.kpi_name] = record
        else:
            if record.time_period > kpi_latest[record.kpi_name].time_period:
                kpi_latest[record.kpi_name] = record

    # 定义越高越好的指标
    higher_is_better_kpis = [
        "床位使用率", "满意率", "危急值报告率", "归档率", "床位周转次数"
    ]

    # 定义越低越好的指标
    lower_is_better_kpis = [
        "平均住院日", "术前平均住院日", "药占比", "耗占比", "院内感染率", "平均费用"
    ]

    for kpi_name, record in kpi_latest.items():
        cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)
        mean_val = cross_stats["mean"]

        if mean_val == 0:
            continue

        dept_value = record.value
        deviation_percent = calculate_deviation(dept_value, mean_val)

        is_weakness = False
        is_above = deviation_percent > 0

        # 判断是否显著偏离均值
        if abs(deviation_percent) > 15:
            if kpi_name in higher_is_better_kpis:
                # 越高越好的指标，低值是问题
                if deviation_percent < -15:
                    is_weakness = True
            elif kpi_name in lower_is_better_kpis:
                # 越低越好的指标，高值是问题
                if deviation_percent > 15:
                    is_weakness = True

        if is_weakness:
            # 计算百分位
            percentile = calculate_peer_percentile(dept_id, kpi_name, kpi_records)

            # 获取排名
            ranked = rank_departments(kpi_records, kpi_name)
            rank = next((r["rank"] for r in ranked if r["dept_id"] == dept_id), 0)
            total_depts = len(ranked)

            weakness = {
                "kpi_name": kpi_name,
                "dept_value": dept_value,
                "mean_value": round(mean_val, 2),
                "deviation_percent": round(deviation_percent, 2),
                "is_above": is_above,
                "percentile": round(percentile, 1),
                "rank": rank,
                "total_depts": total_depts,
                "unit": record.unit
            }
            weaknesses.append(weakness)

    # 按偏离度排序（按绝对值）
    weaknesses.sort(key=lambda x: abs(x["deviation_percent"]), reverse=True)

    return weaknesses


def calculate_peer_percentile(dept_id: str, kpi_name: str, kpi_records: List[KPIRecord]) -> float:
    """
    计算科室在指定指标上的百分位排名

    参数:
        dept_id: 科室ID
        kpi_name: 指标名称
        kpi_records: 所有 KPI 记录列表

    返回:
        百分位值（0-100），例如 75.0 表示该科室超过了 75% 的同类科室
    """
    # 获取该科室在指定指标上的值
    dept_records = [r for r in kpi_records if r.dept_id == dept_id and r.kpi_name == kpi_name]

    if not dept_records:
        return 0.0

    # 取最新记录
    latest_record = max(dept_records, key=lambda x: x.time_period)
    dept_value = latest_record.value

    # 获取所有科室在该指标上的值
    all_kpi_records = [r for r in kpi_records if r.kpi_name == kpi_name]

    if not all_kpi_records:
        return 0.0

    # 按科室分组，取每个科室的最新值
    dept_latest_values = {}
    for record in all_kpi_records:
        if record.dept_id not in dept_latest_values:
            dept_latest_values[record.dept_id] = record
        else:
            if record.time_period > dept_latest_values[record.dept_id].time_period:
                dept_latest_values[record.dept_id] = record

    all_values = [r.value for r in dept_latest_values.values()]

    if len(all_values) <= 1:
        return 100.0

    # 计算百分位：有多少比例的科室值低于（或等于）该科室
    count_below = sum(1 for v in all_values if v < dept_value)
    count_equal = sum(1 for v in all_values if v == dept_value)

    # 百分位 = (低于该值的数量 + 等于该值的数量的一半) / 总数 * 100
    percentile = (count_below + count_equal * 0.5) / len(all_values) * 100

    return round(percentile, 1)


def generate_improvement_suggestions(dept_id: str, kpi_records: List[KPIRecord]) -> List[str]:
    """
    为科室生成 KPI 改进建议

    参数:
        dept_id: 科室ID
        kpi_records: 所有 KPI 记录列表

    返回:
        [
            "药占比（当前45%，均值35%）偏高，建议加强成本管控，优先考虑药品集采品种",
            "平均住院日（当前7.5天，均值6.2天）有优化空间，建议优化诊疗流程",
            ...
        ]
    """
    suggestions = []

    # 筛选该科室的记录
    dept_records = [r for r in kpi_records if r.dept_id == dept_id]

    if not dept_records:
        return suggestions

    # 获取弱势指标
    weaknesses = extract_weaknesses(dept_id, kpi_records)

    # 定义越低越好的指标（这些指标高值是问题）
    lower_is_better_kpis = [
        "平均住院日", "术前平均住院日", "药占比", "耗占比", "院内感染率", "平均费用"
    ]

    for weakness in weaknesses:
        kpi_name = weakness["kpi_name"]
        dept_value = weakness["dept_value"]
        mean_value = weakness["mean_value"]
        deviation = weakness["deviation_percent"]
        unit = weakness.get("unit", "")

        if kpi_name == "药占比":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏高{abs(deviation):.1f}%，建议加强成本管控，优先考虑药品集采品种"
            )
        elif kpi_name == "耗占比":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏高{abs(deviation):.1f}%，建议优化耗材使用结构，推广国产替代品种"
            )
        elif kpi_name == "平均住院日":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"有优化空间，建议优化诊疗流程，增加日间手术占比"
            )
        elif kpi_name == "术前平均住院日":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"有优化空间，建议完善预住院流程，加快术前检查节奏"
            )
        elif kpi_name == "院内感染率":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏高{abs(deviation):.1f}%，建议加强感控措施，落实手卫生规范"
            )
        elif kpi_name == "平均费用":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏高{abs(deviation):.1f}%，建议合理检查用药，避免过度医疗"
            )
        elif kpi_name == "满意率":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏低{abs(deviation):.1f}%，建议提升服务质量，改善患者就医体验"
            )
        elif kpi_name == "危急值报告率":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏低{abs(deviation):.1f}%，建议加强危急值管理培训，确保报告及时性"
            )
        elif kpi_name == "归档率":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏低{abs(deviation):.1f}%，建议加快病历书写与归档流程"
            )
        elif kpi_name == "床位使用率":
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"偏低{abs(deviation):.1f}%，建议优化床位调配，提高病床周转效率"
            )
        else:
            # 通用建议
            direction = "偏高" if weakness["is_above"] else "偏低"
            suggestions.append(
                f"{kpi_name}（当前{dept_value}{unit}，均值{mean_value}{unit}）"
                f"{direction}{abs(deviation):.1f}%，建议针对性改进"
            )

    return suggestions


def get_department_comparison_matrix(
    dept_ids: List[str],
    kpi_names: List[str],
    kpi_records: List[KPIRecord]
) -> pd.DataFrame:
    """
    生成多科室多指标的对比矩阵

    参数:
        dept_ids: 科室ID列表
        kpi_names: 指标名称列表
        kpi_records: 所有 KPI 记录列表

    返回:
        DataFrame，列为科室ID，行为指标名称，值为偏离度百分比
    """
    # 存储结果
    result = {kpi_name: {} for kpi_name in kpi_names}

    for kpi_name in kpi_names:
        # 计算全院统计量
        cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)
        mean_val = cross_stats["mean"]

        for dept_id in dept_ids:
            # 获取该科室该指标的最新值
            dept_kpi = [r for r in kpi_records if r.dept_id == dept_id and r.kpi_name == kpi_name]

            if not dept_kpi:
                result[kpi_name][dept_id] = None
                continue

            latest = max(dept_kpi, key=lambda x: x.time_period)

            if mean_val == 0:
                result[kpi_name][dept_id] = 0.0
            else:
                deviation = calculate_deviation(latest.value, mean_val)
                result[kpi_name][dept_id] = round(deviation, 2)

    # 转换为 DataFrame
    df = pd.DataFrame(result)
    df.index.name = "科室"

    return df
