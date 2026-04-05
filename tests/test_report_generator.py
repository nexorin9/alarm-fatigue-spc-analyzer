"""报告生成模块 report_generator.py 的单元测试。"""


import pandas as pd
import pytest

from alarm_fatigue_spc import report_generator


class TestGenerateControlChartSvg:
    """测试 generate_control_chart_svg 函数。"""

    def test_generate_control_chart_svg_basic(self, spc_results_df):
        """测试生成基本控制图 SVG。"""
        svg = report_generator.generate_control_chart_svg(spc_results_df, "ICU-1")
        assert isinstance(svg, str)
        assert "<svg" in svg
        assert len(svg) > 100

    def test_generate_control_chart_svg_contains_ucl_lcl(self, spc_results_df):
        """测试 SVG 包含 UCL/LCL 标注。"""
        svg = report_generator.generate_control_chart_svg(spc_results_df, "ICU-1")
        assert "UCL=" in svg or "ucl" in svg.lower()

    def test_generate_control_chart_svg_department_not_found(self, spc_results_df):
        """测试不存在的科室返回空 SVG。"""
        svg = report_generator.generate_control_chart_svg(spc_results_df, "NONEXISTENT-DEPT")
        # 应该不报错，但可能返回空或很短的内容
        assert isinstance(svg, str)


class TestGenerateMultiDepartmentChartSvg:
    """测试 generate_multi_department_chart_svg 函数。"""

    def test_generate_multi_department_chart_svg_basic(self, spc_results_df):
        """测试生成多科室对比图 SVG。"""
        svg = report_generator.generate_multi_department_chart_svg(spc_results_df)
        assert isinstance(svg, str)
        assert "<svg" in svg
        assert len(svg) > 100


class TestGetSuggestion:
    """测试 get_suggestion 函数。"""

    def test_get_suggestion_mean_shift_high(self):
        """测试均值漂移（高）建议。"""
        suggestion = report_generator.get_suggestion("mean_shift_high", 80, 60)
        assert isinstance(suggestion, str)
        assert len(suggestion) > 0
        assert "UCL" in suggestion or "报警" in suggestion

    def test_get_suggestion_mean_shift_low(self):
        """测试均值漂移（低）建议。"""
        suggestion = report_generator.get_suggestion("mean_shift_low", 5, 60)
        assert isinstance(suggestion, str)
        assert len(suggestion) > 0
        assert "偏低" in suggestion or "检查" in suggestion

    def test_get_suggestion_trend(self):
        """测试趋势异常建议。"""
        suggestion = report_generator.get_suggestion("trend", 70, 60)
        assert isinstance(suggestion, str)
        assert len(suggestion) > 0
        assert "趋势" in suggestion or "疲劳" in suggestion

    def test_get_suggestion_unknown_type(self):
        """测试未知异常类型建议。"""
        suggestion = report_generator.get_suggestion("unknown_type", 50, 60)
        assert isinstance(suggestion, str)
        assert "观察" in suggestion


