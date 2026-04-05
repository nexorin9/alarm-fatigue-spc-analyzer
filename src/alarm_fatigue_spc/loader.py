"""数据加载模块 - 负责加载和预处理监护仪报警数据。

支持从 CSV/Excel 格式加载数据，按科室+班次聚合，过滤和解析功能。
"""

from pathlib import Path

import pandas as pd


def load_alarm_data(file_path: str) -> pd.DataFrame:
    """加载报警数据文件（CSV 或 Excel 格式）。

    Args:
        file_path: 数据文件路径，支持 .csv、.xlsx、.xls 格式

    Returns:
        包含报警记录的 DataFrame

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 文件格式不支持
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"数据文件不存在: {file_path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(file_path)
    elif suffix in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
    else:
        raise ValueError(f"不支持的文件格式: {suffix}，仅支持 .csv、.xlsx、.xls")

    return df


def parse_timestamp(df: pd.DataFrame) -> pd.DataFrame:
    """解析 alarm_timestamp 字段，转换为 datetime 类型。

    Args:
        df: 包含 alarm_timestamp 列的 DataFrame

    Returns:
        解析后的 DataFrame，新增 hour、date 列
    """
    df = df.copy()
    df["alarm_timestamp"] = pd.to_datetime(df["alarm_timestamp"], errors="coerce")
    df["alarm_date"] = df["alarm_timestamp"].dt.date
    df["alarm_hour"] = df["alarm_timestamp"].dt.hour
    return df


def filter_by_severity(df: pd.DataFrame, severity: str | None = None) -> pd.DataFrame:
    """按严重级别过滤报警记录。

    Args:
        df: 包含 severity 列的 DataFrame
        severity: 严重级别过滤条件，可选值：critical、warning、info

    Returns:
        过滤后的 DataFrame，若 severity 为 None 则返回原 DataFrame
    """
    if severity is None:
        return df
    return df[df["severity"] == severity]


def aggregate_by_shift(df: pd.DataFrame) -> pd.DataFrame:
    """按科室+班次聚合报警次数。

    统计每个科室在每个班次的报警记录数量，用于 SPC 分析。

    Args:
        df: 包含 department 和 shift 列的 DataFrame

    Returns:
        聚合后的 DataFrame，包含列：
        - department: 科室名称
        - shift: 班次
        - alarm_count: 报警次数
        - alarm_date: 日期（用于时序分析）
    """
    df = df.copy()

    # 确保 timestamp 已解析
    if "alarm_timestamp" not in df.columns or not pd.api.types.is_datetime64_any_dtype(df["alarm_timestamp"]):
        df = parse_timestamp(df)

    # 按科室、班次、日期聚合
    agg_df = df.groupby(["department", "shift", "alarm_date"]).size().reset_index(name="alarm_count")

    # 排序：科室、班次、日期
    agg_df = agg_df.sort_values(["department", "shift", "alarm_date"]).reset_index(drop=True)

    return agg_df


def get_departments(df: pd.DataFrame) -> list[str]:
    """获取数据中的所有科室列表。

    Args:
        df: 包含 department 列的 DataFrame

    Returns:
        不重复的科室名称列表
    """
    return sorted(df["department"].dropna().unique().tolist())


def get_shifts(df: pd.DataFrame) -> list[str]:
    """获取数据中的所有班次列表。

    Args:
        df: 包含 shift 列的 DataFrame

    Returns:
        不重复的班次名称列表
    """
    return sorted(df["shift"].dropna().unique().tolist())


def calculate_response_time(df: pd.DataFrame) -> pd.DataFrame:
    """计算每条报警记录的护士响应时间。

    响应时间 = 护士确认时间 - 报警时间。

    Args:
        df: 包含 alarm_timestamp 和 nurse_confirm_time 列的 DataFrame

    Returns:
        新增 response_minutes 列的 DataFrame（不修改原数据）
    """
    df = df.copy()
    if "alarm_timestamp" in df.columns:
        df["alarm_timestamp"] = pd.to_datetime(df["alarm_timestamp"], errors="coerce")
    if "nurse_confirm_time" in df.columns:
        df["nurse_confirm_time"] = pd.to_datetime(df["nurse_confirm_time"], errors="coerce")
    if "alarm_timestamp" in df.columns and "nurse_confirm_time" in df.columns:
        df["response_minutes"] = (df["nurse_confirm_time"] - df["alarm_timestamp"]).dt.total_seconds() / 60
    else:
        df["response_minutes"] = float("nan")
    return df


def detect_response_timeout(df: pd.DataFrame, threshold_minutes: int = 5) -> pd.DataFrame:
    """检测护士响应超时的报警记录。

    响应超时定义为：护士确认时间 - 报警时间 > threshold_minutes。

    Args:
        df: 包含 alarm_timestamp 和 nurse_confirm_time 列的 DataFrame
        threshold_minutes: 超时阈值（分钟），默认 5 分钟

    Returns:
        仅包含超时记录的 DataFrame，按响应时长降序排列，
        列包括：department, bed_no, alarm_timestamp, alarm_type, severity,
        response_minutes, shift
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


def calculate_alarm_type_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """计算报警类型分布统计。

    统计各科室各班次不同报警类型的数量和占比。

    Args:
        df: 包含 department、shift、alarm_type 列的 DataFrame

    Returns:
        包含报警类型分布的 DataFrame，列包括：
        - department: 科室名称
        - shift: 班次
        - alarm_type: 报警类型
        - count: 数量
        - percentage: 占比（百分比字符串）
    """
    if "alarm_type" not in df.columns:
        return pd.DataFrame()

    df = df.copy()

    # 按科室、班次、报警类型聚合
    dist_df = df.groupby(["department", "shift", "alarm_type"]).size().reset_index(name="count")

    # 计算每个科室-班次组合的总报警数
    totals = df.groupby(["department", "shift"]).size().reset_index(name="total")

    # 合并并计算占比
    dist_df = dist_df.merge(totals, on=["department", "shift"])
    dist_df["percentage"] = (dist_df["count"] / dist_df["total"] * 100).round(1).astype(str) + "%"

    # 排序：科室、班次、计数降序
    dist_df = dist_df.sort_values(["department", "shift", "count"], ascending=[True, True, False])

    return dist_df[["department", "shift", "alarm_type", "count", "percentage"]]


def calculate_alarm_type_by_department(df: pd.DataFrame) -> pd.DataFrame:
    """计算各科室的报警类型汇总（不区分班次）。

    Args:
        df: 包含 department、alarm_type 列的 DataFrame

    Returns:
        包含报警类型分布的 DataFrame，列包括：
        - department: 科室名称
        - alarm_type: 报警类型
        - count: 数量
        - percentage: 占比（百分比字符串）
    """
    if "alarm_type" not in df.columns:
        return pd.DataFrame()

    df = df.copy()

    # 按科室、报警类型聚合
    dist_df = df.groupby(["department", "alarm_type"]).size().reset_index(name="count")

    # 计算每个科室的总报警数
    totals = df.groupby("department").size().reset_index(name="total")

    # 合并并计算占比
    dist_df = dist_df.merge(totals, on="department")
    dist_df["percentage"] = (dist_df["count"] / dist_df["total"] * 100).round(1).astype(str) + "%"

    # 排序：科室、计数降序
    dist_df = dist_df.sort_values(["department", "count"], ascending=[True, False])

    return dist_df[["department", "alarm_type", "count", "percentage"]]
