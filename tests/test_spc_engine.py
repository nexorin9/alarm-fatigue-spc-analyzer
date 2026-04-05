"""SPC引擎模块 spc_engine.py 的单元测试。"""

import pandas as pd

from alarm_fatigue_spc import spc_engine


class TestCalculateControlLimits:
    """测试 calculate_control_limits 函数。"""

    def test_calculate_control_limits_basic(self):
        """测试基本控制限计算。"""
        series = pd.Series([10, 12, 11, 13, 10, 12, 11, 12, 13, 11])
        limits = spc_engine.calculate_control_limits(series)

        assert "mean" in limits
        assert "std" in limits
        assert "ucl" in limits
        assert "lcl" in limits
        assert limits["ucl"] > limits["mean"]
        assert limits["lcl"] <= limits["mean"]
        # LCL should be non-negative
        assert limits["lcl"] >= 0.0

    def test_calculate_control_limits_empty(self):
        """测试空序列返回全零值。"""
        series = pd.Series([], dtype=float)
        limits = spc_engine.calculate_control_limits(series)

        assert limits["mean"] == 0.0
        assert limits["std"] == 0.0
        assert limits["ucl"] == 0.0
        assert limits["lcl"] == 0.0

    def test_calculate_control_limits_single_value(self):
        """测试单值序列（标准差为0）。"""
        series = pd.Series([10.0])
        limits = spc_engine.calculate_control_limits(series)

        assert limits["mean"] == 10.0
        assert limits["std"] == 0.0
        # UCL=LCL=mean when std=0
        assert limits["ucl"] == 10.0
        assert limits["lcl"] == 10.0

    def test_calculate_control_limits_custom_sigma(self):
        """测试自定义 sigma 参数。"""
        series = pd.Series([10, 12, 11, 13, 10, 12, 11, 12, 13, 11])
        limits_3sigma = spc_engine.calculate_control_limits(series, sigma=3.0)
        limits_2sigma = spc_engine.calculate_control_limits(series, sigma=2.0)

        # 2σ 控制限范围更窄
        assert limits_2sigma["ucl"] < limits_3sigma["ucl"]
        assert limits_2sigma["lcl"] > limits_3sigma["lcl"]

    def test_calculate_control_limits_lcl_non_negative(self):
        """测试 LCL 不为负数（报警次数不能为负）。"""
        series = pd.Series([1, 2, 1, 2, 1, 2, 1, 2, 1, 2])
        limits = spc_engine.calculate_control_limits(series)
        assert limits["lcl"] >= 0.0


class TestDetectMeanShift:
    """测试 detect_mean_shift 函数。"""

    def test_detect_mean_shift_no_anomaly(self):
        """测试正常数据无异常点。"""
        series = pd.Series([10, 11, 12, 11, 10, 12, 11, 10, 11, 12])
        limits = spc_engine.calculate_control_limits(series)
        anomalies = spc_engine.detect_mean_shift(series, limits)
        assert len(anomalies) == 0

    def test_detect_mean_shift_exceed_ucl(self):
        """测试超出 UCL 的均值漂移（高）。"""
        # 使用稳定的基线数据，注入一个明显超限的异常点
        # 基线: [10, 10, 10, 10, 10] -> mean=10, std=0, UCL=LCL=10
        # 注入 50 -> 统计量变化，但 50 > 10 的任何合理 UCL
        series = pd.Series([10, 10, 10, 50, 10])
        # 手动设置已知会产生异常的 control limits
        limits = {"mean": 10.0, "std": 0.0, "ucl": 20.0, "lcl": 0.0}
        anomalies = spc_engine.detect_mean_shift(series, limits)

        assert len(anomalies) >= 1
        high_anomalies = [a for a in anomalies if a["limit_violated"] == "UCL"]
        assert len(high_anomalies) >= 1
        # 50 应该是异常点之一
        anomaly_values = [a["value"] for a in anomalies]
        assert 50.0 in anomaly_values

    def test_detect_mean_shift_below_lcl(self):
        """测试低于 LCL 的均值漂移（低）。"""
        series = pd.Series([10, 10, 10, 1, 10])
        # 手动设置已知会产生异常的 control limits
        limits = {"mean": 10.0, "std": 0.0, "ucl": 20.0, "lcl": 5.0}
        anomalies = spc_engine.detect_mean_shift(series, limits)

        low_anomalies = [a for a in anomalies if a["limit_violated"] == "LCL"]
        assert len(low_anomalies) >= 1
        # 1 应该是异常点
        anomaly_values = [a["value"] for a in anomalies]
        assert 1.0 in anomaly_values

    def test_detect_mean_shift_with_custom_index(self):
        """测试使用自定义索引。"""
        series = pd.Series([10, 10, 10, 50, 10])
        custom_index = pd.Index(["a", "b", "c", "d", "e"])
        limits = {"mean": 10.0, "std": 0.0, "ucl": 20.0, "lcl": 0.0}
        anomalies = spc_engine.detect_mean_shift(series, limits, index=custom_index)

        # 异常点应包含索引信息
        assert len(anomalies) >= 1
        # 自定义索引 "d"（对应值50）应该是异常
        anomaly_indices = [a["index"] for a in anomalies]
        assert "d" in anomaly_indices

    def test_detect_mean_shift_empty_series(self):
        """测试空序列不抛异常。"""
        series = pd.Series([], dtype=float)
        limits = spc_engine.calculate_control_limits(series)
        anomalies = spc_engine.detect_mean_shift(series, limits)
        assert len(anomalies) == 0

    def test_detect_mean_shift_deviation_positive(self):
        """测试偏差值为正（超出 UCL）。"""
        series = pd.Series([10, 11, 12, 50, 10, 11])
        limits = spc_engine.calculate_control_limits(series)
        anomalies = spc_engine.detect_mean_shift(series, limits)

        for a in anomalies:
            if a["limit_violated"] == "UCL":
                assert a["deviation"] > 0


