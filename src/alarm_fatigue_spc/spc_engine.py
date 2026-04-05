"""SPC分析引擎 - 使用统计过程控制(SPC)方法分析监护仪报警数据。

实现X-bar控制图、控制限计算、均值漂移检测和趋势异常检测。
"""

from typing import Any

import pandas as pd


def calculate_control_limits(series: pd.Series, sigma: float = 3.0, min_samples: int = 10) -> dict[str, float]:
    """计算控制限（UCL/LCL）和中心线（CL）。

    使用3σ原则计算控制上限(UCL)和控制下限(LCL)。

    Args:
        series: 数值序列（如每个班次的报警次数）
        sigma: 控制限的σ倍数，默认3.0（3σ原则）
        min_samples: 最小样本数，默认10。若样本数不足，sufficient_samples 为 False。

    Returns:
        包含以下键的字典：
        - mean: 序列均值（中心线CL）
        - std: 序列标准差
        - ucl: 控制上限（Upper Control Limit）
        - lcl: 控制下限（Lower Control Limit）
        - sufficient_samples: 样本数是否充足
    """
    if len(series) == 0:
        return {"mean": 0.0, "std": 0.0, "ucl": 0.0, "lcl": 0.0, "sufficient_samples": False}

    sufficient = len(series) >= min_samples

    mean = series.mean()
    std = series.std(ddof=1) if len(series) > 1 else 0.0

    ucl = mean + sigma * std
    lcl = mean - sigma * std

    # LCL 不能为负数（报警次数不能为负）
    lcl = max(lcl, 0.0)

    return {
        "mean": float(mean),
        "std": float(std),
        "ucl": float(ucl),
        "lcl": float(lcl),
        "sufficient_samples": sufficient,
    }


def detect_mean_shift(
    series: pd.Series,
    limits: dict[str, float],
    index: pd.Index | None = None
) -> list[dict[str, Any]]:
    """检测超出控制限的点（均值漂移异常）。

    Args:
        series: 数值序列
        limits: calculate_control_limits 返回的控制限字典
        index: 可选，序列的索引（用于保留原始索引信息）

    Returns:
        异常点列表，每个异常点包含：
        - index: 原始索引位置
        - value: 异常值
        - limit_violated: 违反的控制限（'UCL' 或 'LCL'）
        - deviation: 偏离中心线的程度
    """
    anomalies = []
    ucl = limits["ucl"]
    lcl = limits["lcl"]
    mean = limits["mean"]

    if index is None:
        index = series.index

    for _i, (idx, val) in enumerate(zip(index, series, strict=False)):
        if val > ucl:
            anomalies.append({
                "index": idx,
                "value": float(val),
                "limit_violated": "UCL",
                "deviation": float(val - mean),
            })
        elif val < lcl:
            anomalies.append({
                "index": idx,
                "value": float(val),
                "limit_violated": "LCL",
                "deviation": float(val - mean),
            })

    return anomalies


def detect_trend(
    series: pd.Series,
    n: int = 5,
    index: pd.Index | None = None
) -> list[dict[str, Any]]:
    """检测连续上升趋势（趋势异常）。

    当连续n个点呈现上升趋势时触发报警。

    Args:
        series: 数值序列
        n: 连续上升点数阈值，默认5
        index: 可选，序列的索引

    Returns:
        趋势异常列表，每个异常包含：
        - start_index: 趋势起始位置
        - end_index: 趋势结束位置
        - points: 趋势包含的点数量
        - trend_values: 上升过程中的值列表
    """
    anomalies = []
    values = series.values
    if index is None:
        index = series.index

    if len(values) < n:
        return anomalies

    i = 0
    while i <= len(values) - n:
        # 检查从位置i开始的n个点是否连续上升
        is_trend = True
        trend_values = [values[i]]
        for j in range(1, n):
            if values[i + j] <= values[i + j - 1]:
                is_trend = False
                break
            trend_values.append(values[i + j])

        if is_trend:
            anomalies.append({
                "start_index": index[i],
                "end_index": index[i + n - 1],
                "points": n,
                "trend_values": [float(v) for v in trend_values],
            })
            # 移动窗口，避免重复检测（每次移动n个点）
            i += n
        else:
            i += 1

    return anomalies


