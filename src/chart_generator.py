"""
KPI 可视化图表生成器
生成各类 KPI 可视化图表（柱状图、雷达图、趋势图、热力图等）
"""

import os
from pathlib import Path
from typing import List, Dict, Optional
import numpy as np

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib import font_manager
import pandas as pd

try:
    from .data_models import KPIRecord, Challenge
except ImportError:
    from data_models import KPIRecord, Challenge


# 设置中文字体
def _get_chinese_font():
    """获取可用的中文字体"""
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",   # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
        "C:/Windows/Fonts/simsun.ttc",  # 宋体
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            return font_manager.FontProperties(fname=fp)
    return None


_CHINESE_FONT = _get_chinese_font()


def _ensure_reports_dir(output_path: str) -> str:
    """确保输出目录存在，返回完整路径"""
    full_path = os.path.abspath(output_path)
    Path(full_path).parent.mkdir(parents=True, exist_ok=True)
    return full_path


def plot_kpi_bar_chart(
    kpi_records: List[KPIRecord],
    kpi_name: str,
    output_path: str,
    time_period: Optional[str] = None,
    title: Optional[str] = None,
    higher_is_better: bool = True
) -> str:
    """
    生成科室KPI柱状图

    参数:
        kpi_records: KPI记录列表
        kpi_name: 指标名称
        output_path: 输出文件路径
        time_period: 可选，指定时间周期
        title: 可选，自定义标题
        higher_is_better: True表示越高越好（影响颜色）

    返回:
        str: 输出文件路径
    """
    # 筛选指定指标
    filtered = [r for r in kpi_records if r.kpi_name == kpi_name]
    if time_period:
        filtered = [r for r in filtered if r.time_period == time_period]

    if not filtered:
        return output_path

    # 按科室聚合（取最新）
    dept_values = {}
    for record in filtered:
        if record.dept_id not in dept_values:
            dept_values[record.dept_id] = {
                "value": record.value,
                "unit": record.unit,
                "period": record.time_period
            }
        else:
            if record.time_period > dept_values[record.dept_id]["period"]:
                dept_values[record.dept_id] = {
                    "value": record.value,
                    "unit": record.unit,
                    "period": record.time_period
                }

    if not dept_values:
        return output_path

    # 计算全院均值
    values = [v["value"] for v in dept_values.values()]
    mean_val = sum(values) / len(values)

    # 排序
    sorted_depts = sorted(dept_values.items(), key=lambda x: x[1]["value"], reverse=higher_is_better)
    dept_ids = [d[0] for d in sorted_depts]
    dept_values_list = [d[1]["value"] for d in sorted_depts]
    unit = list(dept_values.values())[0]["unit"]

    # 颜色：好于均值用绿色，差于均值用红色
    colors = []
    for v in dept_values_list:
        if higher_is_better:
            colors.append('#2ecc71' if v >= mean_val else '#e74c3c')
        else:
            colors.append('#2ecc71' if v <= mean_val else '#e74c3c')

    fig, ax = plt.subplots(figsize=(12, 6))

    bars = ax.bar(range(len(dept_ids)), dept_values_list, color=colors, edgecolor='white', linewidth=0.5)

    # 添加均值参考线
    ax.axhline(y=mean_val, color='#3498db', linestyle='--', linewidth=2, label=f'全院均值: {mean_val:.2f}{unit}')

    ax.set_xticks(range(len(dept_ids)))
    ax.set_xticklabels(dept_ids, rotation=45, ha='right')

    if title:
        ax.set_title(title, fontproperties=_CHINESE_FONT, fontsize=14, pad=15)
    else:
        period_str = f" ({time_period})" if time_period else ""
        ax.set_title(f'{kpi_name} 科室对比 {period_str}', fontproperties=_CHINESE_FONT, fontsize=14, pad=15)

    ax.set_ylabel(f'{kpi_name} ({unit})', fontproperties=_CHINESE_FONT)
    ax.set_xlabel('科室', fontproperties=_CHINESE_FONT)

    # 在柱子上标注数值
    for i, (bar, val) in enumerate(zip(bars, dept_values_list)):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + mean_val * 0.01,
                f'{val:.2f}', ha='center', va='bottom', fontsize=9)

    # 图例
    better_patch = mpatches.Patch(color='#2ecc71', label='优于均值' if higher_is_better else '优于均值(低)')
    worse_patch = mpatches.Patch(color='#e74c3c', label='劣于均值' if higher_is_better else '劣于均值(低)')
    mean_patch = plt.Line2D([0], [0], color='#3498db', linestyle='--', linewidth=2, label=f'全院均值')
    ax.legend(handles=[better_patch, worse_patch, mean_patch], loc='upper right', prop=_CHINESE_FONT)

    plt.tight_layout()

    full_path = _ensure_reports_dir(output_path)
    plt.savefig(full_path, dpi=150, bbox_inches='tight')
    plt.close(fig)

    return full_path


