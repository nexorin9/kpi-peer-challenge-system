"""
KPI 横向互挑战系统 - CLI 主程序
提供命令行接口，支持数据导入、科室管理、挑战管理、报告生成等功能
"""

import argparse
import sys
import os
from pathlib import Path
from typing import Optional

# 获取 src 目录的路径
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
# 获取项目根目录（src 的父目录）
_PROJECT_ROOT = os.path.dirname(_SRC_DIR)

# 添加项目根目录到路径（支持直接运行 main.py）
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from src.data_loader import load_kpi_from_csv, load_kpi_from_excel, load_kpi_auto
    from src.department_manager import load_departments_from_csv, DepartmentStore
    from src.kpi_analyzer import (
        calculate_cross_department_stats,
        rank_departments,
        calculate_department_stats,
        compare_two_departments
    )
    from src.anomaly_detector import (
        generate_anomaly_report,
        get_challenge_opportunities
    )
    from src.challenge_manager import get_challenge_store, ChallengeStore, reset_challenge_store
    from src.department_profiler import generate_department_profile
    from src.report_generator import (
        generate_department_report,
        generate_full_report,
        generate_challenge_summary_report,
        generate_all_charts
    )
except ImportError:
    # 如果包导入失败，尝试直接导入（当直接运行 main.py 时）
    from data_loader import load_kpi_from_csv, load_kpi_from_excel, load_kpi_auto
    from department_manager import load_departments_from_csv, DepartmentStore
    from kpi_analyzer import (
        calculate_cross_department_stats,
        rank_departments,
        calculate_department_stats,
        compare_two_departments
    )
    from anomaly_detector import (
        generate_anomaly_report,
        get_challenge_opportunities
    )
    from challenge_manager import get_challenge_store, ChallengeStore, reset_challenge_store
    from department_profiler import generate_department_profile
    from report_generator import (
        generate_department_report,
        generate_full_report,
        generate_challenge_summary_report,
        generate_all_charts
    )

# 全局数据存储
_kpi_records = []
_department_store: Optional[DepartmentStore] = None
_challenge_store: Optional[ChallengeStore] = None


def _get_data_dir(args) -> str:
    """获取数据目录"""
    return args.data_dir if hasattr(args, 'data_dir') and args.data_dir else 'data'


def _get_output_dir(args) -> str:
    """获取输出目录"""
    return args.output_dir if hasattr(args, 'output_dir') and args.output_dir else 'reports'


def _ensure_department_store() -> DepartmentStore:
    """确保科室存储已初始化"""
    global _department_store
    if _department_store is None:
        _department_store = DepartmentStore()
    return _department_store


def _ensure_challenge_store() -> ChallengeStore:
    """确保挑战存储已初始化"""
    global _challenge_store
    if _challenge_store is None:
        _challenge_store = get_challenge_store()
    return _challenge_store


def _load_kpi_data_if_needed():
    """如果 KPI 数据未加载，则自动加载"""
    global _kpi_records
    if not _kpi_records:
        data_dir = _get_data_dir(argparse.Namespace(data_dir='data'))
        kpi_path = os.path.join(data_dir, 'sample_kpi_data.csv')
        if os.path.exists(kpi_path):
            _kpi_records = load_kpi_from_csv(kpi_path)
            print(f"已自动加载 {len(_kpi_records)} 条 KPI 记录")


def cmd_import_kpi(args):
    """导入 KPI 数据"""
    global _kpi_records

    file_path = args.file
    if not os.path.exists(file_path):
        # 尝试相对于 data_dir
        data_dir = _get_data_dir(args)
        file_path = os.path.join(data_dir, file_path)

    if not os.path.exists(file_path):
        print(f"错误：文件不存在 - {file_path}")
        return 1

    print(f"正在导入 KPI 数据: {file_path}")

    if file_path.endswith('.csv'):
        records = load_kpi_from_csv(file_path)
    elif file_path.endswith(('.xlsx', '.xls')):
        records = load_kpi_from_excel(file_path)
    else:
        print("错误：不支持的文件的格式，请使用 .csv 或 .xlsx")
        return 1

    _kpi_records = records
    print(f"成功导入 {len(records)} 条 KPI 记录")

    # 显示统计信息
    if records:
        dept_ids = set(r.dept_id for r in records)
        kpi_names = set(r.kpi_name for r in records)
        time_periods = set(r.time_period for r in records)
        print(f"  - 科室数量: {len(dept_ids)}")
        print(f"  - KPI 指标: {len(kpi_names)}")
        print(f"  - 时间周期: {len(time_periods)}")

    return 0


