"""报告生成模块 - 生成 HTML 格式的 SPC 分析报告。

使用 Jinja2 模板生成台账式 HTML 报告，包含控制图、异常时段表格和护士响应超时记录。
"""

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import io
import os
from datetime import datetime

import matplotlib.pyplot as plt
from jinja2 import Environment, FileSystemLoader, select_autoescape


def generate_control_chart_svg(
    df: pd.DataFrame,
    department: str,
    shift_col: str | None = "shift",
    count_col: str = "alarm_count",
) -> str:
    """生成单个科室的 SPC 控制图 SVG。

    Args:
        df: SPC 结果 DataFrame
        department: 科室名称
        shift_col: 班次列名
        count_col: 计数列名

    Returns:
        SVG 字符串
    """
    dept_data = df[df["department"] == department].copy()

    if shift_col and shift_col in dept_data.columns:
        shifts = dept_data[shift_col].unique()
    else:
        shifts = [None]

    fig, ax = plt.subplots(figsize=(10, 4))

    colors = {"白班": "#2196F3", "中班": "#FF9800", "夜班": "#9C27B0"}

    for shift in shifts:
        if shift is not None:
            data = dept_data[dept_data[shift_col] == shift].sort_values("alarm_date")
            label = shift
            color = colors.get(shift, "#607D8B")
        else:
            data = dept_data.sort_values("alarm_date")
            label = department
            color = "#2196F3"

        if len(data) == 0:
            continue

        x = range(len(data))
        y = data[count_col].values

        # 绘制数据点
        anomaly_mask = data["is_anomaly"].values if "is_anomaly" in data.columns else [False] * len(data)

        for _i, (xi, yi, is_anom) in enumerate(zip(x, y, anomaly_mask, strict=False)):
            if is_anom:
                ax.scatter(xi, yi, color="red", s=80, zorder=5, marker="o")
            else:
                ax.scatter(xi, yi, color=color, s=40, zorder=3)

        ax.plot(x, y, color=color, linewidth=1.5, alpha=0.7, label=label)

        # 绘制控制限
        if len(data) > 0:
            ucl = data["ucl"].iloc[0]
            lcl = data["lcl"].iloc[0]
            mean = data["mean"].iloc[0]
            ax.axhline(y=ucl, color="red", linestyle="--", linewidth=1, alpha=0.8, label=f"UCL={ucl:.1f}")
            ax.axhline(y=lcl, color="red", linestyle="--", linewidth=1, alpha=0.8, label=f"LCL={lcl:.1f}")
            ax.axhline(y=mean, color="green", linestyle="-", linewidth=1, alpha=0.8, label=f"CL={mean:.1f}")

    ax.set_xlabel("样本序号")
    ax.set_ylabel("报警次数")
    ax.set_title(f"SPC 控制图 - {department}")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()

    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)

    svg_content = buf.getvalue()
    buf.close()

    return svg_content


def generate_multi_department_chart_svg(
    df: pd.DataFrame,
    count_col: str = "alarm_count",
) -> str:
    """生成多科室对比的控制图（分组柱状图）。

    Args:
        df: SPC 结果 DataFrame
        count_col: 计数列名

    Returns:
        SVG 字符串
    """
    dept_shift_counts = (
        df.groupby(["department", "shift"])[count_col]
        .mean()
        .reset_index()
    )

    fig, ax = plt.subplots(figsize=(10, 5))

    departments = dept_shift_counts["department"].unique()
    shifts = ["白班", "中班", "夜班"]
    bar_width = 0.25
    x = range(len(departments))

    colors = {"白班": "#2196F3", "中班": "#FF9800", "夜班": "#9C27B0"}

    for i, shift in enumerate(shifts):
        shift_data = dept_shift_counts[dept_shift_counts["shift"] == shift]
        values = []
        for dept in departments:
            match = shift_data[shift_data["department"] == dept]
            values.append(match[count_col].values[0] if len(match) > 0 else 0)
        ax.bar([xi + i * bar_width for xi in x], values, bar_width, label=shift, color=colors.get(shift, "#607D8B"))

    ax.set_xlabel("科室")
    ax.set_ylabel("平均报警次数")
    ax.set_title("各科室各班次平均报警次数对比")
    ax.set_xticks([xi + bar_width for xi in x])
    ax.set_xticklabels(departments)
    ax.legend()
    ax.grid(True, alpha=0.3, axis="y")

    plt.tight_layout()

    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)

    svg_content = buf.getvalue()
    buf.close()

    return svg_content


