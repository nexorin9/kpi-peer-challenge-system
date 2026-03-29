"""
KPI Peer Challenge System - Streamlit Web 应用
提供交互式 KPI 仪表盘，支持科室横向挑战
"""

import streamlit as st
import pandas as pd
import os
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go

# 导入 src 模块
import sys
sys.path.insert(0, str(Path(__file__).parent))

from src.data_loader import load_kpi_auto
from src.department_manager import load_departments_from_csv, DepartmentStore
from src.kpi_analyzer import calculate_cross_department_stats, calculate_deviation
from src.anomaly_detector import (
    detect_outliers_by_zscore,
    detect_outliers_by_iqr,
    detect_trend_anomaly,
    generate_anomaly_report
)
from src.challenge_manager import get_challenge_store, ChallengeStore
from src.department_profiler import (
    generate_department_profile,
    extract_strengths,
    extract_weaknesses,
    calculate_peer_percentile,
    generate_improvement_suggestions
)
from src.report_generator import (
    generate_department_report,
    generate_full_report,
    generate_challenge_summary_report,
    generate_all_charts
)
from src.data_models import KPIRecord

# 页面配置
st.set_page_config(
    page_title="KPI互评挑战系统",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 路径配置
DATA_DIR = Path(__file__).parent / "data"
REPORTS_DIR = Path(__file__).parent / "reports"

# 默认数据文件
DEFAULT_DEPT_FILE = DATA_DIR / "sample_departments.csv"
DEFAULT_KPI_FILE = DATA_DIR / "sample_kpi_data.csv"


@st.cache_data
def load_departments(file_path: str) -> pd.DataFrame:
    """加载科室数据（带缓存）"""
    try:
        depts = load_departments_from_csv(file_path)
        return pd.DataFrame([d.to_dict() for d in depts])
    except Exception as e:
        st.error(f"加载科室数据失败: {e}")
        return pd.DataFrame()


@st.cache_data
def load_kpi_data(file_path: str) -> pd.DataFrame:
    """加载KPI数据（带缓存）"""
    try:
        records = load_kpi_auto(file_path)
        return pd.DataFrame([r.to_dict() for r in records])
    except Exception as e:
        st.error(f"加载KPI数据失败: {e}")
        return pd.DataFrame()


def calculate_overview_stats(kpi_df: pd.DataFrame) -> dict:
    """计算KPI概览统计"""
    if kpi_df.empty:
        return {
            "total_depts": 0,
            "total_kpis": 0,
            "total_records": 0,
            "avg_hospitalization_days": 0,
            "avg_drug_ratio": 0,
            "avg_bed_occupancy": 0
        }

    stats = {
        "total_depts": kpi_df["dept_id"].nunique(),
        "total_kpis": kpi_df["kpi_name"].nunique(),
        "total_records": len(kpi_df),
    }

    # 计算各指标全院均值
    for kpi_name, col_key in [
        ("平均住院日", "avg_hospitalization_days"),
        ("药占比", "avg_drug_ratio"),
        ("床位使用率", "avg_bed_occupancy")
    ]:
        kpi_data = kpi_df[kpi_df["kpi_name"] == kpi_name]
        if not kpi_data.empty:
            stats[col_key] = round(kpi_data["value"].mean(), 2)

    return stats


def main():
    """主应用入口"""

    # 初始化会话状态
    if 'data_loaded' not in st.session_state:
        st.session_state['data_loaded'] = False
    if 'dept_file_path' not in st.session_state:
        st.session_state['dept_file_path'] = None
    if 'kpi_file_path' not in st.session_state:
        st.session_state['kpi_file_path'] = None

    # ========== 侧边栏 ==========
    st.sidebar.title("📊 KPI互评挑战系统")
    st.sidebar.markdown("---")

    # 数据导入区域
    st.sidebar.subheader("📁 数据导入")

    # 科室数据文件上传
    dept_file = st.sidebar.file_uploader(
        "上传科室数据 (CSV)",
        type=["csv"],
        help="科室数据文件，包含科室ID、名称、床位数等"
    )

    # KPI数据文件上传
    kpi_file = st.sidebar.file_uploader(
        "上传KPI数据 (CSV/Excel)",
        type=["csv", "xlsx", "xls"],
        help="KPI数据文件，包含科室、指标、值、时间周期等"
    )

    # 使用示例数据按钮
    use_sample_data = st.sidebar.button("📋 使用示例数据", use_container_width=True)

    # 数据路径状态
    if use_sample_data:
        st.session_state['dept_file_path'] = str(DEFAULT_DEPT_FILE)
        st.session_state['kpi_file_path'] = str(DEFAULT_KPI_FILE)
        st.session_state['data_loaded'] = True
        st.sidebar.success("已加载示例数据")
    elif dept_file is not None:
        # 保存上传的文件
        dept_file_path = DATA_DIR / "uploaded_departments.csv"
        with open(dept_file_path, "wb") as f:
            f.write(dept_file.getvalue())
        st.session_state['dept_file_path'] = str(dept_file_path)
        st.session_state['data_loaded'] = True

        if kpi_file is not None:
            kpi_file_path = DATA_DIR / "uploaded_kpi_data.csv"
            with open(kpi_file_path, "wb") as f:
                f.write(kpi_file.getvalue())
            st.session_state['kpi_file_path'] = str(kpi_file_path)
    elif kpi_file is not None:
        kpi_file_path = DATA_DIR / "uploaded_kpi_data.csv"
        with open(kpi_file_path, "wb") as f:
            f.write(kpi_file.getvalue())
        st.session_state['kpi_file_path'] = str(kpi_file_path)
        st.session_state['data_loaded'] = True

    # 从会话状态获取数据路径
    dept_file_path = st.session_state.get('dept_file_path')
    kpi_file_path = st.session_state.get('kpi_file_path')

    st.sidebar.markdown("---")

    # 科室选择器
    st.sidebar.subheader("🏥 科室筛选")

    # 加载科室列表
    if dept_file_path and Path(dept_file_path).exists():
        dept_df = load_departments(dept_file_path)
        if not dept_df.empty:
            dept_options = dept_df["name"].tolist()
            dept_options.insert(0, "全部科室")
            selected_dept = st.sidebar.selectbox("选择科室", dept_options)
        else:
            selected_dept = "全部科室"
    else:
        selected_dept = "全部科室"

    st.sidebar.markdown("---")
    st.sidebar.info(
        "💡 KPI互评挑战系统帮助您：\n"
        "- 查看科室KPI表现\n"
        "- 进行横向对比分析\n"
        "- 发起和管理挑战\n"
        "- 生成分析报告"
    )

    # ========== 页面导航 ==========
    st.sidebar.markdown("---")
    st.sidebar.subheader("📑 页面导航")

    page_options = ["概览仪表盘", "科室KPI对比", "挑战管理", "科室画像", "趋势分析"]
    selected_page = st.sidebar.radio("选择页面", page_options, index=0)

    # ========== 主页内容 ==========

    if selected_page == "概览仪表盘":
        st.title("📊 KPI互评挑战系统 - 概览仪表盘")
        st.markdown("---")

        # 加载KPI数据
        if kpi_file_path and Path(kpi_file_path).exists():
            kpi_df = load_kpi_data(kpi_file_path)
        else:
            kpi_df = pd.DataFrame()

        if kpi_df.empty:
            st.warning("⚠️ 请先导入KPI数据（上传文件或点击「使用示例数据」）")
            st.markdown("""
            ### 使用说明

            1. **导入数据**：在左侧边栏上传科室数据和KPI数据文件
            2. **使用示例**：点击「使用示例数据」快速体验
            3. **查看统计**：下方面板显示KPI概览统计
            4. **科室对比**：在「科室对比」页面进行详细分析
            5. **发起挑战**：在「挑战管理」页面发起KPI挑战
            """)
        else:
            # 过滤数据（如果选择了特定科室）
            if selected_dept != "全部科室":
                if "科室名称" in kpi_df.columns:
                    kpi_df = kpi_df[kpi_df["科室名称"] == selected_dept]
                elif "dept_id" in kpi_df.columns:
                    # 需要映射科室名称到ID
                    if dept_file_path and Path(dept_file_path).exists():
                        dept_df = load_departments(dept_file_path)
                        dept_name_to_id = dict(zip(dept_df["name"], dept_df["dept_id"]))
                        dept_id = dept_name_to_id.get(selected_dept)
                        if dept_id:
                            kpi_df = kpi_df[kpi_df["dept_id"] == dept_id]

            # 计算概览统计
            stats = calculate_overview_stats(kpi_df)

            # ========== KPI概览统计卡片 ==========
            st.subheader("📈 全院KPI概览")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric(
                    label="参与科室数",
                    value=stats["total_depts"],
                    help="当前数据中包含的科室数量"
                )

            with col2:
                st.metric(
                    label="KPI指标数",
                    value=stats["total_kpis"],
                    help="当前数据中包含的KPI指标数量"
                )

            with col3:
                st.metric(
                    label="数据记录数",
                    value=stats["total_records"],
                    help="当前数据中的总记录条数"
                )

            with col4:
                if "avg_hospitalization_days" in stats:
                    st.metric(
                        label="全院平均住院日",
                        value=f"{stats['avg_hospitalization_days']}天",
                        help="全院平均住院日（越低越好）"
                    )
                else:
                    st.metric(label="全院平均住院日", value="-")

            col5, col6, col7, col8 = st.columns(4)

            with col5:
                if "avg_drug_ratio" in stats:
                    st.metric(
                        label="全院平均药占比",
                        value=f"{stats['avg_drug_ratio']}%",
                        help="全院平均药占比"
                    )
                else:
                    st.metric(label="全院平均药占比", value="-")

            with col6:
                if "avg_bed_occupancy" in stats:
                    st.metric(
                        label="全院平均床位使用率",
                        value=f"{stats['avg_bed_occupancy']}%",
                        help="全院平均床位使用率"
                    )
                else:
                    st.metric(label="全院平均床位使用率", value="-")

            with col7:
                # 挑战总数（需要加载挑战数据）
                st.metric(label="待处理挑战", value="0", help="待回应的挑战数量")

            with col8:
                st.metric(label="已解决挑战", value="0", help="已解决的挑战数量")

            st.markdown("---")

            # ========== KPI指标列表 ==========
            st.subheader("📋 KPI指标说明")

            kpi_info = {
                "平均住院日": {"unit": "天", "direction": "lower", "desc": "患者平均住院天数，越低越好"},
                "床位使用率": {"unit": "%", "direction": "higher", "desc": "床位实际使用率，越高越好"},
                "药占比": {"unit": "%", "direction": "lower", "desc": "药品收入占医疗收入比例，越低越好"},
                "耗占比": {"unit": "%", "direction": "lower", "desc": "耗材收入占医疗收入比例，越低越好"},
                "术前平均住院日": {"unit": "天", "direction": "lower", "desc": "手术前平均住院天数，越低越好"},
                "院内感染率": {"unit": "%", "direction": "lower", "desc": "院内感染发生率，越低越好"},
                "危急值报告率": {"unit": "%", "direction": "higher", "desc": "危急值及时报告率，越高越好"},
                "归档率": {"unit": "%", "direction": "higher", "desc": "病历按时归档率，越高越好"},
                "平均费用": {"unit": "元", "direction": "lower", "desc": "患者平均医疗费用，越低越好"},
                "满意率": {"unit": "%", "direction": "higher", "desc": "患者满意度，越高越好"},
            }

            kpi_cols = st.columns(2)
            for idx, (kpi_name, info) in enumerate(kpi_info.items()):
                with kpi_cols[idx % 2]:
                    direction_icon = "⬇️" if info["direction"] == "lower" else "⬆️"
                    st.markdown(f"**{kpi_name}** {direction_icon}")
                    st.caption(f"{info['desc']} | 单位: {info['unit']}")

            st.markdown("---")

            # ========== 最近数据预览 ==========
            st.subheader("📊 最近数据预览")

            if not kpi_df.empty:
                # 获取最近一个月的数据
                latest_period = kpi_df["time_period"].max() if "time_period" in kpi_df.columns else None
                if latest_period:
                    latest_data = kpi_df[kpi_df["time_period"] == latest_period]
                else:
                    latest_data = kpi_df

                # 重命名列以便于显示
                display_df = latest_data.copy()
                if "dept_id" in display_df.columns:
                    display_df = display_df.rename(columns={"dept_id": "科室ID"})
                if "kpi_name" in display_df.columns:
                    display_df = display_df.rename(columns={"kpi_name": "指标名称"})
                if "value" in display_df.columns:
                    display_df = display_df.rename(columns={"value": "指标值"})
                if "unit" in display_df.columns:
                    display_df = display_df.rename(columns={"unit": "单位"})
                if "time_period" in display_df.columns:
                    display_df = display_df.rename(columns={"time_period": "时间周期"})

                # 处理科室名称
                if "科室ID" in display_df.columns and dept_file_path:
                    dept_df = load_departments(dept_file_path)
                    dept_id_to_name = dict(zip(dept_df["dept_id"], dept_df["name"]))
                    display_df["科室名称"] = display_df["科室ID"].map(dept_id_to_name)

                st.dataframe(
                    display_df.head(20),
                    use_container_width=True,
                    hide_index=True
                )

                if len(display_df) > 20:
                    st.info(f"展示前20条记录，共 {len(display_df)} 条数据")
            else:
                st.info("暂无数据")

    elif selected_page == "科室KPI对比":
        st.title("📊 科室KPI对比")
        st.markdown("---")

        # 加载KPI数据
        if kpi_file_path and Path(kpi_file_path).exists():
            kpi_df = load_kpi_data(kpi_file_path)
        else:
            kpi_df = pd.DataFrame()

        if kpi_df.empty:
            st.warning("⚠️ 请先导入KPI数据（上传文件或点击「使用示例数据」）")
        else:
            # KPI指标信息
            kpi_info = {
                "平均住院日": {"direction": "lower"},
                "床位使用率": {"direction": "higher"},
                "药占比": {"direction": "lower"},
                "耗占比": {"direction": "lower"},
                "术前平均住院日": {"direction": "lower"},
                "院内感染率": {"direction": "lower"},
                "危急值报告率": {"direction": "higher"},
                "归档率": {"direction": "higher"},
                "平均费用": {"direction": "lower"},
                "满意率": {"direction": "higher"},
            }

            # 加载科室数据
            if dept_file_path and Path(dept_file_path).exists():
                dept_df = load_departments(dept_file_path)
                dept_id_to_name = dict(zip(dept_df["dept_id"], dept_df["name"]))
                dept_id_list = dept_df["dept_id"].tolist()
                dept_name_list = dept_df["name"].tolist()
            else:
                st.warning("⚠️ 请先导入科室数据")
                dept_id_list = []
                dept_name_list = []

            # ========== KPI 选择和对比设置 ==========
            col1, col2 = st.columns([1, 1])

            with col1:
                # 指标下拉选择
                kpi_options = list(kpi_info.keys())
                selected_kpi = st.selectbox("选择KPI指标", kpi_options, help="选择要对比的KPI指标")

            with col2:
                # 科室多选
                if dept_name_list:
                    selected_depts = st.multiselect(
                        "选择科室（可多选）",
                        options=dept_name_list,
                        default=dept_name_list[:3] if len(dept_name_list) >= 3 else dept_name_list,
                        help="选择要对比的科室"
                    )
                else:
                    selected_depts = []

            if not selected_depts:
                st.info("请在左侧选择至少一个科室进行对比")
            else:
                # 获取最新时间周期的数据
                latest_period = kpi_df["time_period"].max() if "time_period" in kpi_df.columns else None

                # 筛选数据
                filtered_df = kpi_df[kpi_df["kpi_name"] == selected_kpi]
                if latest_period:
                    filtered_df = filtered_df[filtered_df["time_period"] == latest_period]

                # 计算全院均值
                hospital_mean = filtered_df["value"].mean() if not filtered_df.empty else 0

                # 准备图表数据
                chart_data = []
                for dept_name in selected_depts:
                    dept_id = None
                    for did, dname in zip(dept_id_list, dept_name_list):
                        if dname == dept_name:
                            dept_id = did
                            break
                    if dept_id:
                        dept_data = filtered_df[filtered_df["dept_id"] == dept_id]
                        if not dept_data.empty:
                            value = dept_data["value"].values[0]
                            unit = dept_data["unit"].values[0] if "unit" in dept_data.columns else ""
                            deviation = calculate_deviation(value, hospital_mean)
                            chart_data.append({
                                "科室": dept_name,
                                "指标值": value,
                                "单位": unit,
                                "偏离度": deviation,
                                "全院均值": hospital_mean
                            })

                if chart_data:
                    df_chart = pd.DataFrame(chart_data)

                    # ========== 交互式柱状图 ==========
                    st.subheader(f"📈 {selected_kpi} 科室对比")

                    # 确定颜色：高于均值和低于均值的科室用不同颜色
                    higher_is_better = kpi_info.get(selected_kpi, {}).get("direction", "higher") == "higher"

                    colors = []
                    for _, row in df_chart.iterrows():
                        if higher_is_better:
                            # 越高越好
                            if row["指标值"] >= hospital_mean:
                                colors.append("#2ecc71")  # 绿色-好
                            else:
                                colors.append("#e74c3c")  # 红色-差
                        else:
                            # 越低越好
                            if row["指标值"] <= hospital_mean:
                                colors.append("#2ecc71")  # 绿色-好
                            else:
                                colors.append("#e74c3c")  # 红色-差

                    # 创建 Plotly 柱状图
                    fig = go.Figure()

                    # 添加柱状图
                    fig.add_trace(go.Bar(
                        x=df_chart["科室"],
                        y=df_chart["指标值"],
                        marker_color=colors,
                        text=[f"{v:.2f}{u}" for v, u in zip(df_chart["指标值"], df_chart["单位"])],
                        textposition="outside",
                        name=selected_kpi
                    ))

                    # 添加全院均值参考线
                    fig.add_hline(
                        y=hospital_mean,
                        line_dash="dash",
                        line_color="#3498db",
                        line_width=2,
                        annotation_text=f"全院均值: {hospital_mean:.2f}",
                        annotation_position="top",
                        annotation_font_color="#3498db"
                    )

                    # 更新布局
                    fig.update_layout(
                        xaxis_title="科室",
                        yaxis_title=f"{selected_kpi} ({df_chart['单位'].iloc[0] if not df_chart.empty else ''})",
                        showlegend=False,
                        height=500,
                        margin=dict(t=50, b=50, l=50, r=50)
                    )

                    st.plotly_chart(fig, use_container_width=True)

                    # ========== 偏离度详情表格 ==========
                    st.subheader("📋 偏离度详情")

                    # 创建显示表格
                    display_data = []
                    for _, row in df_chart.iterrows():
                        if row["偏离度"] > 0:
                            deviation_text = f"+{row['偏离度']:.1f}%"
                            deviation_icon = "🔺"
                        elif row["偏离度"] < 0:
                            deviation_text = f"{row['偏离度']:.1f}%"
                            deviation_icon = "🔻"
                        else:
                            deviation_text = "0.0%"
                            deviation_icon = "➖"

                        # 判断好坏
                        if higher_is_better:
                            is_good = row["指标值"] >= hospital_mean
                        else:
                            is_good = row["指标值"] <= hospital_mean

                        status = "✅ 优于均值" if is_good else "⚠️ 劣于均值"

                        display_data.append({
                            "科室": row["科室"],
                            "指标值": f"{row['指标值']:.2f} {row['单位']}",
                            "全院均值": f"{hospital_mean:.2f}",
                            "偏离度": f"{deviation_icon} {deviation_text}",
                            "状态": status
                        })

                    df_display = pd.DataFrame(display_data)
                    st.dataframe(
                        df_display,
                        use_container_width=True,
                        hide_index=True
                    )

                    # ========== 说明 ==========
                    st.markdown("""
                    **说明**：
                    - 🔺/🔻 表示相对于全院均值的偏离方向
                    - 绿色表示优于均值（对该指标而言表现好）
                    - 红色表示劣于均值（对该指标而言表现差）
                    - 虚线为全院均值参考线
                    """)
                else:
                    st.info("暂无该指标数据")

    elif selected_page == "挑战管理":
        st.title("🏆 挑战管理")
        st.markdown("---")

        # 初始化挑战存储
        challenge_store = get_challenge_store()

        # 加载示例挑战数据（如果尚未加载）
        sample_challenges_file = DATA_DIR / "sample_challenges.json"
        if sample_challenges_file.exists() and len(challenge_store.get_challenge_history()) == 0:
            challenge_store.load_challenges_from_json(str(sample_challenges_file))

        # KPI指标列表
        kpi_options = [
            "平均住院日", "床位使用率", "药占比", "耗占比",
            "术前平均住院日", "院内感染率", "危急值报告率",
            "归档率", "平均费用", "满意率"
        ]

        # 加载科室数据用于映射
        dept_df = pd.DataFrame()
        dept_id_to_name = {}
        dept_name_to_id = {}
        if dept_file_path and Path(dept_file_path).exists():
            dept_df = load_departments(dept_file_path)
            if not dept_df.empty:
                dept_id_to_name = dict(zip(dept_df["dept_id"], dept_df["name"]))
                dept_name_to_id = dict(zip(dept_df["name"], dept_df["dept_id"]))

        # ========== Tab 页面 ==========
        tab1, tab2, tab3, tab4 = st.tabs([
            "📝 发起挑战",
            "📋 挑战列表",
            "💬 回应挑战",
            "📊 挑战统计"
        ])

        # ========== Tab 1: 发起挑战 ==========
        with tab1:
            st.subheader("发起新的KPI挑战")

            if dept_df.empty or len(dept_name_to_id) == 0:
                st.warning("⚠️ 请先导入科室数据才能发起挑战")
            else:
                with st.form("challenge_form", clear_on_submit=True):
                    col1, col2 = st.columns(2)

                    with col1:
                        # 发起科室选择
                        initiator_options = list(dept_name_to_id.keys())
                        selected_initiator = st.selectbox(
                            "发起科室",
                            options=initiator_options,
                            help="选择发起挑战的科室"
                        )

                    with col2:
                        # 目标科室选择
                        target_options = [name for name in initiator_options if name != selected_initiator]
                        selected_target = st.selectbox(
                            "目标科室",
                            options=target_options,
                            help="选择被挑战的科室"
                        )

                    # KPI指标选择
                    selected_kpi = st.selectbox(
                        "挑战指标",
                        options=kpi_options,
                        help="选择要挑战的KPI指标"
                    )

                    # 挑战原因
                    reason = st.text_area(
                        "挑战原因",
                        placeholder="请详细说明挑战的理由，包括具体数据和分析依据...",
                        height=120,
                        help="说明发起挑战的具体原因，最好包含数据支撑"
                    )

                    # 证据（可选）
                    evidence = st.text_area(
                        "证据支持（可选）",
                        placeholder="如有相关数据、报表或文件依据，请在此说明...",
                        height=80,
                        help="提供支持挑战的证据材料"
                    )

                    # 提交按钮
                    submitted = st.form_submit_button(
                        "🚀 发起挑战",
                        use_container_width=True
                    )

                    if submitted:
                        if not reason or not reason.strip():
                            st.error("❌ 请填写挑战原因")
                        elif selected_initiator == selected_target:
                            st.error("❌ 不能向自身发起挑战")
                        else:
                            try:
                                initiator_id = dept_name_to_id[selected_initiator]
                                target_id = dept_name_to_id[selected_target]
                                challenge = challenge_store.create_challenge(
                                    initiator_dept=initiator_id,
                                    target_dept=target_id,
                                    kpi_name=selected_kpi,
                                    reason=reason,
                                    evidence=evidence if evidence else None
                                )
                                st.success(f"✅ 挑战已发起！挑战ID: {challenge.challenge_id}")

                                # 保存到文件
                                challenge_store.save_challenges_to_json(str(DATA_DIR / "challenges.json"))

                            except Exception as e:
                                st.error(f"❌ 发起挑战失败: {e}")

            # ========== 快速发起提示 ==========
            st.markdown("---")
            st.markdown("""
            **💡 发起挑战小贴士：**

            1. **数据支撑**：挑战应有具体数据支撑，可先在「科室KPI对比」页面分析数据
            2. **客观公正**：挑战理由应客观中立，基于数据而非主观印象
            3. **建设性目的**：挑战是为了促进改进，而非单纯批评
            4. **可验证性**：提出的问题应该是可以被验证和衡量的
            """)

        # ========== Tab 2: 挑战列表 ==========
        with tab2:
            st.subheader("挑战记录列表")

            # 获取所有挑战
            all_challenges = challenge_store.get_challenge_history()

            if not all_challenges:
                st.info("暂无挑战记录")
            else:
                # 筛选器
                col1, col2 = st.columns(2)

                with col1:
                    filter_status = st.selectbox(
                        "按状态筛选",
                        options=["全部", "待回应", "已回应", "已仲裁"],
                        help="筛选特定状态的挑战"
                    )

                with col2:
                    # 获取所有科室名称用于筛选
                    filter_dept = st.selectbox(
                        "按科室筛选",
                        options=["全部科室"] + list(dept_name_to_id.keys()) if dept_name_to_id else ["全部科室"],
                        help="筛选特定科室的挑战"
                    )

                # 过滤挑战
                filtered_challenges = []
                for c in all_challenges:
                    # 状态过滤
                    if filter_status == "待回应":
                        if not c.is_pending():
                            continue
                    elif filter_status == "已回应":
                        if c.response is None or c.is_resolved():
                            continue
                    elif filter_status == "已仲裁":
                        if not c.is_resolved():
                            continue

                    # 科室过滤
                    if filter_dept != "全部科室":
                        dept_id = dept_name_to_id.get(filter_dept)
                        if dept_id and c.initiator_dept != dept_id and c.target_dept != dept_id:
                            continue

                    filtered_challenges.append(c)

                st.markdown(f"共 **{len(filtered_challenges)}** 条挑战记录")

                # 转换为DataFrame用于显示
                challenge_data = []
                for c in filtered_challenges:
                    initiator_name = dept_id_to_name.get(c.initiator_dept, c.initiator_dept)
                    target_name = dept_id_to_name.get(c.target_dept, c.target_dept)

                    # 状态显示
                    if c.is_pending():
                        status = "⏳ 待回应"
                        status_color = "gray"
                    elif c.is_resolved():
                        if c.verdict == "upheld":
                            status = "✅ 成立"
                        elif c.verdict == "rejected":
                            status = "❌ 不成立"
                        else:
                            status = "↩️ 已撤回"
                        status_color = "green" if c.verdict == "upheld" else "red"
                    else:
                        status = "💬 已回应"
                        status_color = "blue"

                    challenge_data.append({
                        "挑战ID": c.challenge_id,
                        "发起科室": initiator_name,
                        "目标科室": target_name,
                        "指标": c.kpi_name,
                        "状态": status,
                        "发起时间": c.challenge_time.strftime("%Y-%m-%d %H:%M") if c.challenge_time else "-"
                    })

                if challenge_data:
                    df_challenges = pd.DataFrame(challenge_data)
                    st.dataframe(
                        df_challenges,
                        use_container_width=True,
                        hide_index=True
                    )

                    # 挑战详情展示
                    st.markdown("---")
                    st.markdown("**📄 挑战详情（点击挑战ID查看详情）**")

                    selected_challenge_id = st.selectbox(
                        "选择挑战ID查看详情",
                        options=[c.challenge_id for c in filtered_challenges],
                        format_func=lambda x: f"{x} - {dept_id_to_name.get([c for c in filtered_challenges if c.challenge_id == x][0].target_dept, '')}" if filtered_challenges else x
                    )

                    if selected_challenge_id:
                        selected_challenge = challenge_store.get_challenge_by_id(selected_challenge_id)
                        if selected_challenge:
                            initiator_name = dept_id_to_name.get(selected_challenge.initiator_dept, selected_challenge.initiator_dept)
                            target_name = dept_id_to_name.get(selected_challenge.target_dept, selected_challenge.target_dept)

                            col1, col2 = st.columns(2)
                            with col1:
                                st.markdown(f"**发起科室**: {initiator_name}")
                                st.markdown(f"**目标科室**: {target_name}")
                                st.markdown(f"**挑战指标**: {selected_challenge.kpi_name}")

                            with col2:
                                st.markdown(f"**挑战时间**: {selected_challenge.challenge_time.strftime('%Y-%m-%d %H:%M') if selected_challenge.challenge_time else '-'}")
                                st.markdown(f"**当前状态**: {status}")

                            st.markdown(f"**挑战原因**:")
                            st.markdown(f"> {selected_challenge.reason}")

                            if selected_challenge.response:
                                st.markdown(f"**回应内容** ({dept_id_to_name.get(selected_challenge.response.responder_dept, selected_challenge.response.responder_dept)}):")
                                st.markdown(f"> {selected_challenge.response.content}")
                                st.caption(f"回应时间: {selected_challenge.response.response_time.strftime('%Y-%m-%d %H:%M') if selected_challenge.response.response_time else '-'}")

                            if selected_challenge.resolution:
                                st.markdown(f"**仲裁结果**: {selected_challenge.resolution}")
                else:
                    st.info("没有符合条件的挑战记录")

        # ========== Tab 3: 回应挑战 ==========
        with tab3:
            st.subheader("回应KPI挑战")

            # 获取待回应的挑战
            pending_challenges = challenge_store.get_pending_challenges()

            if not pending_challenges:
                st.info("✅ 暂无待回应的挑战")
            else:
                # 选择要回应的挑战
                pending_options = []
                for c in pending_challenges:
                    initiator_name = dept_id_to_name.get(c.initiator_dept, c.initiator_dept)
                    target_name = dept_id_to_name.get(c.target_dept, c.target_dept)
                    pending_options.append(f"{c.challenge_id} - {target_name} 挑战 {c.kpi_name}（发起方: {initiator_name}）")

                selected_pending = st.selectbox(
                    "选择要回应的挑战",
                    options=pending_options
                )

                if selected_pending:
                    # 提取挑战ID
                    challenge_id = selected_pending.split(" - ")[0]
                    selected_challenge = challenge_store.get_challenge_by_id(challenge_id)

                    if selected_challenge:
                        # 显示挑战详情
                        st.markdown("---")
                        st.markdown("**📋 挑战内容**")
                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown(f"**发起科室**: {dept_id_to_name.get(selected_challenge.initiator_dept, selected_challenge.initiator_dept)}")
                            st.markdown(f"**挑战指标**: {selected_challenge.kpi_name}")
                        with col2:
                            st.markdown(f"**发起时间**: {selected_challenge.challenge_time.strftime('%Y-%m-%d %H:%M') if selected_challenge.challenge_time else '-'}")
                        st.markdown(f"**挑战原因**:")
                        st.markdown(f"> {selected_challenge.reason}")

                        # 回应表单
                        st.markdown("---")
                        st.markdown("**💬 填写回应**")

                        with st.form("response_form", clear_on_submit=True):
                            response_content = st.text_area(
                                "回应内容",
                                placeholder="请详细说明对本次挑战的回应，包括解释说明和改进措施...",
                                height=150,
                                help="回应挑战，说明原因或提出改进措施"
                            )

                            submitted = st.form_submit_button(
                                "📤 提交回应",
                                use_container_width=True
                            )

                            if submitted:
                                if not response_content or not response_content.strip():
                                    st.error("❌ 请填写回应内容")
                                else:
                                    success = challenge_store.respond_to_challenge(
                                        challenge_id=challenge_id,
                                        response_content=response_content
                                    )
                                    if success:
                                        st.success("✅ 回应已提交！")
                                        # 保存到文件
                                        challenge_store.save_challenges_to_json(str(DATA_DIR / "challenges.json"))
                                        st.rerun()
                                    else:
                                        st.error("❌ 提交回应失败")

            # 已回应的挑战列表
            st.markdown("---")
            st.subheader("已回应挑战")

            responded = [c for c in challenge_store.get_challenge_history() if c.response and not c.is_resolved()]
            if not responded:
                st.info("暂无已回应但未仲裁的挑战")
            else:
                responded_data = []
                for c in responded:
                    initiator_name = dept_id_to_name.get(c.initiator_dept, c.initiator_dept)
                    target_name = dept_id_to_name.get(c.target_dept, c.target_dept)
                    responded_data.append({
                        "挑战ID": c.challenge_id,
                        "发起科室": initiator_name,
                        "目标科室": target_name,
                        "指标": c.kpi_name,
                        "回应时间": c.response.response_time.strftime("%Y-%m-%d %H:%M") if c.response.response_time else "-"
                    })

                df_responded = pd.DataFrame(responded_data)
                st.dataframe(
                    df_responded,
                    use_container_width=True,
                    hide_index=True
                )

        # ========== Tab 4: 挑战统计 ==========
        with tab4:
            st.subheader("挑战统计概览")

            # 获取统计数据
            stats = challenge_store.get_challenge_statistics()

            # 统计卡片
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric(
                    label="总挑战数",
                    value=stats["total"],
                    help="历史挑战总数"
                )

            with col2:
                st.metric(
                    label="待处理",
                    value=stats["pending"],
                    help="待回应的挑战数量"
                )

            with col3:
                st.metric(
                    label="已成立",
                    value=stats["upheld"],
                    help="挑战成立的次数"
                )

            with col4:
                st.metric(
                    label="已驳回",
                    value=stats["rejected"],
                    help="挑战被驳回的次数"
                )

            # 科室挑战统计
            st.markdown("---")
            st.subheader("科室挑战统计")

            if stats["by_department"]:
                dept_stats_data = []
                for dept_id, dept_stats in stats["by_department"].items():
                    dept_name = dept_id_to_name.get(dept_id, dept_id)
                    dept_stats_data.append({
                        "科室": dept_name,
                        "发起挑战": dept_stats["initiated"],
                        "接收挑战": dept_stats["received"],
                        "总计": dept_stats["initiated"] + dept_stats["received"]
                    })

                df_dept_stats = pd.DataFrame(dept_stats_data)
                df_dept_stats = df_dept_stats.sort_values("总计", ascending=False)

                st.dataframe(
                    df_dept_stats,
                    use_container_width=True,
                    hide_index=True
                )

                # 科室挑战统计柱状图
                fig = go.Figure()

                fig.add_trace(go.Bar(
                    x=df_dept_stats["科室"],
                    y=df_dept_stats["发起挑战"],
                    name="发起挑战",
                    marker_color="#3498db"
                ))

                fig.add_trace(go.Bar(
                    x=df_dept_stats["科室"],
                    y=df_dept_stats["接收挑战"],
                    name="接收挑战",
                    marker_color="#e74c3c"
                ))

                fig.update_layout(
                    title="各科室挑战统计",
                    xaxis_title="科室",
                    yaxis_title="挑战数量",
                    barmode="group",
                    height=400
                )

                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("暂无挑战统计数据")

            # 仲裁结果分布
            st.markdown("---")
            st.subheader("仲裁结果分布")

            verdict_counts = {
                "成立": stats["upheld"],
                "不成立": stats["rejected"],
                "撤回": stats["withdrawn"],
                "待处理": stats["pending"]
            }

            fig_pie = go.Figure(data=[go.Pie(
                labels=list(verdict_counts.keys()),
                values=list(verdict_counts.values()),
                hole=0.4,
                marker_colors=["#2ecc71", "#e74c3c", "#95a5a6", "#f39c12"]
            )])

            fig_pie.update_layout(
                title="挑战仲裁结果分布",
                height=350
            )

            st.plotly_chart(fig_pie, use_container_width=True)

    elif selected_page == "科室画像":
        st.title("👤 科室画像")
        st.markdown("---")

        # 加载数据
        if kpi_file_path and Path(kpi_file_path).exists():
            kpi_df = load_kpi_data(kpi_file_path)
        else:
            kpi_df = pd.DataFrame()

        if dept_file_path and Path(dept_file_path).exists():
            dept_df = load_departments(dept_file_path)
            dept_id_to_name = dict(zip(dept_df["dept_id"], dept_df["name"]))
            dept_name_to_id = dict(zip(dept_df["name"], dept_df["dept_id"]))
        else:
            dept_df = pd.DataFrame()
            dept_id_to_name = {}
            dept_name_to_id = {}

        if kpi_df.empty:
            st.warning("⚠️ 请先导入KPI数据（上传文件或点击「使用示例数据」）")
        elif dept_df.empty:
            st.warning("⚠️ 请先导入科室数据")
        else:
            # 加载挑战数据
            challenge_store = get_challenge_store()
            sample_challenges_file = DATA_DIR / "sample_challenges.json"
            if sample_challenges_file.exists() and len(challenge_store.get_challenge_history()) == 0:
                challenge_store.load_challenges_from_json(str(sample_challenges_file))

            # 转换KPI数据为KPIRecord列表
            kpi_records = []
            for _, row in kpi_df.iterrows():
                kpi_records.append(KPIRecord(
                    dept_id=row["dept_id"],
                    kpi_name=row["kpi_name"],
                    value=row["value"],
                    unit=row.get("unit", ""),
                    time_period=row.get("time_period", "")
                ))

            # 转换科室数据
            from src.data_models import Department
            departments = []
            for _, row in dept_df.iterrows():
                departments.append(Department(
                    dept_id=row["dept_id"],
                    name=row["name"],
                    bed_count=int(row.get("bed_count", 0)) if pd.notna(row.get("bed_count")) else 0,
                    staff_count=int(row.get("staff_count", 0)) if pd.notna(row.get("staff_count")) else 0
                ))

            challenge_history = challenge_store.get_challenge_history()

            # ========== 科室选择 ==========
            col1, col2 = st.columns([1, 2])

            with col1:
                selected_dept_name = st.selectbox(
                    "选择科室",
                    options=list(dept_name_to_id.keys()),
                    help="选择要查看画像的科室"
                )

            selected_dept_id = dept_name_to_id.get(selected_dept_name, "")

            if selected_dept_id:
                # 生成科室画像
                profile = generate_department_profile(selected_dept_id, kpi_records, challenge_history)
                strengths = extract_strengths(selected_dept_id, kpi_records)
                weaknesses = extract_weaknesses(selected_dept_id, kpi_records)
                suggestions = generate_improvement_suggestions(selected_dept_id, kpi_records)

                # ========== 摘要卡片 ==========
                st.subheader("📊 科室概况")

                col1, col2, col3, col4, col5 = st.columns(5)

                with col1:
                    st.metric(
                        label="综合百分位",
                        value=f"{profile.get('overall_percentile', 0):.1f}%",
                        help="该科室的综合表现百分位"
                    )

                with col2:
                    st.metric(
                        label="优势指标",
                        value=len(strengths),
                        help="显著优于全院均值的指标数"
                    )

                with col3:
                    st.metric(
                        label="弱势指标",
                        value=len(weaknesses),
                        help="显著劣于全院均值的指标数"
                    )

                with col4:
                    initiated = profile.get('challenge_summary', {}).get('initiated', 0)
                    st.metric(
                        label="发起挑战",
                        value=initiated,
                        help="该科室发起的挑战次数"
                    )

                with col5:
                    received = profile.get('challenge_summary', {}).get('received', 0)
                    st.metric(
                        label="接收挑战",
                        value=received,
                        help="该科室接收的挑战次数"
                    )

                st.markdown("---")

                # ========== KPI 雷达图 ==========
                st.subheader("🎯 KPI 雷达图")

                # 使用 plotly 生成雷达图
                # 获取该科室的各指标值和全院均值
                dept_records = [r for r in kpi_records if r.dept_id == selected_dept_id]
                kpi_latest = {}
                for record in dept_records:
                    if record.kpi_name not in kpi_latest:
                        kpi_latest[record.kpi_name] = record
                    else:
                        if record.time_period > kpi_latest[record.kpi_name].time_period:
                            kpi_latest[record.kpi_name] = record

                # 过滤有效指标（值不为0）
                valid_kpis = {k: v for k, v in kpi_latest.items() if v.value != 0}

                if len(valid_kpis) >= 3:
                    # 准备雷达图数据
                    categories = list(valid_kpis.keys())
                    dept_values = []
                    hospital_means = []

                    for kpi_name in categories:
                        record = valid_kpis[kpi_name]
                        cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)
                        mean_val = cross_stats.get('mean', 0)

                        # 归一化到0-100
                        min_val = cross_stats.get('min', 0)
                        max_val = cross_stats.get('max', 1)
                        if max_val > min_val:
                            normalized = (record.value - min_val) / (max_val - min_val) * 100
                        else:
                            normalized = 50

                        dept_values.append(normalized)

                        # 全院均值归一化
                        if max_val > min_val:
                            mean_normalized = (mean_val - min_val) / (max_val - min_val) * 100
                        else:
                            mean_normalized = 50
                        hospital_means.append(mean_normalized)

                    # 创建雷达图
                    fig = go.Figure()

                    fig.add_trace(go.Scatterpolar(
                        r=dept_values + [dept_values[0]],  # 闭合
                        theta=categories + [categories[0]],
                        fill='toself',
                        fillcolor='rgba(52, 152, 219, 0.3)',
                        line=dict(color='#3498db', width=2),
                        name=selected_dept_name
                    ))

                    fig.add_trace(go.Scatterpolar(
                        r=hospital_means + [hospital_means[0]],  # 闭合
                        theta=categories + [categories[0]],
                        fill='toself',
                        fillcolor='rgba(149, 165, 165, 0.2)',
                        line=dict(color='#95a5a6', width=1, dash='dash'),
                        name='全院均值'
                    ))

                    fig.update_polars(
                        radialaxis=dict(
                            range=[0, 100],
                            ticksuffix='%'
                        )
                    )

                    fig.update_layout(
                        title=f"{selected_dept_name} KPI 雷达图",
                        height=500,
                        showlegend=True,
                        legend=dict(
                            yanchor="top",
                            y=0.99,
                            xanchor="left",
                            x=0.01
                        )
                    )

                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.info("数据不足以生成雷达图（需要至少3个有效指标）")

                st.markdown("---")

                # ========== 优势指标 ==========
                col1, col2 = st.columns(2)

                with col1:
                    st.subheader("💪 优势指标")

                    if strengths:
                        for s in strengths:
                            direction = "高于" if s['deviation_percent'] > 0 else "低于"
                            st.markdown(f"""
                            <div style="background-color: #d4edda; border-left: 4px solid #28a745; padding: 10px; margin: 5px 0; border-radius: 4px;">
                                <strong>{s['kpi_name']}</strong><br/>
                                <span>当前值: {s['dept_value']}{s.get('unit', '')} | 全院均值: {s['mean_value']}{s.get('unit', '')}</span><br/>
                                <span>{direction}均值 {abs(s['deviation_percent']):.1f}% | 排名第 {s['rank']}/{s['total_depts']}（百分位 {s['percentile']:.1f}%）</span>
                            </div>
                            """, unsafe_allow_html=True)
                    else:
                        st.info("暂无显著优势指标")

                with col2:
                    st.subheader("📉 弱势指标")

                    if weaknesses:
                        for w in weaknesses:
                            direction = "高于" if w.get('is_above', False) else "低于"
                            st.markdown(f"""
                            <div style="background-color: #f8d7da; border-left: 4px solid #dc3545; padding: 10px; margin: 5px 0; border-radius: 4px;">
                                <strong>{w['kpi_name']}</strong><br/>
                                <span>当前值: {w['dept_value']}{w.get('unit', '')} | 全院均值: {w['mean_value']}{w.get('unit', '')}</span><br/>
                                <span>{direction}均值 {abs(w['deviation_percent']):.1f}% | 排名第 {w['rank']}/{w['total_depts']}（百分位 {w['percentile']:.1f}%）</span>
                            </div>
                            """, unsafe_allow_html=True)
                    else:
                        st.info("暂无显著弱势指标")

                st.markdown("---")

                # ========== 改进建议 ==========
                st.subheader("💡 改进建议")

                if suggestions:
                    for i, suggestion in enumerate(suggestions, 1):
                        st.markdown(f"{i}. {suggestion}")
                else:
                    st.info("暂无改进建议")

                st.markdown("---")

                # ========== 挑战历史 ==========
                st.subheader("🏆 挑战历史")

                dept_challenges = [c for c in challenge_history
                                   if c.initiator_dept == selected_dept_id or c.target_dept == selected_dept_id]

                if dept_challenges:
                    challenge_data = []
                    for c in dept_challenges:
                        role = "发起" if c.initiator_dept == selected_dept_id else "接收"
                        target_name = dept_id_to_name.get(c.target_dept, c.target_dept) if c.initiator_dept == selected_dept_id else dept_id_to_name.get(c.initiator_dept, c.initiator_dept)

                        if c.is_pending():
                            status = "⏳ 待回应"
                        elif c.is_resolved():
                            if c.verdict == "upheld":
                                status = "✅ 成立"
                            elif c.verdict == "rejected":
                                status = "❌ 不成立"
                            else:
                                status = "↩️ 已撤回"
                        else:
                            status = "💬 已回应"

                        challenge_data.append({
                            "角色": role,
                            "对方科室": target_name,
                            "指标": c.kpi_name,
                            "状态": status,
                            "时间": c.challenge_time.strftime("%Y-%m-%d") if c.challenge_time else "-"
                        })

                    df_challenges = pd.DataFrame(challenge_data)
                    st.dataframe(df_challenges, use_container_width=True, hide_index=True)
                else:
                    st.info("暂无挑战记录")

                st.markdown("---")

                # ========== 报告下载 ==========
                st.subheader("📥 报告下载")

                col1, col2 = st.columns(2)

                with col1:
                    st.markdown("**科室报告下载**")

                    # 生成并提供科室HTML报告下载
                    if st.button("生成科室报告", use_container_width=True):
                        with st.spinner("正在生成科室报告..."):
                            try:
                                report_path = generate_department_report(
                                    selected_dept_id,
                                    kpi_records,
                                    challenge_history,
                                    departments,
                                    charts_dir=str(REPORTS_DIR)
                                )

                                # 读取报告内容用于下载
                                with open(report_path, 'r', encoding='utf-8') as f:
                                    report_content = f.read()

                                st.session_state[f'dept_report_{selected_dept_id}'] = report_content
                                st.session_state[f'dept_report_path_{selected_dept_id}'] = report_path
                                st.success(f"✅ 科室报告已生成！")
                            except Exception as e:
                                st.error(f"❌ 生成报告失败: {e}")

                    # 提供下载按钮
                    if st.session_state.get(f'dept_report_{selected_dept_id}'):
                        report_content = st.session_state[f'dept_report_{selected_dept_id}']
                        dept_name_for_file = selected_dept_name.replace(' ', '_')
                        st.download_button(
                            label="⬇️ 下载科室HTML报告",
                            data=report_content,
                            file_name=f"科室画像报告_{dept_name_for_file}.html",
                            mime="text/html",
                            use_container_width=True
                        )

                    # CSV导出
                    if st.button("导出CSV数据", use_container_width=True):
                        # 导出该科室的KPI数据
                        dept_kpi_data = []
                        for kpi_name, record in kpi_latest.items():
                            cross_stats = calculate_cross_department_stats(kpi_records, kpi_name)
                            dept_kpi_data.append({
                                "科室": selected_dept_name,
                                "指标": kpi_name,
                                "值": record.value,
                                "单位": record.unit,
                                "全院均值": cross_stats.get('mean', 0),
                                "百分位": calculate_peer_percentile(selected_dept_id, kpi_name, kpi_records)
                            })

                        df_export = pd.DataFrame(dept_kpi_data)
                        csv_content = df_export.to_csv(index=False, encoding='utf-8-sig')
                        st.session_state['dept_csv_data'] = csv_content
                        st.success("✅ CSV数据已准备！")

                    if st.session_state.get('dept_csv_data'):
                        csv_content = st.session_state['dept_csv_data']
                        st.download_button(
                            label="⬇️ 下载CSV",
                            data=csv_content,
                            file_name=f"{selected_dept_name}_KPI数据.csv",
                            mime="text/csv",
                            use_container_width=True
                        )

                with col2:
                    st.markdown("**全院报告下载**")

                    if st.button("生成全院报告", use_container_width=True):
                        with st.spinner("正在生成全院报告..."):
                            try:
                                # 先生成所有图表
                                generate_all_charts(kpi_records, challenge_history, charts_dir=str(REPORTS_DIR))

                                # 生成全院报告
                                full_report_path = generate_full_report(
                                    departments,
                                    kpi_records,
                                    challenge_history,
                                    charts_dir=str(REPORTS_DIR)
                                )

                                # 生成挑战汇总报告
                                challenge_report_path = generate_challenge_summary_report(
                                    challenge_history,
                                    departments,
                                    charts_dir=str(REPORTS_DIR)
                                )

                                st.session_state['full_report_path'] = full_report_path
                                st.session_state['challenge_report_path'] = challenge_report_path
                                st.success("✅ 全院报告已生成！")
                            except Exception as e:
                                st.error(f"❌ 生成报告失败: {e}")

                    # 全院报告下载
                    if st.session_state.get('full_report_path'):
                        full_report_path = st.session_state['full_report_path']
                        with open(full_report_path, 'r', encoding='utf-8') as f:
                            full_report_content = f.read()

                        st.download_button(
                            label="⬇️ 下载全院HTML报告",
                            data=full_report_content,
                            file_name="全院KPI综合报告.html",
                            mime="text/html",
                            use_container_width=True
                        )

                    # 挑战汇总报告下载
                    if st.session_state.get('challenge_report_path'):
                        challenge_report_path = st.session_state['challenge_report_path']
                        with open(challenge_report_path, 'r', encoding='utf-8') as f:
                            challenge_report_content = f.read()

                        st.download_button(
                            label="⬇️ 下载挑战汇总报告",
                            data=challenge_report_content,
                            file_name="挑战汇总报告.html",
                            mime="text/html",
                            use_container_width=True
                        )

                st.markdown("---")

                # ========== 报告预览 ==========
                st.subheader("👁️ 报告预览")

                preview_tab1, preview_tab2 = st.tabs(["科室报告预览", "全院报告预览"])

                with preview_tab1:
                    if st.session_state.get(f'dept_report_{selected_dept_id}'):
                        report_content = st.session_state[f'dept_report_{selected_dept_id}']
                        # 显示HTML预览（使用iframe）
                        st.components.v1.html(report_content, height=600, scrolling=True)
                    else:
                        st.info("请点击上方「生成科室报告」按钮生成预览")

                with preview_tab2:
                    if st.session_state.get('full_report_path'):
                        full_report_path = st.session_state['full_report_path']
                        with open(full_report_path, 'r', encoding='utf-8') as f:
                            full_report_content = f.read()
                        st.components.v1.html(full_report_content, height=600, scrolling=True)
                    else:
                        st.info("请点击上方「生成全院报告」按钮生成预览")

    elif selected_page == "趋势分析":
        st.title("📈 趋势分析")
        st.markdown("---")

        # 加载KPI数据
        if kpi_file_path and Path(kpi_file_path).exists():
            kpi_df = load_kpi_data(kpi_file_path)
        else:
            kpi_df = pd.DataFrame()

        if kpi_df.empty:
            st.warning("⚠️ 请先导入KPI数据（上传文件或点击「使用示例数据」）")
        else:
            # KPI指标列表
            kpi_info = {
                "平均住院日": {"unit": "天", "direction": "lower"},
                "床位使用率": {"unit": "%", "direction": "higher"},
                "药占比": {"unit": "%", "direction": "lower"},
                "耗占比": {"unit": "%", "direction": "lower"},
                "术前平均住院日": {"unit": "天", "direction": "lower"},
                "院内感染率": {"unit": "%", "direction": "lower"},
                "危急值报告率": {"unit": "%", "direction": "higher"},
                "归档率": {"unit": "%", "direction": "higher"},
                "平均费用": {"unit": "元", "direction": "lower"},
                "满意率": {"unit": "%", "direction": "higher"},
            }

            # 加载科室数据
            if dept_file_path and Path(dept_file_path).exists():
                dept_df = load_departments(dept_file_path)
                dept_id_to_name = dict(zip(dept_df["dept_id"], dept_df["name"]))
                dept_name_to_id = dict(zip(dept_df["name"], dept_df["dept_id"]))
                dept_name_list = dept_df["name"].tolist()
            else:
                dept_df = pd.DataFrame()
                dept_id_to_name = {}
                dept_name_to_id = {}
                dept_name_list = []

            # ========== 科室和指标选择 ==========
            col1, col2 = st.columns([1, 1])

            with col1:
                if dept_name_list:
                    selected_dept_name = st.selectbox(
                        "选择科室",
                        options=dept_name_list,
                        help="选择要分析趋势的科室"
                    )
                else:
                    st.warning("⚠️ 请先导入科室数据")
                    selected_dept_name = None

            with col2:
                kpi_options = list(kpi_info.keys())
                selected_kpi = st.selectbox(
                    "选择KPI指标",
                    options=kpi_options,
                    help="选择要分析趋势的指标"
                )

            if selected_dept_name and selected_kpi:
                selected_dept_id = dept_name_to_id.get(selected_dept_name)

                # 筛选该科室该指标的数据
                dept_kpi_df = kpi_df[
                    (kpi_df["dept_id"] == selected_dept_id) &
                    (kpi_df["kpi_name"] == selected_kpi)
                ].copy()

                if dept_kpi_df.empty:
                    st.warning(f"暂无 {selected_dept_name} 的 {selected_kpi} 数据")
                else:
                    # 按时间排序
                    dept_kpi_df = dept_kpi_df.sort_values("time_period")

                    # 计算全院均值
                    all_dept_kpi = kpi_df[kpi_df["kpi_name"] == selected_kpi]
                    hospital_mean = all_dept_kpi["value"].mean()

                    # 获取该指标全院统计
                    cross_stats = calculate_cross_department_stats(
                        [KPIRecord(
                            dept_id=row["dept_id"],
                            kpi_name=row["kpi_name"],
                            value=row["value"],
                            unit=row.get("unit", ""),
                            time_period=row.get("time_period", "")
                        ) for _, row in kpi_df[kpi_df["kpi_name"] == selected_kpi].iterrows()],
                        selected_kpi
                    )

                    # 检测异常点
                    values = dept_kpi_df["value"].tolist()
                    time_periods = dept_kpi_df["time_period"].tolist()
                    zscore_outlier_indices = detect_outliers_by_zscore(values, threshold=2.0)
                    iqr_outlier_indices = detect_outliers_by_iqr(values)

                    # 合并异常索引
                    anomaly_indices = set(zscore_outlier_indices) | set(iqr_outlier_indices)

                    # 检测趋势异常
                    is_trend_anomaly = detect_trend_anomaly(values)

                    # ========== 异常摘要统计 ==========
                    st.subheader("📊 异常检测摘要")

                    col1, col2, col3, col4 = st.columns(4)

                    with col1:
                        current_value = values[-1] if values else 0
                        unit = dept_kpi_df["unit"].iloc[0] if "unit" in dept_kpi_df.columns and len(dept_kpi_df) > 0 else kpi_info.get(selected_kpi, {}).get("unit", "")
                        st.metric(
                            label=f"当前{selected_kpi}",
                            value=f"{current_value:.2f}{unit}",
                            delta=f"{current_value - hospital_mean:.2f}{unit}",
                            help="最新周期的指标值"
                        )

                    with col2:
                        st.metric(
                            label="全院均值",
                            value=f"{hospital_mean:.2f}{unit}",
                            help="全院该指标平均值"
                        )

                    with col3:
                        direction = kpi_info.get(selected_kpi, {}).get("direction", "higher")
                        if direction == "lower":
                            deviation = hospital_mean - current_value
                            deviation_pct = (deviation / hospital_mean * 100) if hospital_mean != 0 else 0
                            status = "优于均值" if deviation >= 0 else "劣于均值"
                        else:
                            deviation = current_value - hospital_mean
                            deviation_pct = (deviation / hospital_mean * 100) if hospital_mean != 0 else 0
                            status = "优于均值" if deviation >= 0 else "劣于均值"
                        st.metric(
                            label="偏离状态",
                            value=status,
                            help="相对于全院均值的表现"
                        )

                    with col4:
                        st.metric(
                            label="异常点数",
                            value=len(anomaly_indices),
                            help="检测到的异常时间点数量"
                        )

                    st.markdown("---")

                    # ========== 时序折线图 ==========
                    st.subheader(f"📈 {selected_dept_name} - {selected_kpi} 趋势图")

                    # 准备图表数据
                    fig = go.Figure()

                    # 主折线
                    fig.add_trace(go.Scatter(
                        x=time_periods,
                        y=values,
                        mode="lines+markers",
                        name=selected_kpi,
                        line=dict(color="#3498db", width=2),
                        marker=dict(size=8)
                    ))

                    # 全院均值参考线
                    fig.add_hline(
                        y=hospital_mean,
                        line_dash="dash",
                        line_color="#e74c3c",
                        line_width=2,
                        annotation_text=f"全院均值: {hospital_mean:.2f}",
                        annotation_position="top",
                        annotation_font_color="#e74c3c"
                    )

                    # 添加标准差上下界
                    std_val = cross_stats.get("std", 0)
                    if std_val > 0:
                        fig.add_hline(
                            y=hospital_mean + std_val,
                            line_dash="dot",
                            line_color="#f39c12",
                            line_width=1,
                            annotation_text=f"+1σ: {hospital_mean + std_val:.2f}",
                            annotation_position="right",
                            annotation_font_color="#f39c12"
                        )
                        fig.add_hline(
                            y=hospital_mean - std_val,
                            line_dash="dot",
                            line_color="#f39c12",
                            line_width=1,
                            annotation_text=f"-1σ: {hospital_mean - std_val:.2f}",
                            annotation_position="right",
                            annotation_font_color="#f39c12"
                        )

                    # 高亮异常点
                    for idx in anomaly_indices:
                        if idx < len(values):
                            fig.add_vline(
                                x=time_periods[idx],
                                line=dict(color="rgba(231, 76, 60, 0.3)", width=20),
                                line_dash="solid"
                            )
                            fig.add_trace(go.Scatter(
                                x=[time_periods[idx]],
                                y=[values[idx]],
                                mode="markers",
                                marker=dict(
                                    size=15,
                                    color="#e74c3c",
                                    symbol="circle",
                                    line=dict(color="white", width=2)
                                ),
                                name=f"异常点: {time_periods[idx]}" if idx == list(anomaly_indices)[0] else None,
                                showlegend=(idx == list(anomaly_indices)[0])
                            ))

                    # 更新布局
                    fig.update_layout(
                        xaxis_title="时间周期",
                        yaxis_title=f"{selected_kpi} ({unit})",
                        height=450,
                        margin=dict(t=50, b=50, l=50, r=100),
                        legend=dict(
                            orientation="h",
                            yanchor="bottom",
                            y=1.02,
                            xanchor="right",
                            x=1
                        ),
                        hovermode="x unified"
                    )

                    st.plotly_chart(fig, use_container_width=True)

                    # ========== 异常详情 ==========
                    if anomaly_indices or is_trend_anomaly:
                        st.subheader("⚠️ 异常详情")

                        anomaly_data = []
                        for idx in sorted(anomaly_indices):
                            if idx < len(values):
                                # 判断异常类型
                                anomaly_type = []
                                if idx in zscore_outlier_indices:
                                    anomaly_type.append("Z-score")
                                if idx in iqr_outlier_indices:
                                    anomaly_type.append("IQR")

                                anomaly_data.append({
                                    "时间周期": time_periods[idx],
                                    "指标值": f"{values[idx]:.2f}{unit}",
                                    "偏离均值": f"{values[idx] - hospital_mean:.2f}{unit}",
                                    "异常类型": "+".join(anomaly_type)
                                })

                        if anomaly_data:
                            df_anomaly = pd.DataFrame(anomaly_data)
                            st.dataframe(
                                df_anomaly,
                                use_container_width=True,
                                hide_index=True
                            )

                        # 趋势异常提示
                        if is_trend_anomaly:
                            st.warning(
                                f"⚠️ 检测到趋势异常：{selected_dept_name} 的 {selected_kpi} "
                                f"呈现出持续上升或下降趋势，建议关注。"
                            )
                    else:
                        st.success(f"✅ {selected_dept_name} 的 {selected_kpi} 未检测到显著异常")

                    st.markdown("---")

                    # ========== 数据明细 ==========
                    st.subheader("📋 数据明细")

                    # 准备显示数据
                    display_data = []
                    for i, (period, value) in enumerate(zip(time_periods, values)):
                        is_anomaly = i in anomaly_indices
                        deviation = value - hospital_mean
                        deviation_pct = (deviation / hospital_mean * 100) if hospital_mean != 0 else 0

                        display_data.append({
                            "时间周期": period,
                            "指标值": f"{value:.2f}{unit}",
                            "全院均值": f"{hospital_mean:.2f}{unit}",
                            "偏离度": f"{deviation:+.2f}{unit} ({deviation_pct:+.1f}%)",
                            "状态": "⚠️ 异常" if is_anomaly else "✅ 正常"
                        })

                    df_display = pd.DataFrame(display_data)
                    st.dataframe(
                        df_display,
                        use_container_width=True,
                        hide_index=True
                    )

                    # ========== 指标说明 ==========
                    st.markdown("---")
                    st.markdown(f"""
                    **指标说明**：

                    - **指标方向**: {"越低越好" if kpi_info[selected_kpi]["direction"] == "lower" else "越高越好"}
                    - **单位**: {kpi_info[selected_kpi]["unit"]}
                    - **异常检测方法**: Z-score（阈值2.0）+ IQR（四分位距）
                    - **红色标记点**: 检测到的异常时间点
                    - **红色虚线**: 全院均值参考线
                    - **橙色点线**: ±1 标准差范围
                    """)

                    # ========== 多指标对比趋势 ==========
                    st.markdown("---")
                    st.subheader("🔄 多指标对比趋势")

                    # 选择要对比的指标
                    multi_kpis = st.multiselect(
                        "选择多个指标进行趋势对比（最多5个）",
                        options=[k for k in kpi_options if k != selected_kpi],
                        default=[],
                        help="选择多个指标查看同一科室的趋势对比"
                    )

                    if multi_kpis and len(multi_kpis) <= 5:
                        # 获取时间周期（取公共的时间周期）
                        all_periods = set()
                        for kpi_name in [selected_kpi] + multi_kpis:
                            kpi_data = kpi_df[
                                (kpi_df["dept_id"] == selected_dept_id) &
                                (kpi_df["kpi_name"] == kpi_name)
                            ]
                            if not kpi_data.empty:
                                all_periods.update(kpi_data["time_period"].tolist())

                        sorted_periods = sorted(list(all_periods))

                        # 创建对比图
                        fig_multi = go.Figure()

                        # 添加当前选中的指标
                        fig_multi.add_trace(go.Scatter(
                            x=time_periods,
                            y=values,
                            mode="lines+markers",
                            name=selected_kpi,
                            line=dict(width=2)
                        ))

                        colors = ["#2ecc71", "#9b59b6", "#e67e22", "#1abc9c"]
                        for idx, kpi_name in enumerate(multi_kpis[:5]):
                            kpi_data = kpi_df[
                                (kpi_df["dept_id"] == selected_dept_id) &
                                (kpi_df["kpi_name"] == kpi_name)
                            ].sort_values("time_period")

                            if not kpi_data.empty:
                                fig_multi.add_trace(go.Scatter(
                                    x=kpi_data["time_period"].tolist(),
                                    y=kpi_data["value"].tolist(),
                                    mode="lines+markers",
                                    name=kpi_name,
                                    line=dict(color=colors[idx % len(colors)], width=2)
                                ))

                        fig_multi.update_layout(
                            xaxis_title="时间周期",
                            yaxis_title="指标值",
                            height=400,
                            legend=dict(
                                orientation="h",
                                yanchor="bottom",
                                y=1.02,
                                xanchor="right",
                                x=1
                            ),
                            hovermode="x unified"
                        )

                        st.plotly_chart(fig_multi, use_container_width=True)
                    elif len(multi_kpis) > 5:
                        st.info("最多只能选择5个指标进行对比")

            else:
                st.info("请在左侧选择科室和指标开始分析")


if __name__ == "__main__":
    main()