def plot_kpi_radar_chart(
    dept_id: str,
    kpi_records: List[KPIRecord],
    output_path: str,
    time_period: Optional[str] = None,
    title: Optional[str] = None
) -> str:
    """
    生成科室KPI雷达图

    参数:
        dept_id: 科室ID
        kpi_records: KPI记录列表
        output_path: 输出文件路径
        time_period: 可选，指定时间周期
        title: 可选，自定义标题

    返回:
        str: 输出文件路径
    """
    # 筛选该科室的记录
    filtered = [r for r in kpi_records if r.dept_id == dept_id]
    if time_period:
        filtered = [r for r in filtered if r.time_period == time_period]

    if not filtered:
        return output_path

    # 获取所有指标
    kpi_names = list(set(r.kpi_name for r in filtered))
    kpi_names.sort()

    # 过滤掉不适合雷达图的指标（如门诊部的"平均住院日"为0）
    valid_records = {}
    for record in filtered:
        if record.kpi_name not in valid_records or (time_period and record.time_period == time_period):
            valid_records[record.kpi_name] = record

    kpi_names = [k for k in kpi_names if k in valid_records and valid_records[k].value != 0]

    if len(kpi_names) < 3:
        return output_path

    # 计算全院各指标均值用于归一化
    try:
        from .kpi_analyzer import calculate_cross_department_stats
    except ImportError:
        from kpi_analyzer import calculate_cross_department_stats
    normalized_values = []

    for kpi_name in kpi_names:
        cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)
        dept_record = valid_records.get(kpi_name)
        if dept_record and cross_stats['std'] > 0:
            # 归一化到0-1范围
            normalized = (dept_record.value - cross_stats['min']) / (cross_stats['max'] - cross_stats['min'])
            normalized = max(0, min(1, normalized))
        elif dept_record:
            normalized = 0.5
        else:
            normalized = 0
        normalized_values.append(normalized)

    # 雷达图
    n = len(kpi_names)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    normalized_values = normalized_values + [normalized_values[0]]
    angles = angles + [angles[0]]

    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(polar=True))

    ax.plot(angles, normalized_values, 'o-', linewidth=2, color='#3498db')
    ax.fill(angles, normalized_values, alpha=0.25, color='#3498db')

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(kpi_names, fontproperties=_CHINESE_FONT, fontsize=10)

    if title:
        ax.set_title(title, fontproperties=_CHINESE_FONT, fontsize=14, pad=20)
    else:
        ax.set_title(f'科室 {dept_id} KPI 雷达图', fontproperties=_CHINESE_FONT, fontsize=14, pad=20)

    plt.tight_layout()

    full_path = _ensure_reports_dir(output_path)
    plt.savefig(full_path, dpi=150, bbox_inches='tight')
    plt.close(fig)

    return full_path