def generate_multi_department_overlay_svg(
    df: pd.DataFrame,
    count_col: str = "alarm_count",
    shift_col: str = "shift",
) -> str:
    """生成多科室对比的 SPC 控制图（叠加显示在同一图中）。

    将所有科室的控制图叠加显示在同一坐标系中，便于横向对比各科室的
    报警趋势、控制限和异常情况。

    Args:
        df: SPC 结果 DataFrame
        count_col: 计数列名
        shift_col: 班次列名

    Returns:
        SVG 字符串
    """
    departments = sorted(df["department"].unique())
    if len(departments) == 0:
        return "<p>无科室数据</p>"

    shifts = ["白班", "中班", "夜班"]
    dept_colors = {"ICU-1": "#1976D2", "ICU-2": "#388E3C", "ICU-3": "#D32F2F"}

    fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=False)
    fig.suptitle("多科室 SPC 控制图横向对比", fontsize=14, fontweight="bold")

    for ax_idx, shift in enumerate(shifts):
        ax = axes[ax_idx]
        shift_data = df[df[shift_col] == shift].copy()

        for dept in departments:
            dept_data = shift_data[shift_data["department"] == dept].sort_values("alarm_date")

            if len(dept_data) == 0:
                continue

            x = range(len(dept_data))
            y = dept_data[count_col].values
            color = dept_colors.get(dept, "#607D8B")

            # 绘制数据点
            anomaly_mask = dept_data["is_anomaly"].values if "is_anomaly" in dept_data.columns else [False] * len(dept_data)

            for _i, (xi, yi, is_anom) in enumerate(zip(x, y, anomaly_mask, strict=False)):
                if is_anom:
                    ax.scatter(xi, yi, color="red", s=80, zorder=5, marker="o")
                else:
                    ax.scatter(xi, yi, color=color, s=40, zorder=3)

            ax.plot(x, y, color=color, linewidth=1.5, alpha=0.7, label=dept)

            # 绘制控制限
            if len(dept_data) > 0:
                ucl = dept_data["ucl"].iloc[0]
                lcl = dept_data["lcl"].iloc[0]
                mean = dept_data["mean"].iloc[0]
                ax.axhline(y=ucl, color=color, linestyle="--", linewidth=1, alpha=0.6)
                ax.axhline(y=lcl, color=color, linestyle="--", linewidth=1, alpha=0.6)
                ax.axhline(y=mean, color=color, linestyle="-", linewidth=1, alpha=0.4)

        ax.set_xlabel("样本序号")
        ax.set_ylabel("报警次数")
        ax.set_title(f"{shift} 各科室对比")
        ax.legend(loc="upper right", fontsize=8)
        ax.grid(True, alpha=0.3)

    plt.tight_layout()

    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)

    svg_content = buf.getvalue()
    buf.close()

    return svg_content


def generate_multi_department_comparison_table(df: pd.DataFrame) -> list:
    """生成多科室对比汇总表数据。

    Args:
        df: SPC 结果 DataFrame

    Returns:
        包含对比汇总数据的列表
    """
    departments = sorted(df["department"].unique())
    shifts = ["白班", "中班", "夜班"]

    comparison_data = []
    for dept in departments:
        dept_data = df[df["department"] == dept]
        for shift in shifts:
            shift_data = dept_data[dept_data["shift"] == shift]
            if len(shift_data) == 0:
                continue

            anomalies = shift_data[shift_data["is_anomaly"]]
            comparison_data.append({
                "department": dept,
                "shift": shift,
                "mean": shift_data["mean"].iloc[0] if "mean" in shift_data.columns else 0,
                "ucl": shift_data["ucl"].iloc[0] if "ucl" in shift_data.columns else 0,
                "lcl": shift_data["lcl"].iloc[0] if "lcl" in shift_data.columns else 0,
                "max_alarm": shift_data["alarm_count"].max(),
                "min_alarm": shift_data["alarm_count"].min(),
                "anomaly_count": len(anomalies),
                "anomaly_rate": f"{len(anomalies) / len(shift_data) * 100:.1f}%" if len(shift_data) > 0 else "0%",
                "anomaly_types": ", ".join(anomalies["anomaly_type"].unique()) if len(anomalies) > 0 else "",
            })

    return comparison_data


