"""
HTML 报告生成器
生成科室画像 HTML 报告、全院报告和挑战汇总报告
支持中文，内嵌 Base64 图表图片
"""

import os
import base64
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

try:
    from .data_models import KPIRecord, Challenge, Department
    from .department_profiler import generate_department_profile, generate_improvement_suggestions
    from .kpi_analyzer import calculate_cross_department_stats, rank_departments
    from .chart_generator import (
        plot_kpi_bar_chart,
        plot_kpi_radar_chart,
        plot_kpi_trend,
        plot_kpi_distribution,
        plot_challenge_statistics
    )
except ImportError:
    from data_models import KPIRecord, Challenge, Department
    from department_profiler import generate_department_profile, generate_improvement_suggestions
    from kpi_analyzer import calculate_cross_department_stats, rank_departments
    from chart_generator import (
        plot_kpi_bar_chart,
        plot_kpi_radar_chart,
        plot_kpi_trend,
        plot_kpi_distribution,
        plot_challenge_statistics
    )


def _read_template(template_name: str) -> str:
    """读取 HTML 模板文件"""
    # 尝试从当前目录的 templates 文件夹读取
    template_paths = [
        os.path.join(os.path.dirname(__file__), '..', 'templates', template_name),
        os.path.join('templates', template_name),
        template_name
    ]

    for path in template_paths:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()

    # 如果模板不存在，返回默认模板
    return _get_default_template()