class TestDetectTrend:
    """测试 detect_trend 函数。"""

    def test_detect_trend_no_trend(self):
        """测试无趋势的平稳序列。"""
        series = pd.Series([10, 11, 10, 12, 10, 11, 10, 12, 10, 11])
        trends = spc_engine.detect_trend(series, n=5)
        assert len(trends) == 0

    def test_detect_trend_continuous_rise(self):
        """测试连续上升趋势检测。"""
        # 连续6个点上升：[1,2,3,4,5,6] 包含5点上升趋势
        series = pd.Series([1, 2, 3, 4, 5, 6, 10, 11, 12])
        trends = spc_engine.detect_trend(series, n=5)

        assert len(trends) >= 1
        # 应该有从索引0开始的5点上升
        trend_starts = [t["start_index"] for t in trends]
        assert 0 in trend_starts

    def test_detect_trend_insufficient_data(self):
        """测试数据点不足时返回空。"""
        series = pd.Series([1, 2, 3, 4])  # 少于 n=5
        trends = spc_engine.detect_trend(series, n=5)
        assert len(trends) == 0

    def test_detect_trend_exact_n_points(self):
        """测试恰好 n 个点的趋势。"""
        series = pd.Series([1, 2, 3, 4, 5])
        trends = spc_engine.detect_trend(series, n=5)

        assert len(trends) == 1
        assert trends[0]["points"] == 5
        assert trends[0]["start_index"] == 0
        assert trends[0]["end_index"] == 4

    def test_detect_trend_custom_n(self):
        """测试自定义趋势检测阈值 n=3。"""
        series = pd.Series([1, 2, 3, 10, 11, 12, 20, 21, 22])
        trends = spc_engine.detect_trend(series, n=3)

        # 应该检测到多个3点上升趋势
        assert len(trends) >= 3

    def test_detect_trend_no_strict_increase(self):
        """测试非严格递增（相等值）不触发趋势。"""
        # [1, 1, 1, 1, 1] 所有元素相等，没有任何严格递增的子序列
        series = pd.Series([1, 1, 1, 1, 1])
        trends = spc_engine.detect_trend(series, n=3)
        assert len(trends) == 0

    def test_detect_trend_with_custom_index(self):
        """测试使用自定义索引。"""
        series = pd.Series([1, 2, 3, 4, 5])
        custom_index = pd.Index(["a", "b", "c", "d", "e"])
        trends = spc_engine.detect_trend(series, n=3, index=custom_index)

        assert len(trends) == 1
        assert trends[0]["start_index"] == "a"
        assert trends[0]["end_index"] == "c"

    def test_detect_trend_decreasing_series(self):
        """测试下降序列不触发趋势。"""
        series = pd.Series([10, 9, 8, 7, 6, 5, 4, 3, 2, 1])
        trends = spc_engine.detect_trend(series, n=5)
        assert len(trends) == 0