def cmd_import_departments(args):
    """导入科室数据"""
    store = _ensure_department_store()

    file_path = args.file
    if not os.path.exists(file_path):
        # 尝试相对于 data_dir
        data_dir = _get_data_dir(args)
        file_path = os.path.join(data_dir, file_path)

    if not os.path.exists(file_path):
        print(f"错误：文件不存在 - {file_path}")
        return 1

    print(f"正在导入科室数据: {file_path}")

    departments = load_departments_from_csv(file_path)

    for dept in departments:
        try:
            store.add_department(dept)
        except ValueError as e:
            print(f"警告：{e}")

    print(f"成功导入 {len(departments)} 个科室")

    return 0


def cmd_list_departments(args):
    """列出所有科室"""
    store = _ensure_department_store()

    # 尝试加载科室数据
    data_dir = _get_data_dir(args)
    dept_csv = os.path.join(data_dir, 'sample_departments.csv')
    if os.path.exists(dept_csv) and len(store) == 0:
        load_departments_from_csv(dept_csv)
        for dept in load_departments_from_csv(dept_csv):
            try:
                store.add_department(dept)
            except ValueError:
                pass

    departments = store.get_all_departments()

    if not departments:
        print("未找到科室数据，请先导入科室数据")
        return 1

    print(f"\n{'='*60}")
    print(f"{'科室ID':<10} {'科室名称':<15} {'床位数':<10} {'职工数':<10}")
    print(f"{'-'*60}")

    for dept in departments:
        print(f"{dept.dept_id:<10} {dept.name:<15} {dept.bed_count:<10} {dept.staff_count:<10}")

    print(f"{'='*60}")
    print(f"共 {len(departments)} 个科室")

    return 0


def cmd_list_kpis(args):
    """列出所有 KPI 指标"""
    _load_kpi_data_if_needed()

    if not _kpi_records:
        print("未找到 KPI 数据，请先导入 KPI 数据")
        return 1

    dept_filter = args.dept if hasattr(args, 'dept') and args.dept else None
    period_filter = args.period if hasattr(args, 'period') and args.period else None

    if dept_filter:
        records = [r for r in _kpi_records if r.dept_id == dept_filter]
        print(f"\n筛选条件: 科室={dept_filter}")
    elif period_filter:
        records = [r for r in _kpi_records if r.time_period == period_filter]
        print(f"\n筛选条件: 时间周期={period_filter}")
    else:
        records = _kpi_records

    if not records:
        print("未找到匹配的 KPI 数据")
        return 1

    dept_ids = sorted(set(r.dept_id for r in records))
    kpi_names = sorted(set(r.kpi_name for r in records))
    time_periods = sorted(set(r.time_period for r in records))

    print(f"\n{'='*60}")
    print("KPI 数据概览")
    print(f"{'='*60}")
    print(f"记录总数: {len(records)}")
    print(f"科室数量: {len(dept_ids)}")
    print(f"KPI 指标: {len(kpi_names)}")
    print(f"时间周期: {', '.join(time_periods)}")

    if args.verbose if hasattr(args, 'verbose') else False:
        print(f"\n{'='*60}")
        print("科室列表:")
        for dept_id in dept_ids:
            print(f"  - {dept_id}")

        print(f"\nKPI 指标列表:")
        for kpi_name in kpi_names:
            print(f"  - {kpi_name}")

    return 0