def _get_default_template() -> str:
    """获取默认 HTML 模板"""
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{title}}</title>
    <style>
        body {
            font-family: "Microsoft YaHei", "微软雅黑", Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
            color: #333;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        h1 {
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }
        h2 {
            color: #34495e;
            margin-top: 30px;
            border-left: 4px solid #3498db;
            padding-left: 10px;
        }
        .summary-card {
            display: inline-block;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 25px;
            border-radius: 8px;
            margin: 10px;
            text-align: center;
            min-width: 150px;
        }
        .summary-card .value {
            font-size: 28px;
            font-weight: bold;
        }
        .summary-card .label {
            font-size: 14px;
            opacity: 0.9;
        }
        .kpi-table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }
        .kpi-table th, .kpi-table td {
            border: 1px solid #ddd;
            padding: 12px;
            text-align: center;
        }
        .kpi-table th {
            background-color: #3498db;
            color: white;
        }
        .kpi-table tr:nth-child(even) {
            background-color: #f9f9f9;
        }
        .strength-item {
            background-color: #d4edda;
            border-left: 4px solid #28a745;
            padding: 10px 15px;
            margin: 10px 0;
            border-radius: 4px;
        }
        .weakness-item {
            background-color: #f8d7da;
            border-left: 4px solid #dc3545;
            padding: 10px 15px;
            margin: 10px 0;
            border-radius: 4px;
        }
        .challenge-item {
            background-color: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 10px 15px;
            margin: 10px 0;
            border-radius: 4px;
        }
        .chart-container {
            text-align: center;
            margin: 20px 0;
        }
        .chart-container img {
            max-width: 100%;
            height: auto;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        .suggestion-list {
            list-style: none;
            padding: 0;
        }
        .suggestion-list li {
            background: #e8f4fd;
            border-left: 4px solid #3498db;
            padding: 10px 15px;
            margin: 8px 0;
            border-radius: 4px;
        }
        .badge {
            display: inline-block;
            padding: 3px 8px;
            border-radius: 4px;
            font-size: 12px;
        }
        .badge-success { background: #28a745; color: white; }
        .badge-danger { background: #dc3545; color: white; }
        .badge-warning { background: #ffc107; color: #333; }
        .badge-info { background: #17a2b8; color: white; }
        .footer {
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            text-align: center;
            color: #666;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
        {{content}}
        <div class="footer">
            <p>生成时间：{{generate_time}}</p>
            <p>KPI 横向互挑战系统 - 报告</p>
        </div>
    </div>
</body>
</html>"""


def _image_to_base64(image_path: str) -> Optional[str]:
    """将图片转换为 Base64 编码"""
    if not image_path or not os.path.exists(image_path):
        return None

    try:
        with open(image_path, 'rb') as img_file:
            encoded = base64.b64encode(img_file.read()).decode('utf-8')
            ext = os.path.splitext(image_path)[1].lower()
            if ext == '.png':
                mime_type = 'image/png'
            elif ext in ['.jpg', '.jpeg']:
                mime_type = 'image/jpeg'
            else:
                mime_type = 'image/png'
            return f"data:{mime_type};base64,{encoded}"
    except Exception:
        return None


def _build_department_html(
    dept_id: str,
    dept_name: str,
    profile: Dict,
    kpi_records: List[KPIRecord],
    challenge_history: List[Challenge],
    charts_dir: str,
    time_period: Optional[str] = None
) -> str:
    """构建科室报告 HTML 内容"""
    content_parts = []

    # 标题区域
    content_parts.append(f"<h1>科室画像报告：{dept_name}（{dept_id}）</h1>")
    content_parts.append(f"<p>报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>")

    # 摘要卡片
    content_parts.append('<div style="margin: 20px 0;">')
    content_parts.append(f'''
        <div class="summary-card">
            <div class="value">{profile.get('overall_percentile', 0):.1f}%</div>
            <div class="label">综合百分位</div>
        </div>
        <div class="summary-card" style="background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);">
            <div class="value">{len(profile.get('strengths', []))}</div>
            <div class="label">优势指标</div>
        </div>
        <div class="summary-card" style="background: linear-gradient(135deg, #eb3349 0%, #f45c43 100%);">
            <div class="value">{len(profile.get('weaknesses', []))}</div>
            <div class="label">弱势指标</div>
        </div>
        <div class="summary-card" style="background: linear-gradient(135deg, #8e2de2 0%, #4a00e0 100%);">
            <div class="value">{profile.get('challenge_summary', {}).get('initiated', 0)}</div>
            <div class="label">发起挑战</div>
        </div>
        <div class="summary-card" style="background: linear-gradient(135deg, #f2994a 0%, #f2c94c 100%);">
            <div class="value">{profile.get('challenge_summary', {}).get('received', 0)}</div>
            <div class="label">接收挑战</div>
        </div>
    ''')
    content_parts.append('</div>')

    # 综合评价
    if profile.get('summary'):
        content_parts.append(f"<h2>综合评价</h2>")
        content_parts.append(f"<p style='font-size:16px; line-height:1.8;'>{profile['summary']}</p>")

    # 优势指标
    if profile.get('strengths'):
        content_parts.append("<h2>优势指标</h2>")
        for s in profile['strengths']:
            direction = "高于" if s['deviation_percent'] > 0 else "低于"
            content_parts.append(f'''
                <div class="strength-item">
                    <strong>{s['kpi_name']}</strong>：
                    当前值 {s['dept_value']}{s.get('unit', '')}，
                    全院均值 {s['mean_value']}{s.get('unit', '')}，
                    {direction}均值 {abs(s['deviation_percent']):.1f}%，
                    全院排名第 {s['rank']}/{s['total_depts']}（百分位 {s['percentile']:.1f}%）
                    <span class="badge badge-success">优势</span>
                </div>
            ''')

    # 弱势指标
    if profile.get('weaknesses'):
        content_parts.append("<h2>弱势指标</h2>")
        for w in profile['weaknesses']:
            direction = "高于" if w.get('is_above', False) else "低于"
            content_parts.append(f'''
                <div class="weakness-item">
                    <strong>{w['kpi_name']}</strong>：
                    当前值 {w['dept_value']}{w.get('unit', '')}，
                    全院均值 {w['mean_value']}{w.get('unit', '')}，
                    {direction}均值 {abs(w['deviation_percent']):.1f}%，
                    全院排名第 {w['rank']}/{w['total_depts']}（百分位 {w['percentile']:.1f}%）
                    <span class="badge badge-danger">待改进</span>
                </div>
            ''')

    # 改进建议
    suggestions = generate_improvement_suggestions(dept_id, kpi_records)
    if suggestions:
        content_parts.append("<h2>改进建议</h2>")
        content_parts.append('<ul class="suggestion-list">')
        for suggestion in suggestions:
            content_parts.append(f'<li>{suggestion}</li>')
        content_parts.append('</ul>')

    # KPI 雷达图
    radar_path = os.path.join(charts_dir, f'radar_{dept_id}.png')
    radar_img = _image_to_base64(radar_path)
    if radar_img:
        content_parts.append("<h2>KPI 雷达图</h2>")
        content_parts.append(f'<div class="chart-container"><img src="{radar_img}" alt="KPI雷达图" /></div>')

    # KPI 趋势图（选取关键指标）
    key_kpis = ['平均住院日', '床位使用率', '药占比', '满意率']
    for kpi_name in key_kpis:
        trend_path = os.path.join(charts_dir, f'trend_{dept_id}_{kpi_name}.png')
        trend_img = _image_to_base64(trend_path)
        if trend_img:
            content_parts.append(f"<h2>{kpi_name} 趋势</h2>")
            content_parts.append(f'<div class="chart-container"><img src="{trend_img}" alt="{kpi_name}趋势图" /></div>')

    # 挑战历史
    dept_challenges = [c for c in challenge_history if c.initiator_dept == dept_id or c.target_dept == dept_id]
    if dept_challenges:
        content_parts.append("<h2>挑战历史</h2>")
        for ch in dept_challenges:
            role = "发起" if ch.initiator_dept == dept_id else "接收"
            verdict_badge = ""
            if ch.verdict == 'upheld':
                verdict_badge = '<span class="badge badge-danger">成立</span>'
            elif ch.verdict == 'rejected':
                verdict_badge = '<span class="badge badge-success">驳回</span>'
            elif ch.verdict == 'pending' or ch.verdict is None:
                verdict_badge = '<span class="badge badge-warning">待处理</span>'

            content_parts.append(f'''
                <div class="challenge-item">
                    <strong>[{role}]</strong> {ch.kpi_name} -
                    发起科室: {ch.initiator_dept} → 目标科室: {ch.target_dept}<br/>
                    挑战原因: {ch.reason}<br/>
                    状态: {verdict_badge}
                    {f'<br/>回应: {ch.response.content}' if ch.response else ''}
                    {f'<br/>仲裁结果: {ch.resolution}' if ch.resolution else ''}
                </div>
            ''')

    return '\n'.join(content_parts)


def generate_department_report(
    dept_id: str,
    kpi_records: List[KPIRecord],
    challenge_history: List[Challenge],
    departments: List[Department],
    charts_dir: str = 'reports',
    time_period: Optional[str] = None
) -> str:
    """
    生成科室画像 HTML 报告

    参数:
        dept_id: 科室ID
        kpi_records: KPI记录列表
        challenge_history: 挑战历史列表
        departments: 科室列表
        charts_dir: 图表目录
        time_period: 可选，指定时间周期

    返回:
        str: 生成的HTML文件路径
    """
    # 获取科室名称
    dept_name = dept_id
    for d in departments:
        if d.dept_id == dept_id:
            dept_name = d.name
            break

    # 生成科室画像
    profile = generate_department_profile(dept_id, kpi_records, challenge_history)

    # 生成图表
    os.makedirs(charts_dir, exist_ok=True)

    # 雷达图
    radar_path = os.path.join(charts_dir, f'radar_{dept_id}.png')
    plot_kpi_radar_chart(dept_id, kpi_records, radar_path, time_period=time_period)

    # 趋势图（关键指标）
    key_kpis = ['平均住院日', '床位使用率', '药占比', '耗占比', '满意率', '院内感染率']
    for kpi_name in key_kpis:
        trend_path = os.path.join(charts_dir, f'trend_{dept_id}_{kpi_name}.png')
        plot_kpi_trend(kpi_records, dept_id, kpi_name, trend_path)

    # 构建 HTML
    content = _build_department_html(dept_id, dept_name, profile, kpi_records, challenge_history, charts_dir, time_period)

    # 渲染模板
    template = _read_template('report_template.html')
    html = template.replace('{{title}}', f'科室画像报告 - {dept_name}')
    html = html.replace('{{content}}', content)
    html = html.replace('{{generate_time}}', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    # 保存文件
    os.makedirs(charts_dir, exist_ok=True)
    output_path = os.path.join(charts_dir, f'department_report_{dept_id}.html')
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    return output_path


def generate_full_report(
    all_departments: List[Department],
    kpi_records: List[KPIRecord],
    challenge_history: List[Challenge],
    charts_dir: str = 'reports',
    time_period: Optional[str] = None
) -> str:
    """
    生成全院 KPI 报告

    参数:
        all_departments: 所有科室列表
        kpi_records: KPI记录列表
        challenge_history: 挑战历史列表
        charts_dir: 图表目录
        time_period: 可选，指定时间周期

    返回:
        str: 生成的HTML文件路径
    """
    content_parts = []

    # 标题
    content_parts.append("<h1>全院 KPI 综合报告</h1>")
    content_parts.append(f"<p>报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>")

    # 概览统计
    all_kpi_names = list(set(r.kpi_name for r in kpi_records))
    content_parts.append(f"<p>共 {len(all_departments)} 个科室，{len(all_kpi_names)} 项KPI指标</p>")

    # 各指标概览表
    content_parts.append("<h2>各科室 KPI 概览</h2>")
    content_parts.append('<table class="kpi-table"><thead><tr><th>科室</th>')
    for kpi in all_kpi_names[:5]:  # 只显示前5个指标
        content_parts.append(f'<th>{kpi}</th>')
    content_parts.append('</tr></thead><tbody>')

    for dept in all_departments:
        content_parts.append(f'<tr><td>{dept.name}（{dept.dept_id}）</td>')
        for kpi in all_kpi_names[:5]:
            dept_kpi = [r for r in kpi_records if r.dept_id == dept.dept_id and r.kpi_name == kpi]
            if dept_kpi:
                latest = max(dept_kpi, key=lambda x: x.time_period)
                cross_stats = calculate_cross_department_stats(kpi_records, kpi)
                mean_val = cross_stats.get('mean', 0)

                # 颜色标记
                if latest.value < mean_val and kpi in ['平均住院日', '药占比', '耗占比', '院内感染率', '平均费用']:
                    color = '#f8d7da'
                elif latest.value > mean_val and kpi in ['床位使用率', '满意率', '危急值报告率', '归档率']:
                    color = '#d4edda'
                else:
                    color = ''

                content_parts.append(f'<td style="background:{color}">{latest.value:.1f}{latest.unit}</td>')
            else:
                content_parts.append('<td>-</td>')
        content_parts.append('</tr>')

    content_parts.append('</tbody></table>')

    # KPI 柱状图
    content_parts.append("<h2>各指标科室对比</h2>")
    for kpi_name in all_kpi_names[:4]:  # 只显示前4个
        bar_path = os.path.join(charts_dir, f'bar_{kpi_name}.png')
        bar_img = _image_to_base64(bar_path)
        if bar_img:
            content_parts.append(f'<h3>{kpi_name}</h3>')
            content_parts.append(f'<div class="chart-container"><img src="{bar_img}" alt="{kpi_name}对比图" /></div>')

    # KPI 分布图
    content_parts.append("<h2>各指标分布</h2>")
    for kpi_name in all_kpi_names[:4]:
        dist_path = os.path.join(charts_dir, f'dist_{kpi_name}.png')
        dist_img = _image_to_base64(dist_path)
        if dist_img:
            content_parts.append(f'<h3>{kpi_name}</h3>')
            content_parts.append(f'<div class="chart-container"><img src="{dist_img}" alt="{kpi_name}分布图" /></div>')

    # 挑战统计
    content_parts.append("<h2>挑战统计</h2>")
    challenge_stats_path = os.path.join(charts_dir, 'challenge_stats.png')
    challenge_img = _image_to_base64(challenge_stats_path)
    if challenge_img:
        content_parts.append(f'<div class="chart-container"><img src="{challenge_img}" alt="挑战统计图" /></div>')

    # 科室排名
    content_parts.append("<h2>科室排名（按综合百分位）</h2>")
    dept_profiles = []
    for dept in all_departments:
        profile = generate_department_profile(dept.dept_id, kpi_records, challenge_history)
        dept_profiles.append({
            'dept_id': dept.dept_id,
            'name': dept.name,
            'percentile': profile.get('overall_percentile', 0),
            'strengths': len(profile.get('strengths', [])),
            'weaknesses': len(profile.get('weaknesses', []))
        })

    dept_profiles.sort(key=lambda x: x['percentile'], reverse=True)

    content_parts.append('<table class="kpi-table"><thead><tr><th>排名</th><th>科室</th><th>综合百分位</th><th>优势指标</th><th>弱势指标</th></tr></thead><tbody>')
    for i, dp in enumerate(dept_profiles, 1):
        content_parts.append(f'<tr><td>{i}</td><td>{dp["name"]}（{dp["dept_id"]}）</td><td>{dp["percentile"]:.1f}%</td><td>{dp["strengths"]}</td><td>{dp["weaknesses"]}</td></tr>')
    content_parts.append('</tbody></table>')

    # 渲染模板
    template = _read_template('report_template.html')
    html = template.replace('{{title}}', '全院KPI综合报告')
    html = html.replace('{{content}}', '\n'.join(content_parts))
    html = html.replace('{{generate_time}}', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    # 保存文件
    os.makedirs(charts_dir, exist_ok=True)
    output_path = os.path.join(charts_dir, 'full_report.html')
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    return output_path


def generate_challenge_summary_report(
    challenge_history: List[Challenge],
    departments: List[Department],
    charts_dir: str = 'reports'
) -> str:
    """
    生成挑战汇总报告

    参数:
        challenge_history: 挑战历史列表
        departments: 科室列表
        charts_dir: 图表目录

    返回:
        str: 生成的HTML文件路径
    """
    content_parts = []

    # 标题
    content_parts.append("<h1>挑战汇总报告</h1>")
    content_parts.append(f"<p>报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>")

    # 挑战统计卡片
    total = len(challenge_history)
    pending = sum(1 for c in challenge_history if c.is_pending())
    upheld = sum(1 for c in challenge_history if c.verdict == 'upheld')
    rejected = sum(1 for c in challenge_history if c.verdict == 'rejected')

    content_parts.append('<div style="margin: 20px 0;">')
    content_parts.append(f'''
        <div class="summary-card">
            <div class="value">{total}</div>
            <div class="label">总挑战数</div>
        </div>
        <div class="summary-card" style="background: linear-gradient(135deg, #f2994a 0%, #f2c94c 100%);">
            <div class="value">{pending}</div>
            <div class="label">待处理</div>
        </div>
        <div class="summary-card" style="background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);">
            <div class="value">{upheld}</div>
            <div class="label">成立</div>
        </div>
        <div class="summary-card" style="background: linear-gradient(135deg, #eb3349 0%, #f45c43 100%);">
            <div class="value">{rejected}</div>
            <div class="label">驳回</div>
        </div>
    ''')
    content_parts.append('</div>')

    # 挑战统计图
    challenge_stats_path = os.path.join(charts_dir, 'challenge_stats.png')
    challenge_img = _image_to_base64(challenge_stats_path)
    if challenge_img:
        content_parts.append("<h2>挑战统计图</h2>")
        content_parts.append(f'<div class="chart-container"><img src="{challenge_img}" alt="挑战统计图" /></div>')

    # 科室挑战矩阵
    content_parts.append("<h2>科室挑战矩阵</h2>")
    content_parts.append('<table class="kpi-table"><thead><tr><th>发起科室 ↓ / 接收科室 →</th>')
    for dept in departments:
        content_parts.append(f'<th>{dept.dept_id}</th>')
    content_parts.append('</tr></thead><tbody>')

    dept_ids = [d.dept_id for d in departments]
    for initiator in departments:
        content_parts.append(f'<tr><td><strong>{initiator.dept_id}</strong></td>')
        for target in departments:
            count = sum(1 for c in challenge_history
                       if c.initiator_dept == initiator.dept_id and c.target_dept == target.dept_id)
            if count > 0:
                content_parts.append(f'<td style="background:#fff3cd; font-weight:bold;">{count}</td>')
            else:
                content_parts.append('<td>-</td>')
        content_parts.append('</tr>')

    content_parts.append('</tbody></table>')

    # 挑战详情列表
    content_parts.append("<h2>挑战详情</h2>")
    for ch in challenge_history:
        initiator_name = next((d.name for d in departments if d.dept_id == ch.initiator_dept), ch.initiator_dept)
        target_name = next((d.name for d in departments if d.dept_id == ch.target_dept), ch.target_dept)

        verdict_badge = ""
        if ch.verdict == 'upheld':
            verdict_badge = '<span class="badge badge-danger">成立</span>'
        elif ch.verdict == 'rejected':
            verdict_badge = '<span class="badge badge-success">驳回</span>'
        elif ch.verdict == 'withdrawn':
            verdict_badge = '<span class="badge badge-info">撤回</span>'
        else:
            verdict_badge = '<span class="badge badge-warning">待处理</span>'

        content_parts.append(f'''
            <div class="challenge-item">
                <strong>挑战ID：{ch.challenge_id}</strong> {verdict_badge}<br/>
                <strong>发起科室：</strong>{initiator_name}（{ch.initiator_dept}）<br/>
                <strong>目标科室：</strong>{target_name}（{ch.target_dept}）<br/>
                <strong>挑战指标：</strong>{ch.kpi_name}<br/>
                <strong>挑战原因：</strong>{ch.reason}<br/>
                <strong>挑战时间：</strong>{ch.challenge_time.strftime('%Y-%m-%d %H:%M') if ch.challenge_time else '-'}
                {f'<br/><strong>回应内容：</strong>{ch.response.content}' if ch.response else ''}
                {f'<br/><strong>回应时间：</strong>{ch.response.response_time.strftime("%Y-%m-%d %H:%M") if ch.response and ch.response.response_time else "-"}' if ch.response else ''}
                {f'<br/><strong>仲裁结果：</strong>{ch.resolution}' if ch.resolution else ''}
            </div>
        ''')

    # 渲染模板
    template = _read_template('report_template.html')
    html = template.replace('{{title}}', '挑战汇总报告')
    html = html.replace('{{content}}', '\n'.join(content_parts))
    html = html.replace('{{generate_time}}', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    # 保存文件
    os.makedirs(charts_dir, exist_ok=True)
    output_path = os.path.join(charts_dir, 'challenge_summary_report.html')
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    return output_path


def generate_all_charts(kpi_records: List[KPIRecord], challenge_history: List[Challenge], charts_dir: str = 'reports') -> None:
    """
    生成全院报告所需的所有图表

    参数:
        kpi_records: KPI记录列表
        challenge_history: 挑战历史列表
        charts_dir: 图表目录
    """
    os.makedirs(charts_dir, exist_ok=True)

    # 所有指标列表
    all_kpi_names = list(set(r.kpi_name for r in kpi_records))

    # 柱状图
    for kpi_name in all_kpi_names:
        bar_path = os.path.join(charts_dir, f'bar_{kpi_name}.png')
        plot_kpi_bar_chart(kpi_records, kpi_name, bar_path)

    # 分布图
    for kpi_name in all_kpi_names:
        dist_path = os.path.join(charts_dir, f'dist_{kpi_name}.png')
        plot_kpi_distribution(kpi_records, kpi_name, dist_path)

    # 挑战统计图
    challenge_stats_path = os.path.join(charts_dir, 'challenge_stats.png')
    plot_challenge_statistics(challenge_history, challenge_stats_path)