def run_spc_analysis(
    df: pd.DataFrame,
    group_col: str = "department",
    count_col: str = "alarm_count",
    shift_col: str | None = "shift",
    sigma: float = 3.0,
    trend_n: int = 5,
    min_samples: int = 10,
) -> pd.DataFrame:
    """运行完整的SPC分析。

    对每个科室（或按科室+班次分组）的报警数据进行SPC分析，
    检测均值漂移和趋势异常。

    Args:
        df: 包含聚合后报警数据的DataFrame
        group_col: 分组列（如科室名称）
        count_col: 计数列（如报警次数）
        shift_col: 可选，班次列（如需按科室+班次分析则指定）
        sigma: 控制限的σ倍数，默认3.0
        trend_n: 趋势检测的连续上升点数，默认5
        min_samples: 最小样本数，默认10。若样本数不足，该分组不进行异常检测。

    Returns:
        分析结果DataFrame，包含列：
        - department: 科室名称
        - shift: 班次（如果shift_col指定）
        - alarm_count: 报警次数
        - alarm_date: 日期
        - is_anomaly: 是否异常
        - anomaly_type: 异常类型（'mean_shift_high', 'mean_shift_low', 'trend', ''）
        - ucl/lcl/mean: 控制限值
        - sufficient_samples: 样本数是否充足
    """
    # 确定分组列
    if shift_col and shift_col in df.columns:
        group_cols = [group_col, shift_col]
    else:
        group_cols = [group_col]

    # 确保数据按时间排序
    if "alarm_date" in df.columns:
        df = df.sort_values(["department", shift_col] if shift_col else ["department", "alarm_date"])

    results = []

    # 对每个分组进行SPC分析
    for group_key, group_df in df.groupby(group_cols):
        if shift_col:
            department, shift = group_key if isinstance(group_key, tuple) else (group_key, None)
        else:
            department = group_key
            shift = None

        # 计算控制限
        limits = calculate_control_limits(group_df[count_col], sigma=sigma, min_samples=min_samples)

        # 检测均值漂移（仅在样本数充足时进行）
        mean_shift_anomalies = []
        if limits.get("sufficient_samples", True):
            mean_shift_anomalies = detect_mean_shift(
                group_df[count_col],
                limits,
                index=group_df.index
            )

        # 建立异常点映射
        anomaly_map: dict[int, dict[str, Any]] = {}
        for anomaly in mean_shift_anomalies:
            idx = anomaly["index"]
            anomaly_map[idx] = {
                "is_anomaly": True,
                "anomaly_type": (
                    "mean_shift_high"
                    if anomaly["limit_violated"] == "UCL"
                    else "mean_shift_low"
                ),
            }

        # 检测趋势异常
        trend_anomalies = detect_trend(group_df[count_col], n=trend_n, index=group_df.index)

        # 标记趋势异常点
        for trend in trend_anomalies:
            # 趋势起始点到结束点的所有点都标记为趋势异常
            start_idx = trend["start_index"]
            end_idx = trend["end_index"]
            for _i, idx in enumerate(group_df.index):
                if start_idx <= idx <= end_idx:
                    if idx not in anomaly_map:
                        anomaly_map[idx] = {
                            "is_anomaly": True,
                            "anomaly_type": "trend",
                        }
                    # 如果已有异常（均值漂移），不覆盖

        # 构建结果
        for idx, row in group_df.iterrows():
            anomaly_info = anomaly_map.get(idx, {"is_anomaly": False, "anomaly_type": ""})

            result = {
                "department": department,
                "alarm_count": int(row[count_col]),
                "alarm_date": row.get("alarm_date", None),
                "is_anomaly": anomaly_info["is_anomaly"],
                "anomaly_type": anomaly_info["anomaly_type"],
                "ucl": limits["ucl"],
                "lcl": limits["lcl"],
                "mean": limits["mean"],
                "sufficient_samples": limits.get("sufficient_samples", True),
            }
            if shift_col:
                result["shift"] = shift

            results.append(result)

    return pd.DataFrame(results)