class TestPrepareResponseTimeoutData:
    """测试 prepare_response_timeout_data 函数。"""

    def test_prepare_response_timeout_data_basic(self, sample_alarm_df):
        """测试基本响应超时数据准备。"""
        result = report_generator.prepare_response_timeout_data(sample_alarm_df, threshold_minutes=5)
        assert isinstance(result, pd.DataFrame)

    def test_prepare_response_timeout_data_with_timeout(self):
        """测试包含超时记录的数据准备。"""
        data = {
            "record_id": ["R001", "R002", "R003"],
            "patient_id": ["P1", "P2", "P3"],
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
        result = report_generator.prepare_response_timeout_data(df, threshold_minutes=5)
        # 只有1条超时记录（10分钟那条）
        assert len(result) == 1
        # 返回的 DataFrame 不包含 record_id 列，检查 department 确认是正确的那条
        assert result.iloc[0]["department"] == "ICU-1"
        assert result.iloc[0]["response_minutes"] == 10.0

    def test_prepare_response_timeout_data_no_timeout(self):
        """测试无超时记录的情况。"""
        data = {
            "record_id": ["R001", "R002"],
            "patient_id": ["P1", "P2"],
            "department": ["ICU-1", "ICU-1"],
            "bed_no": ["ICU-1-B01", "ICU-1-B02"],
            "alarm_timestamp": [
                "2024-03-01 08:00:00",
                "2024-03-01 08:00:00",
            ],
            "alarm_type": ["血氧低", "心率快"],
            "severity": ["critical", "warning"],
            "nurse_confirm_time": [
                "2024-03-01 08:01:00",  # 1分钟
                "2024-03-01 08:02:00",  # 2分钟
            ],
            "shift": ["白班", "白班"],
        }
        df = pd.DataFrame(data)
        result = report_generator.prepare_response_timeout_data(df, threshold_minutes=5)
        assert len(result) == 0

    def test_prepare_response_timeout_data_missing_columns(self, empty_df):
        """测试缺少必需列时返回空 DataFrame。"""
        result = report_generator.prepare_response_timeout_data(empty_df)
        assert len(result) == 0


class TestGenerateHtmlReport:
    """测试 generate_html_report 函数。"""

    def test_generate_html_report_basic(self, spc_results_df, response_timeout_df, tmp_path):
        """测试生成基本 HTML 报告。"""
        output_path = tmp_path / "test_report.html"
        result = report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
        )
        assert result == str(output_path)
        assert output_path.exists()

    def test_generate_html_report_content(self, spc_results_df, response_timeout_df, tmp_path):
        """测试生成的 HTML 包含关键内容。"""
        output_path = tmp_path / "test_report.html"
        report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证 HTML 基本结构
        assert "<html" in content.lower()
        assert "</html>" in content.lower()

        # 验证标题存在
        assert "SPC" in content or "报警" in content

    def test_generate_html_report_contains_anomaly_table(self, spc_results_df, response_timeout_df, tmp_path):
        """测试 HTML 包含异常时段表格。"""
        output_path = tmp_path / "test_report.html"
        report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证包含异常时段相关标识
        assert "异常" in content or "anomaly" in content.lower()

    def test_generate_html_report_contains_control_limits(self, spc_results_df, response_timeout_df, tmp_path):
        """测试 HTML 包含控制限标注。"""
        output_path = tmp_path / "test_report.html"
        report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证包含 UCL/LCL/CL 等控制限标注
        has_control_limits = any(keyword in content for keyword in ["UCL", "LCL", "CL", "控制"])
        assert has_control_limits

    def test_generate_html_report_contains_department(self, spc_results_df, response_timeout_df, tmp_path):
        """测试 HTML 包含科室信息。"""
        output_path = tmp_path / "test_report.html"
        report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证包含 ICU-1 等科室名称
        assert "ICU-1" in content or "ICU-2" in content or "科室" in content

    def test_generate_html_report_no_anomalies(self, normal_spc_results_df, empty_response_timeout_df, tmp_path):
        """测试无异常时生成"未检测到异常时段"提示。"""
        output_path = tmp_path / "test_report.html"
        report_generator.generate_html_report(
            normal_spc_results_df,
            empty_response_timeout_df,
            str(output_path),
        )

        content = output_path.read_text(encoding="utf-8")

        # 无异常时应有提示信息
        assert "未检测到异常" in content or "无异常" in content or "正常" in content

    def test_generate_html_report_with_timeout(self, spc_results_df, response_timeout_df, tmp_path):
        """测试包含响应超时记录的 HTML 报告。"""
        output_path = tmp_path / "test_report.html"
        report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
        )

        content = output_path.read_text(encoding="utf-8")

        # 验证包含响应超时相关标识
        has_timeout_content = any(keyword in content for keyword in ["超时", "timeout", "响应", "分钟"])
        assert has_timeout_content

    def test_generate_html_report_creates_directory(self, spc_results_df, response_timeout_df, tmp_path):
        """测试当输出目录不存在时自动创建。"""
        output_path = tmp_path / "subdir" / "test_report.html"
        result = report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
        )
        assert result == str(output_path)
        assert output_path.exists()

    def test_generate_html_report_custom_title(self, spc_results_df, response_timeout_df, tmp_path):
        """测试自定义标题。"""
        output_path = tmp_path / "test_report.html"
        custom_title = "自定义测试报告"
        report_generator.generate_html_report(
            spc_results_df,
            response_timeout_df,
            str(output_path),
            title=custom_title,
        )

        content = output_path.read_text(encoding="utf-8")
        assert custom_title in content