def plot_kpi_trend(
    kpi_records: List[KPIRecord],
    dept_id: str,
    kpi_name: str,
    output_path: str,
    title: Optional[str] = None,
    higher_is_better: bool = True
) -> str:
    """
    生成KPI时序趋势图

    参数:
        kpi_records: KPI记录列表
        dept_id: 科室ID
        kpi_name: 指标名称
        output_path: 输出文件路径
        title: 可选，自定义标题
        higher_is_better: True表示越高越好

    返回:
        str: 输出文件路径
    """
    # 筛选该科室该指标的记录
    filtered = [r for r in kpi_records if r.dept_id == dept_id and r.kpi_name == kpi_name]

    if not filtered:
        return output_path

    # 按时间排序
    filtered.sort(key=lambda r: r.time_period)

    time_periods = [r.time_period for r in filtered]
    values = [r.value for r in filtered]
    unit = filtered[0].unit if filtered else ""

    # 计算全院各时间点的均值
    try:
        from .kpi_analyzer import calculate_cross_department_stats
    except ImportError:
        from kpi_analyzer import calculate_cross_department_stats
    all_mean_values = []
    for tp in time_periods:
        tp_records = [r for r in kpi_records if r.kpi_name == kpi_name and r.time_period == tp]
        if tp_records:
            all_mean_values.append(sum(r.value for r in tp_records) / len(tp_records))
        else:
            all_mean_values.append(0)

    fig, ax = plt.subplots(figsize=(12, 6))

    ax.plot(range(len(time_periods)), values, 'o-', linewidth=2, color='#3498db', markersize=8, label=f'{dept_id}')
    ax.plot(range(len(time_periods)), all_mean_values, 's--', linewidth=1.5, color='#95a5a6', markersize=6, label='全院均值')

    # 高亮异常点（超过偏离阈值30%）
    mean_val = sum(values) / len(values) if values else 0
    anomaly_indices = []
    for i, v in enumerate(values):
        if mean_val != 0 and abs(v - mean_val) / mean_val > 0.3:
            anomaly_indices.append(i)

    for idx in anomaly_indices:
        ax.bar(idx, values[idx], color='#e74c3c', alpha=0.5, width=0.4)

    ax.set_xticks(range(len(time_periods)))
    ax.set_xticklabels(time_periods, rotation=45, ha='right')

    if title:
        ax.set_title(title, fontproperties=_CHINESE_FONT, fontsize=14, pad=15)
    else:
        ax.set_title(f'{dept_id} - {kpi_name} 时序趋势', fontproperties=_CHINESE_FONT, fontsize=14, pad=15)

    ax.set_ylabel(f'{kpi_name} ({unit})', fontproperties=_CHINESE_FONT)
    ax.set_xlabel('时间周期', fontproperties=_CHINESE_FONT)
    ax.legend(prop=_CHINESE_FONT)

    if anomaly_indices:
        anomaly_patch = mpatches.Patch(color='#e74c3c', alpha=0.5, label='异常点 (>30%偏离)')
        ax.legend(handles=[anomaly_patch], loc='upper right', prop=_CHINESE_FONT)

    plt.tight_layout()

    full_path = _ensure_reports_dir(output_path)
    plt.savefig(full_path, dpi=150, bbox_inches='tight')
    plt.close(fig)

    return full_path


def plot_department_comparison_heatmap(
    df: pd.DataFrame,
    output_path: str,
    title: Optional[str] = None,
    cmap: str = 'RdYlGn'
) -> str:
    """
    生成科室对比热力图

    参数:
        df: DataFrame，列为KPI指标，行为科室ID，值为标准化分数
        output_path: 输出文件路径
        title: 可选，自定义标题
        cmap: 颜色映射

    返回:
        str: 输出文件路径
    """
    if df.empty or df.shape[0] == 0 or df.shape[1] == 0:
        return output_path

    fig, ax = plt.subplots(figsize=(14, max(6, df.shape[0] * 0.6)))

    im = ax.imshow(df.values, cmap=cmap, aspect='auto', vmin=-2, vmax=2)

    ax.set_xticks(range(df.shape[1]))
    ax.set_xticklabels(df.columns, rotation=45, ha='right', fontproperties=_CHINESE_FONT)

    ax.set_yticks(range(df.shape[0]))
    ax.set_yticklabels(df.index, fontproperties=_CHINESE_FONT)

    # 在格子里标注数值
    for i in range(df.shape[0]):
        for j in range(df.shape[1]):
            val = df.values[i, j]
            color = 'white' if abs(val) > 1 else 'black'
            ax.text(j, i, f'{val:.1f}', ha='center', va='center', color=color, fontsize=9)

    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label('标准化分数 (Z-score)', fontproperties=_CHINESE_FONT)

    if title:
        ax.set_title(title, fontproperties=_CHINESE_FONT, fontsize=14, pad=15)
    else:
        ax.set_title('科室 KPI 对比热力图', fontproperties=_CHINESE_FONT, fontsize=14, pad=15)

    plt.tight_layout()

    full_path = _ensure_reports_dir(output_path)
    plt.savefig(full_path, dpi=150, bbox_inches='tight')
    plt.close(fig)

    return full_path