def generate_alarm_type_pie_chart(dist_df: pd.DataFrame) -> str:
    """生成报警类型分布饼图（按科室分面）。

    Args:
        dist_df: 报警类型分布 DataFrame，包含 department、alarm_type、count 列

    Returns:
        SVG 字符串
    """
    if dist_df is None or len(dist_df) == 0:
        return "<p>无报警类型数据</p>"

    departments = sorted(dist_df["department"].unique())
    n_depts = len(departments)

    if n_depts == 0:
        return "<p>无科室数据</p>"

    # 每行最多显示3个科室的饼图
    n_cols = min(3, n_depts)
    n_rows = (n_depts + n_cols - 1) // n_cols

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 5 * n_rows))
    if n_depts == 1:
        axes = [axes]
    elif n_rows == 1:
        axes = axes.reshape(1, -1)

    colors = ["#2196F3", "#FF9800", "#4CAF50", "#9C27B0", "#F44336", "#00BCD4", "#FF5722", "#607D8B"]

    for idx, dept in enumerate(departments):
        row = idx // n_cols
        col = idx % n_cols
        ax = axes[row][col]

        dept_data = dist_df[dist_df["department"] == dept]
        alarm_types = dept_data["alarm_type"].values
        counts = dept_data["count"].values

        if len(alarm_types) == 0:
            ax.text(0.5, 0.5, f"{dept}\n无数据", ha="center", va="center", fontsize=12)
            ax.set_title(dept)
            continue

        # 取前8种报警类型，其余归为"其他"
        if len(alarm_types) > 8:
            top_indices = counts.argsort()[-7:]
            other_count = sum(counts[i] for i in range(len(counts)) if i not in top_indices)
            selected_types = list(alarm_types[top_indices]) + ["其他"]
            selected_counts = list(counts[top_indices]) + [other_count]
            selected_colors = [colors[i % len(colors)] for i in range(len(selected_types) - 1)] + ["#BDBDBD"]
        else:
            selected_types = list(alarm_types)
            selected_counts = list(counts)
            selected_colors = [colors[i % len(colors)] for i in range(len(alarm_types))]

        wedges, texts, autotexts = ax.pie(
            selected_counts,
            labels=None,
            autopct="%1.1f%%",
            colors=selected_colors,
            startangle=90,
            pctdistance=0.75,
        )
        for autotext in autotexts:
            autotext.set_fontsize(8)
        ax.set_title(f"{dept}", fontsize=11, fontweight="bold")
        ax.legend(wedges, selected_types, loc="center left", bbox_to_anchor=(1, 0.5), fontsize=7)

    # 隐藏多余的子图
    for idx in range(n_depts, len(axes.flat)):
        axes.flat[idx].set_visible(False)

    plt.tight_layout()

    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)

    svg_content = buf.getvalue()
    buf.close()

    return svg_content