class TestRunSPCAnalysis:
    """测试 run_spc_analysis 函数（集成测试）。"""

    def test_run_spc_analysis_basic(self):
        """测试基本 SPC 分析流程。"""
        # 创建模拟聚合数据：3个科室，每科5个班次
        data = {
            "department": ["ICU-1"] * 5 + ["ICU-2"] * 5,
            "shift": ["白班"] * 5 + ["白班"] * 5,
            "alarm_count": [10, 12, 11, 13, 12, 8, 9, 10, 9, 11],
            "alarm_date": ["2024-03-01"] * 5 + ["2024-03-01"] * 5,
        }
        df = pd.DataFrame(data)

        result = spc_engine.run_spc_analysis(
            df,
            group_col="department",
            count_col="alarm_count",
            shift_col="shift",
            sigma=3.0,
            trend_n=5,
        )

        assert "department" in result.columns
        assert "alarm_count" in result.columns
        assert "is_anomaly" in result.columns
        assert "anomaly_type" in result.columns
        assert "ucl" in result.columns
        assert "lcl" in result.columns
        assert "mean" in result.columns

    def test_run_spc_analysis_with_anomaly(self):
        """测试能检测出注入的异常数据。"""
        # 使用足够多的基线数据点，注入一个明显超限的异常点
        # 基线 20 个点均值约 10，std 很小，UCL 约 11
        # 80 应该远超 UCL
        data = {
            "department": ["ICU-1"] * 21,
            "shift": ["白班"] * 21,
            "alarm_count": [10] * 20 + [80],  # 最后1个是异常
            "alarm_date": ["2024-03-01"] * 21,
        }
        df = pd.DataFrame(data)

        result = spc_engine.run_spc_analysis(
            df,
            group_col="department",
            count_col="alarm_count",
            shift_col="shift",
        )

        anomalies = result[result["is_anomaly"]]
        assert len(anomalies) >= 1
        # 最后一个点（80）应该是异常
        assert result.iloc[-1]["is_anomaly"]

    def test_run_spc_analysis_without_shift(self):
        """测试不指定 shift_col 时的分析。"""
        # 使用明确的多科室数据
        data = {
            "department": ["ICU-1", "ICU-1", "ICU-2", "ICU-2"],
            "alarm_count": [10, 11, 8, 9],
            "alarm_date": ["2024-03-01", "2024-03-02", "2024-03-01", "2024-03-02"],
        }
        df = pd.DataFrame(data)

        result = spc_engine.run_spc_analysis(
            df,
            group_col="department",
            count_col="alarm_count",
            shift_col=None,  # 明确不指定 shift_col
        )

        # 不应该有 shift 列
        assert "shift" not in result.columns
        # 应该有两个科室的记录
        assert len(result) >= 2
        # 验证有 department 列且值合理
        assert "department" in result.columns

    def test_run_spc_analysis_trend_detection(self):
        """测试趋势异常检测。"""
        # 创建连续上升数据
        data = {
            "department": ["ICU-1"] * 6,
            "shift": ["白班"] * 6,
            "alarm_count": [1, 2, 3, 4, 5, 6],  # 连续6点上升
            "alarm_date": [f"2024-03-0{i}" for i in range(1, 7)],
        }
        df = pd.DataFrame(data)

        result = spc_engine.run_spc_analysis(
            df,
            group_col="department",
            count_col="alarm_count",
            shift_col="shift",
            sigma=3.0,
            trend_n=5,
        )

        # 应该有异常点（趋势异常）
        anomalies = result[result["is_anomaly"]]
        # trend_n=5 所以检测5点连续上升
        assert len(anomalies) >= 5

    def test_run_spc_analysis_custom_sigma(self):
        """测试自定义 sigma 参数。"""
        data = {
            "department": ["ICU-1"] * 5,
            "shift": ["白班"] * 5,
            "alarm_count": [10, 15, 10, 15, 10],  # 波动较大
            "alarm_date": ["2024-03-01"] * 5,
        }
        df = pd.DataFrame(data)

        result_2sigma = spc_engine.run_spc_analysis(
            df, group_col="department", count_col="alarm_count",
            shift_col="shift", sigma=2.0
        )
        result_3sigma = spc_engine.run_spc_analysis(
            df, group_col="department", count_col="alarm_count",
            shift_col="shift", sigma=3.0
        )

        # 2σ 应该更严格，UCL 更小
        assert result_2sigma["ucl"].iloc[0] < result_3sigma["ucl"].iloc[0]

    def test_run_spc_analysis_empty_dataframe(self):
        """测试空 DataFrame 不抛异常。"""
        df = pd.DataFrame(columns=[
            "department", "shift", "alarm_count", "alarm_date"
        ])
        result = spc_engine.run_spc_analysis(df)
        assert len(result) == 0