# ===== Fixtures =====

@pytest.fixture
def spc_results_df():
    """生成包含异常数据的 SPC 结果 DataFrame。"""
    data = {
        "department": ["ICU-1", "ICU-1", "ICU-1", "ICU-2", "ICU-2", "ICU-2"],
        "shift": ["白班", "白班", "白班", "夜班", "夜班", "夜班"],
        "alarm_count": [55, 60, 77, 50, 55, 77],
        "mean": [55.0, 55.0, 55.0, 50.0, 50.0, 50.0],
        "ucl": [70.0, 70.0, 70.0, 65.0, 65.0, 65.0],
        "lcl": [40.0, 40.0, 40.0, 35.0, 35.0, 35.0],
        "is_anomaly": [False, False, True, False, False, True],
        "anomaly_type": ["", "", "mean_shift_high", "", "", "mean_shift_high"],
        "alarm_date": ["2024-03-01", "2024-03-02", "2024-03-03", "2024-03-01", "2024-03-02", "2024-03-03"],
    }
    return pd.DataFrame(data)


@pytest.fixture
def normal_spc_results_df():
    """生成无异常的 SPC 结果 DataFrame。"""
    data = {
        "department": ["ICU-1", "ICU-1", "ICU-1", "ICU-2", "ICU-2", "ICU-2"],
        "shift": ["白班", "白班", "白班", "夜班", "夜班", "夜班"],
        "alarm_count": [55, 60, 58, 50, 52, 48],
        "mean": [55.0, 55.0, 55.0, 50.0, 50.0, 50.0],
        "ucl": [70.0, 70.0, 70.0, 65.0, 65.0, 65.0],
        "lcl": [40.0, 40.0, 40.0, 35.0, 35.0, 35.0],
        "is_anomaly": [False, False, False, False, False, False],
        "anomaly_type": ["", "", "", "", "", ""],
        "alarm_date": ["2024-03-01", "2024-03-02", "2024-03-03", "2024-03-01", "2024-03-02", "2024-03-03"],
    }
    return pd.DataFrame(data)


@pytest.fixture
def response_timeout_df():
    """生成包含超时记录的响应超时 DataFrame。"""
    data = {
        "department": ["ICU-1", "ICU-1", "ICU-2"],
        "bed_no": ["ICU-1-B01", "ICU-1-B02", "ICU-2-B01"],
        "alarm_timestamp": pd.to_datetime([
            "2024-03-01 08:00:00",
            "2024-03-01 08:00:00",
            "2024-03-01 20:00:00",
        ]),
        "alarm_type": ["血氧低", "心率快", "血压高"],
        "severity": ["critical", "warning", "critical"],
        "response_minutes": [10.5, 7.2, 8.1],
        "shift": ["白班", "白班", "夜班"],
    }
    return pd.DataFrame(data)


@pytest.fixture
def empty_response_timeout_df():
    """生成空的响应超时 DataFrame。"""
    return pd.DataFrame(columns=[
        "department", "bed_no", "alarm_timestamp",
        "alarm_type", "severity", "response_minutes", "shift"
    ])