def generate_alarm_type_bar_chart(dist_df: pd.DataFrame) -> str:
    """生成报警类型分布柱状图（按科室分组）。

    Args:
        dist_df: 报警类型分布 DataFrame，包含 department、alarm_type、count 列

    Returns:
        SVG 字符串
    """
    if dist_df is None or len(dist_df) == 0:
        return "<p>无报警类型数据</p>"

    departments = sorted(dist_df["department"].unique())
    alarm_types = sorted(dist_df["alarm_type"].unique())

    if len(departments) == 0 or len(alarm_types) == 0:
        return "<p>无数据</p>"

    n_depts = len(departments)
    bar_width = 0.8 / n_depts

    fig, ax = plt.subplots(figsize=(max(10, len(alarm_types) * 1.5), 6))

    x = range(len(alarm_types))
    dept_colors = {"ICU-1": "#1976D2", "ICU-2": "#388E3C", "ICU-3": "#D32F2F"}

    for i, dept in enumerate(departments):
        dept_data = dist_df[dist_df["department"] == dept]
        values = []
        for at in alarm_types:
            match = dept_data[dept_data["alarm_type"] == at]
            values.append(match["count"].values[0] if len(match) > 0 else 0)
        ax.bar([xi + i * bar_width for xi in x], values, bar_width, label=dept, color=dept_colors.get(dept, "#607D8B"))

    ax.set_xlabel("报警类型")
    ax.set_ylabel("报警次数")
    ax.set_title("各科室报警类型分布对比")
    ax.set_xticks([xi + bar_width * (n_depts - 1) / 2 for xi in x])
    ax.set_xticklabels(alarm_types, rotation=30, ha="right")
    ax.legend()
    ax.grid(True, alpha=0.3, axis="y")

    plt.tight_layout()

    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)

    svg_content = buf.getvalue()
    buf.close()

    return svg_content


def generate_anomaly_table_svg(df: pd.DataFrame) -> str:
    """生成异常时段表格的 SVG 图片版本（备用，用于无 HTML 表格时）。

    Args:
        df: 高风险时段 DataFrame

    Returns:
        SVG 字符串
    """
    anomalies = df[df["is_anomaly"]].copy()
    if len(anomalies) == 0:
        return "<p>无异常时段</p>"

    fig, ax = plt.subplots(figsize=(12, max(2, len(anomalies) * 0.5 + 1)))
    ax.axis("off")

    headers = ["科室", "班次", "报警次数", "异常类型", "UCL", "LCL"]

    table_data = []
    for _, row in anomalies.iterrows():
        table_data.append([
            str(row.get("department", "")),
            str(row.get("shift", "")),
            str(int(row.get("alarm_count", 0))),
            str(row.get("anomaly_type", "")),
            f"{row.get('ucl', 0):.1f}",
            f"{row.get('lcl', 0):.1f}",
        ])

    table = ax.table(
        cellText=table_data,
        colLabels=headers,
        cellLoc="center",
        loc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.2, 1.5)

    plt.tight_layout()

    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)

    svg_content = buf.getvalue()
    buf.close()

    return svg_content


def get_suggestion(anomaly_type: str, alarm_count: int, ucl: float) -> str:
    """根据异常类型生成建议。

    Args:
        anomaly_type: 异常类型
        alarm_count: 报警次数
        ucl: 控制上限

    Returns:
        建议字符串
    """
    if anomaly_type == "mean_shift_high":
        excess = alarm_count - ucl
        return f"报警次数超过UCL{excess:.0f}次，建议检查设备报警阈值设置或增加护士配置"
    elif anomaly_type == "mean_shift_low":
        return "报警次数异常偏低，建议检查设备连接状态或数据采集是否正常"
    elif anomaly_type == "trend":
        return "检测到连续上升趋势，存在报警疲劳风险，建议关注护士工作负荷"
    return "建议持续观察"


def prepare_response_timeout_data(df: pd.DataFrame, threshold_minutes: int = 5) -> pd.DataFrame:
    """准备响应超时数据。

    Args:
        df: 原始报警 DataFrame
        threshold_minutes: 超时阈值（分钟）

    Returns:
        超时记录 DataFrame
    """
    if "nurse_confirm_time" not in df.columns or "alarm_timestamp" not in df.columns:
        return pd.DataFrame()

    df = df.copy()
    df["alarm_timestamp"] = pd.to_datetime(df["alarm_timestamp"], errors="coerce")
    df["nurse_confirm_time"] = pd.to_datetime(df["nurse_confirm_time"], errors="coerce")

    df["response_minutes"] = (df["nurse_confirm_time"] - df["alarm_timestamp"]).dt.total_seconds() / 60

    timeout_df = df[df["response_minutes"] > threshold_minutes].copy()
    timeout_df = timeout_df.sort_values("response_minutes", ascending=False)

    return timeout_df[["department", "bed_no", "alarm_timestamp", "alarm_type", "severity", "response_minutes", "shift"]]