def get_anomaly_summary(spc_results: pd.DataFrame) -> dict[str, Any]:
    """获取异常分析摘要。

    Args:
        spc_results: run_spc_analysis 返回的DataFrame

    Returns:
        包含异常摘要的字典：
        - total_records: 总记录数
        - anomaly_count: 异常记录数
        - anomaly_rate: 异常率
        - by_department: 按科室统计的异常数
        - by_type: 按异常类型统计的异常数
    """
    total = len(spc_results)
    anomalies = spc_results[spc_results["is_anomaly"]]

    summary = {
        "total_records": total,
        "anomaly_count": len(anomalies),
        "anomaly_rate": len(anomalies) / total if total > 0 else 0.0,
        "by_department": anomalies.groupby("department").size().to_dict() if len(anomalies) > 0 else {},
        "by_type": anomalies.groupby("anomaly_type").size().to_dict() if len(anomalies) > 0 else {},
    }

    return summary


def get_high_risk_periods(
    spc_results: pd.DataFrame,
    min_alarm_count: int | None = None
) -> pd.DataFrame:
    """获取高风险时段清单。

    筛选出异常时段，便于护理部和设备科决策。

    Args:
        spc_results: run_spc_analysis 返回的DataFrame
        min_alarm_count: 可选，最小报警次数阈值

    Returns:
        高风险时段DataFrame，按报警次数降序排列
    """
    high_risk = spc_results[
        (spc_results["is_anomaly"]) &
        (spc_results["anomaly_type"] != "")
    ].copy()

    if min_alarm_count is not None:
        high_risk = high_risk[high_risk["alarm_count"] >= min_alarm_count]

    high_risk = high_risk.sort_values("alarm_count", ascending=False)

    return high_risk


def export_json(
    spc_results: pd.DataFrame,
    output_path: str,
    control_params: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """将SPC分析结果导出为JSON格式，便于第三方系统对接。

    Args:
        spc_results: run_spc_analysis 返回的DataFrame
        output_path: 输出JSON文件路径
        control_params: 可选，控制参数（sigma、trend_n、min_samples 等）
        metadata: 可选，元数据（分析时间、数据源等）
    """
    import json
    from datetime import datetime

    # 构建异常记录列表
    anomaly_records = []
    for _, row in spc_results.iterrows():
        record = {
            "department": row["department"],
            "alarm_count": int(row["alarm_count"]),
            "alarm_date": str(row.get("alarm_date", "")) if pd.notna(row.get("alarm_date")) else None,
            "is_anomaly": bool(row["is_anomaly"]),
            "anomaly_type": str(row["anomaly_type"]) if row["anomaly_type"] else None,
            "ucl": float(row["ucl"]),
            "lcl": float(row["lcl"]),
            "mean": float(row["mean"]),
            "sufficient_samples": bool(row.get("sufficient_samples", True)),
        }
        if "shift" in row and pd.notna(row.get("shift")):
            record["shift"] = str(row["shift"])
        anomaly_records.append(record)

    # 构建摘要统计
    anomalies = spc_results[spc_results["is_anomaly"]]
    total = len(spc_results)

    summary = {
        "total_records": total,
        "anomaly_count": len(anomalies),
        "anomaly_rate": round(len(anomalies) / total, 4) if total > 0 else 0.0,
        "anomaly_by_department": (
            anomalies.groupby("department").size().to_dict()
            if len(anomalies) > 0 else {}
        ),
        "anomaly_by_type": (
            anomalies.groupby("anomaly_type").size().to_dict()
            if len(anomalies) > 0 else {}
        ),
    }

    # 异常时段清单（仅异常记录）
    high_risk_records = []
    if len(anomalies) > 0:
        for _, row in anomalies.iterrows():
            record = {
                "department": row["department"],
                "alarm_count": int(row["alarm_count"]),
                "alarm_date": str(row.get("alarm_date", "")) if pd.notna(row.get("alarm_date")) else None,
                "anomaly_type": str(row["anomaly_type"]) if row["anomaly_type"] else None,
                "ucl": float(row["ucl"]),
                "lcl": float(row["lcl"]),
                "mean": float(row["mean"]),
            }
            if "shift" in row and pd.notna(row.get("shift")):
                record["shift"] = str(row["shift"])
            high_risk_records.append(record)

    # 组装完整输出
    output = {
        "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "control_params": control_params or {},
        "metadata": metadata or {},
        "summary": summary,
        "anomaly_records": anomaly_records,
        "high_risk_periods": high_risk_records,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