class TestGetAnomalySummary:
    """测试 get_anomaly_summary 函数。"""

    def test_get_anomaly_summary_basic(self):
        """测试基本摘要生成。"""
        # 使用足够多的基线数据，注入明显超限的异常点
        data = {
            "department": ["ICU-1"] * 21,
            "shift": ["白班"] * 21,
            "alarm_count": [10] * 20 + [80],  # 最后1个异常
            "alarm_date": ["2024-03-01"] * 21,
        }
        df = pd.DataFrame(data)
        result = spc_engine.run_spc_analysis(
            df, group_col="department", count_col="alarm_count", shift_col="shift"
        )

        summary = spc_engine.get_anomaly_summary(result)

        assert "total_records" in summary
        assert "anomaly_count" in summary
        assert "anomaly_rate" in summary
        assert "by_department" in summary
        assert "by_type" in summary
        assert summary["total_records"] == 21
        assert summary["anomaly_count"] >= 1

    def test_get_anomaly_summary_no_anomalies(self):
        """测试无异常时摘要正确。"""
        data = {
            "department": ["ICU-1"] * 3,
            "shift": ["白班"] * 3,
            "alarm_count": [10, 10, 10],
            "alarm_date": ["2024-03-01"] * 3,
        }
        df = pd.DataFrame(data)
        result = spc_engine.run_spc_analysis(
            df, group_col="department", count_col="alarm_count", shift_col="shift"
        )

        summary = spc_engine.get_anomaly_summary(result)

        assert summary["anomaly_count"] == 0
        assert summary["anomaly_rate"] == 0.0

    def test_get_anomaly_summary_empty_results(self):
        """测试空结果 DataFrame。"""
        result = pd.DataFrame(columns=[
            "department", "alarm_count", "is_anomaly", "anomaly_type"
        ])
        summary = spc_engine.get_anomaly_summary(result)

        assert summary["total_records"] == 0
        assert summary["anomaly_count"] == 0
        assert summary["anomaly_rate"] == 0.0


class TestGetHighRiskPeriods:
    """测试 get_high_risk_periods 函数。"""

    def test_get_high_risk_periods_basic(self):
        """测试基本高风险时段筛选。"""
        data = {
            "department": ["ICU-1"] * 5,
            "shift": ["白班"] * 5,
            "alarm_count": [10, 80, 11, 90, 10],
            "alarm_date": ["2024-03-01"] * 5,
            "is_anomaly": [False, True, False, True, False],
            "anomaly_type": ["", "mean_shift_high", "", "mean_shift_high", ""],
        }
        df = pd.DataFrame(data)

        high_risk = spc_engine.get_high_risk_periods(df)

        assert len(high_risk) == 2
        assert all(high_risk["is_anomaly"])

    def test_get_high_risk_periods_with_min_count(self):
        """测试最小报警次数过滤。"""
        data = {
            "department": ["ICU-1"] * 5,
            "shift": ["白班"] * 5,
            "alarm_count": [10, 80, 85, 90, 10],
            "alarm_date": ["2024-03-01"] * 5,
            "is_anomaly": [False, True, True, True, False],
            "anomaly_type": ["", "mean_shift_high", "mean_shift_high", "mean_shift_high", ""],
        }
        df = pd.DataFrame(data)

        high_risk = spc_engine.get_high_risk_periods(df, min_alarm_count=85)

        assert len(high_risk) == 2
        assert all(high_risk["alarm_count"] >= 85)

    def test_get_high_risk_periods_sorted(self):
        """测试结果按报警次数降序排列。"""
        data = {
            "department": ["ICU-1"] * 5,
            "shift": ["白班"] * 5,
            "alarm_count": [80, 90, 85, 95, 88],
            "alarm_date": ["2024-03-01"] * 5,
            "is_anomaly": [True] * 5,
            "anomaly_type": ["mean_shift_high"] * 5,
        }
        df = pd.DataFrame(data)

        high_risk = spc_engine.get_high_risk_periods(df)

        # 验证降序排列
        alarm_counts = high_risk["alarm_count"].tolist()
        assert alarm_counts == sorted(alarm_counts, reverse=True)

    def test_get_high_risk_periods_empty(self):
        """测试无异常时返回空。"""
        data = {
            "department": ["ICU-1"] * 3,
            "shift": ["白班"] * 3,
            "alarm_count": [10, 11, 10],
            "alarm_date": ["2024-03-01"] * 3,
            "is_anomaly": [False] * 3,
            "anomaly_type": ["", "", ""],
        }
        df = pd.DataFrame(data)

        high_risk = spc_engine.get_high_risk_periods(df)
        assert len(high_risk) == 0