def generate_html_report(
    spc_results: pd.DataFrame,
    response_timeout_df: pd.DataFrame,
    output_path: str,
    title: str = "ICU监护仪报警疲劳SPC分析报告",
    generated_by: str = "AlarmFatigueSPCAnalyzer",
    institution_name: str = "",
    raw_data: pd.DataFrame | None = None,
) -> str:
    """生成 HTML 格式的分析报告。

    Args:
        spc_results: SPC 分析结果 DataFrame
        response_timeout_df: 护士响应超时记录 DataFrame
        output_path: 输出 HTML 文件路径
        title: 报告标题
        generated_by: 生成工具名称
        institution_name: 机构名称
        raw_data: 原始报警数据 DataFrame，用于报警类型分布分析

    Returns:
        输出的文件路径
    """
    from alarm_fatigue_spc.loader import (
        calculate_alarm_type_distribution,
    )

    template_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "templates")
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html", "xml"]),
    )

    try:
        template = env.get_template("report_template.html")
    except Exception as err:
        raise FileNotFoundError(f"模板文件不存在: {template_dir}/report_template.html") from err

    departments = spc_results["department"].unique() if "department" in spc_results.columns else []

    control_charts = {}
    for dept in departments:
        try:
            svg = generate_control_chart_svg(spc_results, dept)
            control_charts[dept] = svg
        except Exception:
            control_charts[dept] = ""

    try:
        multi_chart_svg = generate_multi_department_chart_svg(spc_results)
    except Exception:
        multi_chart_svg = ""

    try:
        multi_dept_overlay_svg = generate_multi_department_overlay_svg(spc_results)
    except Exception:
        multi_dept_overlay_svg = ""

    try:
        multi_dept_comparison = generate_multi_department_comparison_table(spc_results)
    except Exception:
        multi_dept_comparison = []

    # 报警类型分布分析
    alarm_type_pie_svg = ""
    alarm_type_bar_svg = ""
    alarm_type_dist_table = []
    if raw_data is not None and len(raw_data) > 0:
        try:
            alarm_type_dist = calculate_alarm_type_distribution(raw_data)
            alarm_type_pie_svg = generate_alarm_type_pie_chart(alarm_type_dist)
            alarm_type_bar_svg = generate_alarm_type_bar_chart(alarm_type_dist)
            # 转换为列表格式供模板使用
            alarm_type_dist_table = alarm_type_dist.to_dict("records")
        except Exception:
            alarm_type_dist_table = []

    anomalies = spc_results[spc_results["is_anomaly"]].copy()
    anomaly_records = []
    for _, row in anomalies.iterrows():
        anomaly_records.append({
            "department": row.get("department", ""),
            "shift": row.get("shift", ""),
            "alarm_count": int(row.get("alarm_count", 0)),
            "anomaly_type": row.get("anomaly_type", ""),
            "ucl": row.get("ucl", 0),
            "lcl": row.get("lcl", 0),
            "suggestion": get_suggestion(row.get("anomaly_type", ""), row.get("alarm_count", 0), row.get("ucl", 0)),
        })

    spc_summary = {
        "total_records": len(spc_results),
        "anomaly_count": len(anomalies),
        "anomaly_rate": f"{len(anomalies) / len(spc_results) * 100:.1f}%" if len(spc_results) > 0 else "0%",
        "departments": list(departments),
    }

    timeout_summary = {
        "total": len(response_timeout_df),
        "by_department": response_timeout_df.groupby("department").size().to_dict() if len(response_timeout_df) > 0 else {},
    }

    context = {
        "title": title,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "generated_by": generated_by,
        "institution_name": institution_name,
        "spc_results": spc_results,
        "control_charts": control_charts,
        "multi_chart_svg": multi_chart_svg,
        "multi_dept_overlay_svg": multi_dept_overlay_svg,
        "multi_dept_comparison": multi_dept_comparison,
        "anomaly_records": anomaly_records,
        "spc_summary": spc_summary,
        "response_timeout_df": response_timeout_df,
        "timeout_summary": timeout_summary,
        "alarm_type_pie_svg": alarm_type_pie_svg,
        "alarm_type_bar_svg": alarm_type_bar_svg,
        "alarm_type_dist_table": alarm_type_dist_table,
    }

    html_content = template.render(**context)

    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    return output_path