def cmd_analyze(args):
    """分析 KPI 数据"""
    _load_kpi_data_if_needed()

    if not _kpi_records:
        print("未找到 KPI 数据，请先导入 KPI 数据")
        return 1

    kpi_name = args.kpi

    # 统计指定指标
    stats = calculate_cross_department_stats(_kpi_records, kpi_name)

    print(f"\n{'='*60}")
    print(f"KPI 指标分析: {kpi_name}")
    print(f"{'='*60}")
    print(f"全院均值: {stats['mean']:.2f}")
    print(f"中位数: {stats['median']:.2f}")
    print(f"标准差: {stats['std']:.2f}")
    print(f"最小值: {stats['min']:.2f}")
    print(f"最大值: {stats['max']:.2f}")
    print(f"记录数: {stats['count']}")

    # 排名
    print(f"\n{'='*60}")
    print("科室排名:")
    print(f"{'='*60}")
    print(f"{'排名':<6} {'科室ID':<10} {'指标值':<12} {'单位':<8}")
    print(f"{'-'*60}")

    ranked = rank_departments(_kpi_records, kpi_name)
    for item in ranked:
        print(f"{item['rank']:<6} {item['dept_id']:<10} {item['value']:<12.2f} {item['unit']:<8}")

    # 异常检测
    if hasattr(args, 'check_anomaly') and args.check_anomaly:
        print(f"\n{'='*60}")
        print("异常检测:")
        print(f"{'='*60}")

        opportunities = get_challenge_opportunities(_kpi_records, deviation_threshold=0.3)
        target_kpis = [o for o in opportunities if o['kpi_name'] == kpi_name]

        if target_kpis:
            print(f"\n发现 {len(target_kpis)} 项可挑战的异常项:")
            for opp in target_kpis:
                print(f"  - 科室: {opp['target_dept_id']}")
                print(f"    当前值: {opp['dept_value']}{opp.get('unit', '')}")
                print(f"    全院均值: {opp['mean_value']}")
                print(f"    偏离度: {opp['deviation_percent']:.1f}%")
                print(f"    严重程度: {opp['severity']}")
                print()
        else:
            print("未发现显著异常")

    return 0


def cmd_challenge_create(args):
    """创建新挑战"""
    store = _ensure_challenge_store()

    initiator = args.initiator
    target = args.target
    kpi_name = args.kpi
    reason = args.reason
    evidence = args.evidence if hasattr(args, 'evidence') and args.evidence else None

    try:
        challenge = store.create_challenge(
            initiator_dept=initiator,
            target_dept=target,
            kpi_name=kpi_name,
            reason=reason,
            evidence=evidence
        )

        print(f"\n成功创建挑战!")
        print(f"挑战ID: {challenge.challenge_id}")
        print(f"发起科室: {challenge.initiator_dept}")
        print(f"目标科室: {challenge.target_dept}")
        print(f"挑战指标: {challenge.kpi_name}")
        print(f"挑战原因: {challenge.reason}")
        print(f"创建时间: {challenge.challenge_time.strftime('%Y-%m-%d %H:%M:%S')}")

        # 保存到文件
        data_dir = _get_data_dir(args)
        save_path = os.path.join(data_dir, 'challenges.json')
        store.save_challenges_to_json(save_path)
        print(f"\n已保存到: {save_path}")

        return 0
    except ValueError as e:
        print(f"错误：{e}")
        return 1


