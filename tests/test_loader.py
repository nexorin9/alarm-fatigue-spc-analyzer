"""数据加载模块 loader.py 的单元测试。"""


import pandas as pd
import pytest

from alarm_fatigue_spc import loader


class TestLoadAlarmData:
    """测试 load_alarm_data 函数。"""

    def test_load_csv(self, temp_csv_file):
        """测试加载 CSV 文件。"""
        df = loader.load_alarm_data(temp_csv_file)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 6
        assert "record_id" in df.columns
        assert "department" in df.columns

    def test_load_excel(self, temp_excel_file):
        """测试加载 Excel 文件。"""
        df = loader.load_alarm_data(temp_excel_file)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 6

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件抛出 FileNotFoundError。"""
        with pytest.raises(FileNotFoundError):
            loader.load_alarm_data("nonexistent_file.csv")

    def test_load_unsupported_format(self, tmp_path):
        """测试不支持的文件格式抛出 ValueError。"""
        txt_path = tmp_path / "test.txt"
        txt_path.write_text("dummy content")
        with pytest.raises(ValueError, match="不支持的文件格式"):
            loader.load_alarm_data(str(txt_path))


class TestParseTimestamp:
    """测试 parse_timestamp 函数。"""

    def test_parse_timestamp_basic(self, sample_alarm_df):
        """测试基本时间戳解析。"""
        df = loader.parse_timestamp(sample_alarm_df)
        assert pd.api.types.is_datetime64_any_dtype(df["alarm_timestamp"])
        assert "alarm_date" in df.columns
        assert "alarm_hour" in df.columns

    def test_parse_timestamp_empty(self, empty_df):
        """测试空 DataFrame 的时间戳解析（不抛异常）。"""
        df = loader.parse_timestamp(empty_df)
        assert "alarm_date" in df.columns
        assert "alarm_hour" in df.columns
        assert len(df) == 0

    def test_parse_timestamp_invalid_format(self):
        """测试无效时间戳格式（errors='coerce' 设为 NaT）。"""
        df = pd.DataFrame({
            "alarm_timestamp": ["2024-03-01 08:00:00", "invalid_time", "2024-03-01 10:00:00"],
        })
        result = loader.parse_timestamp(df)
        assert pd.isna(result["alarm_timestamp"].iloc[1])


class TestFilterBySeverity:
    """测试 filter_by_severity 函数。"""

    def test_filter_by_severity_critical(self, sample_alarm_df):
        """测试按 critical 级别过滤。"""
        df = loader.filter_by_severity(sample_alarm_df, severity="critical")
        assert len(df) == 2
        assert all(df["severity"] == "critical")

    def test_filter_by_severity_warning(self, sample_alarm_df):
        """测试按 warning 级别过滤。"""
        df = loader.filter_by_severity(sample_alarm_df, severity="warning")
        assert len(df) == 2
        assert all(df["severity"] == "warning")

    def test_filter_by_severity_info(self, sample_alarm_df):
        """测试按 info 级别过滤。"""
        df = loader.filter_by_severity(sample_alarm_df, severity="info")
        assert len(df) == 2
        assert all(df["severity"] == "info")

    def test_filter_by_severity_none_returns_original(self, sample_alarm_df):
        """测试 severity=None 时返回原 DataFrame。"""
        df = loader.filter_by_severity(sample_alarm_df, severity=None)
        pd.testing.assert_frame_equal(df, sample_alarm_df)

    def test_filter_by_severity_no_match(self, sample_alarm_df):
        """测试过滤条件无匹配时返回空 DataFrame。"""
        df = loader.filter_by_severity(sample_alarm_df, severity="nonexistent")
        assert len(df) == 0

    def test_filter_by_severity_empty(self, empty_df):
        """测试空 DataFrame 过滤不抛异常。"""
        df = loader.filter_by_severity(empty_df, severity="critical")
        assert len(df) == 0


class TestAggregateByShift:
    """测试 aggregate_by_shift 函数。"""

    def test_aggregate_basic(self, sample_alarm_df):
        """测试基本聚合功能。"""
        df = loader.aggregate_by_shift(sample_alarm_df)
        assert "department" in df.columns
        assert "shift" in df.columns
        assert "alarm_count" in df.columns
        assert "alarm_date" in df.columns

    def test_aggregate_counts_correct(self, sample_alarm_df):
        """测试聚合计数正确。"""
        df = loader.aggregate_by_shift(sample_alarm_df)
        # ICU-1 白班应有 2 条
        icu1_day = df[(df["department"] == "ICU-1") & (df["shift"] == "白班")]
        assert icu1_day["alarm_count"].sum() == 2
        # ICU-1 中班应有 1 条
        icu1_mid = df[(df["department"] == "ICU-1") & (df["shift"] == "中班")]
        assert icu1_mid["alarm_count"].sum() == 1

    def test_aggregate_empty(self, empty_df):
        """测试空 DataFrame 聚合。"""
        df = loader.aggregate_by_shift(empty_df)
        assert len(df) == 0

    def test_aggregate_multiple_days(self):
        """测试多天数据的聚合。"""
        data = {
            "record_id": ["R001", "R002", "R003", "R004"],
            "patient_id": ["P1", "P2", "P3", "P4"],
            "department": ["ICU-1", "ICU-1", "ICU-1", "ICU-1"],
            "bed_no": ["B01", "B02", "B03", "B04"],
            "alarm_timestamp": [
                "2024-03-01 08:00:00",
                "2024-03-01 08:30:00",
                "2024-03-02 08:00:00",
                "2024-03-02 09:00:00",
            ],
            "alarm_type": ["血氧低", "心率快", "血压高", "血氧低"],
            "severity": ["info", "warning", "critical", "info"],
            "nurse_confirm_time": ["2024-03-01 08:05:00"] * 4,
            "shift": ["白班", "白班", "白班", "白班"],
        }
        df = pd.DataFrame(data)
        result = loader.aggregate_by_shift(df)
        # 两天各2条，应有2行
        assert len(result) == 2
        assert all(result["alarm_count"] == 2)


class TestGetDepartments:
    """测试 get_departments 函数。"""

    def test_get_departments(self, sample_alarm_df):
        """测试获取科室列表。"""
        depts = loader.get_departments(sample_alarm_df)
        assert "ICU-1" in depts
        assert "ICU-2" in depts

    def test_get_departments_empty(self, empty_df):
        """测试空 DataFrame 返回空列表。"""
        depts = loader.get_departments(empty_df)
        assert depts == []


class TestGetShifts:
    """测试 get_shifts 函数。"""

    def test_get_shifts(self, sample_alarm_df):
        """测试获取班次列表。"""
        shifts = loader.get_shifts(sample_alarm_df)
        assert "白班" in shifts
        assert "中班" in shifts

    def test_get_shifts_empty(self, empty_df):
        """测试空 DataFrame 返回空列表。"""
        shifts = loader.get_shifts(empty_df)
        assert shifts == []


class TestCalculateResponseTime:
    """测试 calculate_response_time 函数。"""

    def test_calculate_response_time_basic(self, sample_alarm_df):
        """测试基本响应时间计算。"""
        df = loader.calculate_response_time(sample_alarm_df)
        assert "response_minutes" in df.columns
        # sample_alarm_df 中每条记录的确认时间都是报警时间 + 5 分钟
        assert all(df["response_minutes"] == 5.0)

    def test_calculate_response_time_empty(self, empty_df):
        """测试空 DataFrame 不抛异常。"""
        df = loader.calculate_response_time(empty_df)
        assert "response_minutes" in df.columns
        assert len(df) == 0

    def test_calculate_response_time_missing_columns(self, missing_columns_df):
        """测试缺少必需列时返回原始 DataFrame（列存在但值可能为 NaT）。"""
        df = loader.calculate_response_time(missing_columns_df)
        assert "response_minutes" in df.columns
        # 缺少列的转换为 NaT，结果的 response_minutes 全为 NaN

    def test_calculate_response_time_invalid_timestamps(self):
        """测试无效时间戳（被 coerce 为 NaT）时 response_minutes 为 NaN。"""
        data = {
            "alarm_timestamp": ["2024-03-01 08:00:00", "invalid", "2024-03-01 10:00:00"],
            "nurse_confirm_time": ["2024-03-01 08:05:00", "2024-03-01 08:10:00", "invalid"],
        }
        df = pd.DataFrame(data)
        result = loader.calculate_response_time(df)
        assert pd.isna(result["response_minutes"].iloc[1])
        assert pd.isna(result["response_minutes"].iloc[2])

    def test_calculate_response_time_does_not_modify_original(self, sample_alarm_df):
        """验证函数不修改原始 DataFrame。"""
        original_cols = list(sample_alarm_df.columns)
        loader.calculate_response_time(sample_alarm_df)
        assert list(sample_alarm_df.columns) == original_cols


class TestDetectResponseTimeout:
    """测试 detect_response_timeout 函数。"""

    def test_detect_response_timeout_no_timeout(self, sample_alarm_df):
        """测试无超时记录时返回空 DataFrame（所有响应均为 5 分钟，阈值默认 5）。"""
        result = loader.detect_response_timeout(sample_alarm_df, threshold_minutes=5)
        assert len(result) == 0

    def test_detect_response_timeout_with_timeouts(self):
        """测试包含超时记录的数据准备。"""
        data = {
            "department": ["ICU-1", "ICU-1", "ICU-1"],
            "bed_no": ["ICU-1-B01", "ICU-1-B02", "ICU-1-B03"],
            "alarm_timestamp": [
                "2024-03-01 08:00:00",
                "2024-03-01 08:00:00",
                "2024-03-01 08:00:00",
            ],
            "alarm_type": ["血氧低", "心率快", "血压高"],
            "severity": ["critical", "warning", "info"],
            "nurse_confirm_time": [
                "2024-03-01 08:10:00",  # 10分钟 > 5分钟阈值
                "2024-03-01 08:02:00",  # 2分钟 < 5分钟阈值
                "2024-03-01 08:01:00",  # 1分钟 < 5分钟阈值
            ],
            "shift": ["白班", "白班", "白班"],
        }
        df = pd.DataFrame(data)
        result = loader.detect_response_timeout(df, threshold_minutes=5)
        # 只有1条超时记录（10分钟那条）
        assert len(result) == 1
        assert result.iloc[0]["department"] == "ICU-1"
        assert result.iloc[0]["response_minutes"] == 10.0

    def test_detect_response_timeout_sorted_descending(self):
        """测试结果按响应时长降序排列。"""
        data = {
            "department": ["ICU-1", "ICU-1", "ICU-1"],
            "bed_no": ["B01", "B02", "B03"],
            "alarm_timestamp": [
                "2024-03-01 08:00:00",
                "2024-03-01 08:00:00",
                "2024-03-01 08:00:00",
            ],
            "alarm_type": ["A", "B", "C"],
            "severity": ["info", "info", "info"],
            "nurse_confirm_time": [
                "2024-03-01 08:03:00",  # 3分钟
                "2024-03-01 08:10:00",  # 10分钟
                "2024-03-01 08:07:00",  # 7分钟
            ],
            "shift": ["白班", "白班", "白班"],
        }
        df = pd.DataFrame(data)
        result = loader.detect_response_timeout(df, threshold_minutes=5)
        assert len(result) == 2
        # 降序排列
        assert result.iloc[0]["response_minutes"] == 10.0
        assert result.iloc[1]["response_minutes"] == 7.0

    def test_detect_response_timeout_empty(self, empty_df):
        """测试空 DataFrame 返回空 DataFrame。"""
        result = loader.detect_response_timeout(empty_df)
        assert len(result) == 0

    def test_detect_response_timeout_missing_columns(self, missing_columns_df):
        """测试缺少必需列时返回空 DataFrame。"""
        result = loader.detect_response_timeout(missing_columns_df)
        assert len(result) == 0

    def test_detect_response_timeout_threshold_boundary(self):
        """测试阈值边界：刚好等于阈值不算超时（严格大于）。"""
        data = {
            "department": ["ICU-1"],
            "bed_no": ["B01"],
            "alarm_timestamp": ["2024-03-01 08:00:00"],
            "alarm_type": ["血氧低"],
            "severity": ["critical"],
            "nurse_confirm_time": ["2024-03-01 08:05:00"],  # 刚好5分钟
            "shift": ["白班"],
        }
        df = pd.DataFrame(data)
        # 严格大于，5分钟不算超时
        result = loader.detect_response_timeout(df, threshold_minutes=5)
        assert len(result) == 0

    def test_detect_response_timeout_columns(self):
        """测试返回的 DataFrame 包含正确的列。"""
        data = {
            "department": ["ICU-1"],
            "bed_no": ["B01"],
            "alarm_timestamp": ["2024-03-01 08:00:00"],
            "alarm_type": ["血氧低"],
            "severity": ["critical"],
            "nurse_confirm_time": ["2024-03-01 08:10:00"],
            "shift": ["白班"],
        }
        df = pd.DataFrame(data)
        result = loader.detect_response_timeout(df, threshold_minutes=5)
        expected_cols = {"department", "bed_no", "alarm_timestamp", "alarm_type", "severity", "response_minutes", "shift"}
        assert set(result.columns) == expected_cols
