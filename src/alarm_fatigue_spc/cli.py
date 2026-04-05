"""Click CLI 客户端 - 监护仪报警疲劳SPC分析命令行工具。

支持通过命令行分析CSV/Excel格式的报警数据，生成HTML格式的SPC分析报告。
"""

import sys

import click

from alarm_fatigue_spc import __version__
from alarm_fatigue_spc.loader import (
    aggregate_by_shift,
    detect_response_timeout,
    filter_by_severity,
    load_alarm_data,
    parse_timestamp,
)
from alarm_fatigue_spc.report_generator import generate_html_report
from alarm_fatigue_spc.spc_engine import export_json, run_spc_analysis


@click.group()
@click.version_option(version=__version__, prog_name="alarm-fatigue-spc")
def cli():
    """ICU监护仪报警疲劳SPC分析器 CLI 工具。

    使用统计过程控制（SPC）X-bar控制图分析ICU监护仪报警频次异常时段，
    结合护士响应记录，输出报警疲劳高风险时段清单，供护理部和设备科决策。
    """
    pass


@cli.command()
@click.option(
    "--input", "-i",
    "input_path",
    required=True,
    type=click.Path(exists=True),
    help="输入CSV或Excel文件路径"
)
@click.option(
    "--output", "-o",
    "output_path",
    default="alarm_spc_report.html",
    type=click.Path(),
    help="输出HTML报告路径（默认：alarm_spc_report.html）"
)
@click.option(
    "--department", "-d",
    "department",
    default=None,
    help="按科室筛选（如ICU-1、ICU-2、ICU-3）"
)
@click.option(
    "--severity", "-s",
    "severity",
    default=None,
    type=click.Choice(["critical", "warning", "info"], case_sensitive=False),
    help="按严重级别筛选（critical/warning/info）"
)
@click.option(
    "--shift",
    "shift",
    default=None,
    type=click.Choice(["白班", "中班", "夜班"], case_sensitive=False),
    help="按班次筛选（白班/中班/夜班）"
)
@click.option(
    "--chart", "-c",
    "chart_path",
    default=None,
    type=click.Path(),
    help="导出控制图到指定路径（SVG格式）"
)
@click.option(
    "--sigma",
    "sigma",
    default=3.0,
    type=float,
    help="控制限的σ倍数（默认：3.0）"
)
@click.option(
    "--trend-n",
    "trend_n",
    default=5,
    type=int,
    help="趋势检测连续上升点数阈值（默认：5）"
)
@click.option(
    "--min-samples",
    "min_samples",
    default=10,
    type=int,
    help="最小样本数阈值（默认：10）"
)
@click.option(
    "--response-threshold",
    "response_threshold",
    default=5,
    type=int,
    help="护士响应超时阈值（分钟，默认：5）"
)
@click.option(
    "--institution",
    "institution",
    default="",
    help="机构名称（显示在报告页眉和页脚）"
)
@click.option(
    "--format",
    "output_format",
    default="html",
    type=click.Choice(["html", "json"], case_sensitive=False),
    help="输出格式：html 或 json（默认：html）"
)
def analyze(
    input_path: str,
    output_path: str,
    department: str,
    severity: str,
    shift: str,
    chart_path: str,
    sigma: float,
    trend_n: int,
    min_samples: int,
    response_threshold: int,
    institution: str,
    output_format: str,
):
    """分析报警数据并生成SPC报告。

    示例：

        alarm-fatigue-spc analyze --input data/alarm_sample.csv --output report.html

        alarm-fatigue-spc analyze -i data/alarm.xlsx -d ICU-1 -s critical -o icu1_report.html
    """
    try:
        # 1. 加载数据
        click.echo(f"[*] 加载数据: {input_path}")
        df = load_alarm_data(input_path)

        # 2. 解析时间戳
        df = parse_timestamp(df)

        # 3. 按科室筛选
        if department:
            df = df[df["department"] == department]
            if len(df) == 0:
                click.echo(f"[!] 警告：科室 '{department}' 无数据", err=True)

        # 4. 按严重级别筛选
        if severity:
            df = filter_by_severity(df, severity.lower())

        # 5. 按班次筛选
        if shift:
            shift_normalized = shift.lower()
            if shift_normalized in ["白班", "中班", "夜班"]:
                df = df[df["shift"] == shift_normalized]

        if len(df) == 0:
            click.echo("[!] 错误：筛选后无数据可分析", err=True)
            sys.exit(1)

        click.echo(f"[*] 加载记录数: {len(df)}")

        # 6. 聚合数据
        agg_df = aggregate_by_shift(df)
        click.echo(f"[*] 聚合后记录数: {len(agg_df)}")

        # 7. 运行SPC分析
        click.echo(f"[*] 运行SPC分析 (sigma={sigma}, trend_n={trend_n}, min_samples={min_samples})...")
        spc_results = run_spc_analysis(
            agg_df,
            group_col="department",
            count_col="alarm_count",
            shift_col="shift",
            sigma=sigma,
            trend_n=trend_n,
            min_samples=min_samples,
        )

        # 8. 准备响应超时数据
        timeout_df = detect_response_timeout(df, threshold_minutes=response_threshold)

        # 9. 生成报告
        click.echo(f"[*] 生成报告: {output_path}")
        if output_format == "json":
            control_params = {
                "sigma": sigma,
                "trend_n": trend_n,
                "min_samples": min_samples,
                "response_threshold": response_threshold,
            }
            metadata = {
                "data_source": str(input_path),
                "department_filter": department,
                "severity_filter": severity,
                "shift_filter": shift,
                "institution": institution,
            }
            export_json(
                spc_results=spc_results,
                output_path=output_path,
                control_params=control_params,
                metadata=metadata,
            )
        else:
            generate_html_report(
                spc_results=spc_results,
                response_timeout_df=timeout_df,
                output_path=output_path,
                title="ICU监护仪报警疲劳SPC分析报告",
                institution_name=institution,
                raw_data=df,
            )

        # 10. 输出摘要
        anomalies = spc_results[spc_results["is_anomaly"]]
        click.echo("\n[+] 分析完成!")
        click.echo(f"    总记录数: {len(spc_results)}")
        click.echo(f"    异常记录数: {len(anomalies)}")
        if len(anomalies) > 0:
            click.echo(f"    异常率: {len(anomalies) / len(spc_results) * 100:.1f}%")
            click.echo(f"\n[!] 发现 {len(anomalies)} 个高风险时段:")
            for _, row in anomalies.iterrows():
                anomaly_desc = row.get("anomaly_type", "")
                if anomaly_desc == "mean_shift_high":
                    desc = "均值漂移（报警次数超高）"
                elif anomaly_desc == "mean_shift_low":
                    desc = "均值漂移（报警次数异常低）"
                elif anomaly_desc == "trend":
                    desc = "连续上升趋势"
                else:
                    desc = "未知"
                shift_info = f"[{row.get('shift', '')}]" if "shift" in row and row["shift"] else ""
                click.echo(
                    f"      - {row['department']}{shift_info}: "
                    f"{row['alarm_count']}次报警 ({desc})"
                )

        if chart_path:
            click.echo(f"[*] 控制图已导出到: {chart_path}")

        click.echo(f"\n[+] 报告已保存至: {output_path}")

    except FileNotFoundError as e:
        click.echo(f"[!] 文件未找到: {e}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"[!] 数据格式错误: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"[!] 分析失败: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    cli()