def cmd_challenge_list(args):
    """列出挑战"""
    store = _ensure_challenge_store()

    # 加载挑战数据
    data_dir = _get_data_dir(args)
    challenges_path = os.path.join(data_dir, 'sample_challenges.json')
    if os.path.exists(challenges_path) and len(store.get_challenge_history()) == 0:
        store.load_challenges_from_json(challenges_path)

    filter_status = args.status if hasattr(args, 'status') and args.status else None

    if filter_status == 'pending':
        challenges = store.get_pending_challenges()
        print(f"\n待处理挑战:")
    elif filter_status == 'initiated':
        challenges = store.get_challenge_history()
        print(f"\n所有挑战:")
    else:
        challenges = store.get_challenge_history()
        print(f"\n所有挑战:")

    if not challenges:
        print("未找到挑战记录")
        return 0

    print(f"\n{'='*80}")
    print(f"{'ID':<12} {'发起科室':<10} {'目标科室':<10} {'指标':<15} {'状态':<10} {'时间':<20}")
    print(f"{'-'*80}")

    for ch in challenges:
        status = ch.verdict if ch.verdict else 'pending'
        time_str = ch.challenge_time.strftime('%Y-%m-%d %H:%M') if ch.challenge_time else '-'
        print(f"{ch.challenge_id:<12} {ch.initiator_dept:<10} {ch.target_dept:<10} {ch.kpi_name:<15} {status:<10} {time_str:<20}")

    print(f"{'='*80}")
    print(f"共 {len(challenges)} 条挑战记录")

    # 显示统计
    stats = store.get_challenge_statistics()
    print(f"\n统计:")
    print(f"  - 待处理: {stats['pending']}")
    print(f"  - 成立: {stats['upheld']}")
    print(f"  - 驳回: {stats['rejected']}")
    print(f"  - 撤回: {stats['withdrawn']}")

    return 0


def cmd_challenge_respond(args):
    """回应挑战"""
    store = _ensure_challenge_store()

    challenge_id = args.challenge_id
    content = args.content

    challenge = store.get_challenge_by_id(challenge_id)
    if not challenge:
        print(f"错误：未找到挑战 {challenge_id}")
        return 1

    if not challenge.is_pending():
        print(f"错误：挑战 {challenge_id} 已处理，无法回应")
        return 1

    success = store.respond_to_challenge(challenge_id, content)

    if success:
        print(f"成功回应挑战 {challenge_id}")
        # 保存
        data_dir = _get_data_dir(args)
        save_path = os.path.join(data_dir, 'challenges.json')
        store.save_challenges_to_json(save_path)
        print(f"已保存到: {save_path}")
        return 0
    else:
        print(f"错误：回应挑战失败")
        return 1


def cmd_report_dept(args):
    """生成科室报告"""
    _load_kpi_data_if_needed()

    if not _kpi_records:
        print("错误：需要先导入 KPI 数据")
        return 1

    dept_id = args.dept

    # 加载科室数据
    store = _ensure_department_store()
    data_dir = _get_data_dir(args)
    dept_csv = os.path.join(data_dir, 'sample_departments.csv')
    if os.path.exists(dept_csv) and len(store) == 0:
        for dept in load_departments_from_csv(dept_csv):
            try:
                store.add_department(dept)
            except ValueError:
                pass

    departments = store.get_all_departments()

    # 加载挑战数据
    challenge_store = _ensure_challenge_store()
    challenges_path = os.path.join(data_dir, 'sample_challenges.json')
    if os.path.exists(challenges_path):
        challenge_store.load_challenges_from_json(challenges_path)
    challenge_history = challenge_store.get_challenge_history()

    # 生成报告
    output_dir = _get_output_dir(args)
    os.makedirs(output_dir, exist_ok=True)

    print(f"正在生成科室报告: {dept_id}")
    output_path = generate_department_report(
        dept_id=dept_id,
        kpi_records=_kpi_records,
        challenge_history=challenge_history,
        departments=departments,
        charts_dir=output_dir
    )

    print(f"报告已生成: {output_path}")
    return 0