def plot_challenge_statistics(
    challenge_history: List[Challenge],
    output_path: str,
    title: Optional[str] = None
) -> str:
    """
    生成挑战统计图

    参数:
        challenge_history: 挑战历史记录列表
        output_path: 输出文件路径
        title: 可选，自定义标题

    返回:
        str: 输出文件路径
    """
    if not challenge_history:
        # 创建空图
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.text(0.5, 0.5, '暂无挑战数据', ha='center', va='center',
                fontproperties=_CHINESE_FONT, fontsize=14)
        ax.axis('off')
        full_path = _ensure_reports_dir(output_path)
        plt.savefig(full_path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        return full_path

    # 统计数据
    verdict_counts = {'upheld': 0, 'rejected': 0, 'withdrawn': 0, 'pending': 0}
    dept_challenge_count = {}

    for c in challenge_history:
        if c.verdict:
            verdict_counts[c.verdict] = verdict_counts.get(c.verdict, 0) + 1
        else:
            verdict_counts['pending'] += 1

        for dept_id in [c.initiator_dept, c.target_dept]:
            if dept_id not in dept_challenge_count:
                dept_challenge_count[dept_id] = {'initiated': 0, 'received': 0}
            if dept_id == c.initiator_dept:
                dept_challenge_count[dept_id]['initiated'] += 1
            if dept_id == c.target_dept:
                dept_challenge_count[dept_id]['received'] += 1

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # 左图：仲裁结果饼图
    verdict_labels = ['维持(upheld)', '驳回(rejected)', '撤回(withdrawn)', '待处理(pending)']
    verdict_values = [verdict_counts.get(v, 0) for v in ['upheld', 'rejected', 'withdrawn', 'pending']]
    verdict_colors = ['#2ecc71', '#e74c3c', '#95a5a6', '#f39c12']

    # 过滤掉为0的
    nonzero_labels = [l for l, v in zip(verdict_labels, verdict_values) if v > 0]
    nonzero_values = [v for v in verdict_values if v > 0]
    nonzero_colors = [verdict_colors[i] for i, v in enumerate(verdict_values) if v > 0]

    if nonzero_values:
        axes[0].pie(nonzero_values, labels=nonzero_labels, autopct='%1.1f%%',
                   colors=nonzero_colors, startangle=90)
    else:
        axes[0].text(0.5, 0.5, '暂无数据', ha='center', va='center',
                    fontproperties=_CHINESE_FONT)

    if title:
        axes[0].set_title(title, fontproperties=_CHINESE_FONT, fontsize=12)
    else:
        axes[0].set_title('挑战仲裁结果分布', fontproperties=_CHINESE_FONT, fontsize=12)

    # 右图：科室挑战统计
    if dept_challenge_count:
        sorted_depts = sorted(dept_challenge_count.items(), key=lambda x: x[1]['initiated'] + x[1]['received'], reverse=True)
        dept_labels = [d[0] for d in sorted_depts]
        initiated = [d[1]['initiated'] for d in sorted_depts]
        received = [d[1]['received'] for d in sorted_depts]

        x = np.arange(len(dept_labels))
        width = 0.35

        axes[1].barh(x - width/2, initiated, width, label='发起挑战', color='#3498db')
        axes[1].barh(x + width/2, received, width, label='接收挑战', color='#e74c3c')

        axes[1].set_yticks(x)
        axes[1].set_yticklabels(dept_labels, fontproperties=_CHINESE_FONT)
        axes[1].set_xlabel('挑战次数', fontproperties=_CHINESE_FONT)
        axes[1].set_title('各科室挑战统计', fontproperties=_CHINESE_FONT, fontsize=12)
        axes[1].legend(prop=_CHINESE_FONT)
    else:
        axes[1].text(0.5, 0.5, '暂无数据', ha='center', va='center',
                    fontproperties=_CHINESE_FONT)
        axes[1].axis('off')

    plt.tight_layout()

    full_path = _ensure_reports_dir(output_path)
    plt.savefig(full_path, dpi=150, bbox_inches='tight')
    plt.close(fig)

    return full_path


def plot_kpi_distribution(
    kpi_records: List[KPIRecord],
    kpi_name: str,
    output_path: str,
    time_period: Optional[str] = None,
    title: Optional[str] = None
) -> str:
    """
    生成KPI分布直方图

    参数:
        kpi_records: KPI记录列表
        kpi_name: 指标名称
        output_path: 输出文件路径
        time_period: 可选，指定时间周期
        title: 可选，自定义标题

    返回:
        str: 输出文件路径
    """
    # 筛选指定指标
    filtered = [r for r in kpi_records if r.kpi_name == kpi_name]
    if time_period:
        filtered = [r for r in filtered if r.time_period == time_period]

    if not filtered:
        return output_path

    values = [r.value for r in filtered]
    unit = filtered[0].unit if filtered else ""

    # 计算统计量
    mean_val = sum(values) / len(values)
    median_val = sorted(values)[len(values) // 2]
    std_val = np.std(values) if len(values) > 1 else 0

    fig, ax = plt.subplots(figsize=(10, 6))

    n, bins, patches = ax.hist(values, bins='auto', edgecolor='white', linewidth=0.5, color='#3498db', alpha=0.7)

    # 添加均值和中位数线
    ax.axvline(mean_val, color='#e74c3c', linestyle='--', linewidth=2, label=f'均值: {mean_val:.2f}{unit}')
    ax.axvline(median_val, color='#2ecc71', linestyle='--', linewidth=2, label=f'中位数: {median_val:.2f}{unit}')

    # 标注标准差
    ax.axvline(mean_val - std_val, color='#95a5a6', linestyle=':', linewidth=1.5, label=f'±1σ: {std_val:.2f}{unit}')
    ax.axvline(mean_val + std_val, color='#95a5a6', linestyle=':', linewidth=1.5)

    if title:
        ax.set_title(title, fontproperties=_CHINESE_FONT, fontsize=14, pad=15)
    else:
        period_str = f" ({time_period})" if time_period else ""
        ax.set_title(f'{kpi_name} 分布直方图 {period_str}', fontproperties=_CHINESE_FONT, fontsize=14, pad=15)

    ax.set_xlabel(f'{kpi_name} ({unit})', fontproperties=_CHINESE_FONT)
    ax.set_ylabel('频数', fontproperties=_CHINESE_FONT)
    ax.legend(prop=_CHINESE_FONT)

    # 添加统计信息文本框
    stats_text = f'样本数: {len(values)}\n均值: {mean_val:.2f}{unit}\n中位数: {median_val:.2f}{unit}\n标准差: {std_val:.2f}{unit}'
    props = dict(boxstyle='round', facecolor='wheat', alpha=0.5)
    ax.text(0.72, 0.72, stats_text, transform=ax.transAxes, fontsize=9,
            verticalalignment='top', bbox=props, fontproperties=_CHINESE_FONT)

    plt.tight_layout()

    full_path = _ensure_reports_dir(output_path)
    plt.savefig(full_path, dpi=150, bbox_inches='tight')
    plt.close(fig)

    return full_path