def cmd_report_full(args):
    """生成全院报告"""
    _load_kpi_data_if_needed()

    if not _kpi_records:
        print("错误：需要先导入 KPI 数据")
        return 1

    # 加载科室数据
    store = _ensure_department_store()
    data_dir = _get_data_dir(args)
    dept_csv = os.path.join(data_dir, 'sample_departments.csv')
    if os.path.exists(dept_csv) and len(store) == 0:
        for dept in load_departments_from_csv(dept_csv):
            try:
                store.add_department(dept)
            except ValueError:
                pass

    departments = store.get_all_departments()

    # 加载挑战数据
    challenge_store = _ensure_challenge_store()
    challenges_path = os.path.join(data_dir, 'sample_challenges.json')
    if os.path.exists(challenges_path):
        challenge_store.load_challenges_from_json(challenges_path)
    challenge_history = challenge_store.get_challenge_history()

    # 生成报告
    output_dir = _get_output_dir(args)
    os.makedirs(output_dir, exist_ok=True)

    print("正在生成全院 KPI 报告...")

    # 先生成所有图表
    print("  - 生成图表...")
    generate_all_charts(_kpi_records, challenge_history, output_dir)

    # 生成报告
    print("  - 生成 HTML 报告...")
    output_path = generate_full_report(
        all_departments=departments,
        kpi_records=_kpi_records,
        challenge_history=challenge_history,
        charts_dir=output_dir
    )

    print(f"报告已生成: {output_path}")

    # 生成挑战汇总报告
    print("  - 生成挑战汇总报告...")
    challenge_report_path = generate_challenge_summary_report(
        challenge_history=challenge_history,
        departments=departments,
        charts_dir=output_dir
    )
    print(f"挑战汇总报告: {challenge_report_path}")

    return 0


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='KPI 横向互挑战系统 - CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        '--data-dir',
        default='data',
        help='数据目录 (默认: data)'
    )
    parser.add_argument(
        '--output-dir',
        default='reports',
        help='输出目录 (默认: reports)'
    )

    subparsers = parser.add_subparsers(dest='command', help='子命令')

    # import-kpi
    subparsers.add_parser('import-kpi', help='导入 KPI 数据').add_argument('file', help='CSV 或 Excel 文件路径')
    # import-departments
    subparsers.add_parser('import-departments', help='导入科室数据').add_argument('file', help='CSV 文件路径')
    # list-departments
    subparsers.add_parser('list-departments', help='列出所有科室')
    # list-kpis
    list_kpis_parser = subparsers.add_parser('list-kpis', help='列出所有 KPI 指标')
    list_kpis_parser.add_argument('--dept', help='按科室筛选')
    list_kpis_parser.add_argument('--period', help='按时间周期筛选')
    list_kpis_parser.add_argument('--verbose', '-v', action='store_true', help='详细输出')
    # analyze
    analyze_parser = subparsers.add_parser('analyze', help='分析 KPI 指标')
    analyze_parser.add_argument('kpi', help='KPI 指标名称')
    analyze_parser.add_argument('--check-anomaly', action='store_true', help='检查异常')
    # challenge-create
    challenge_create_parser = subparsers.add_parser('challenge-create', help='创建新挑战')
    challenge_create_parser.add_argument('--initiator', required=True, help='发起科室 ID')
    challenge_create_parser.add_argument('--target', required=True, help='目标科室 ID')
    challenge_create_parser.add_argument('--kpi', required=True, help='KPI 指标名称')
    challenge_create_parser.add_argument('--reason', required=True, help='挑战原因')
    challenge_create_parser.add_argument('--evidence', help='证据/依据')
    # challenge-list
    challenge_list_parser = subparsers.add_parser('challenge-list', help='列出挑战')
    challenge_list_parser.add_argument('--status', choices=['pending', 'initiated', 'resolved'], help='按状态筛选')
    # challenge-respond
    challenge_respond_parser = subparsers.add_parser('challenge-respond', help='回应挑战')
    challenge_respond_parser.add_argument('challenge_id', help='挑战 ID')
    challenge_respond_parser.add_argument('content', help='回应内容')
    # report-dept
    report_dept_parser = subparsers.add_parser('report-dept', help='生成科室报告')
    report_dept_parser.add_argument('dept', help='科室 ID')
    # report-full
    subparsers.add_parser('report-full', help='生成全院报告')

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    # 根据子命令调用对应的处理函数
    commands = {
        'import-kpi': cmd_import_kpi,
        'import-departments': cmd_import_departments,
        'list-departments': cmd_list_departments,
        'list-kpis': cmd_list_kpis,
        'analyze': cmd_analyze,
        'challenge-create': cmd_challenge_create,
        'challenge-list': cmd_challenge_list,
        'challenge-respond': cmd_challenge_respond,
        'report-dept': cmd_report_dept,
        'report-full': cmd_report_full,
    }

    cmd_func = commands.get(args.command)
    if cmd_func:
        return cmd_func(args)
    else:
        print(f"错误：未知命令 {args.command}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
