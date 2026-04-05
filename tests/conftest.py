"""Pytest fixtures for alarm_fatigue_spc tests."""


import pandas as pd
import pytest


@pytest.fixture
def sample_alarm_df():
    """生成标准测试用报警数据 DataFrame。"""
    data = {
        "record_id": ["R001", "R002", "R003", "R004", "R005", "R006"],
        "patient_id": ["P1", "P2", "P3", "P4", "P5", "P6"],
        "department": ["ICU-1", "ICU-1", "ICU-1", "ICU-2", "ICU-2", "ICU-2"],
        "bed_no": ["ICU-1-B01", "ICU-1-B02", "ICU-1-B03", "ICU-2-B01", "ICU-2-B02", "ICU-2-B03"],
        "alarm_timestamp": [
            "2024-03-01 08:00:00",
            "2024-03-01 08:30:00",
            "2024-03-01 12:00:00",
            "2024-03-01 08:00:00",
            "2024-03-01 08:30:00",
            "2024-03-01 08:00:00",
        ],
        "alarm_type": ["血氧低", "心率快", "血压高", "血氧低", "心率快", "血压高"],
        "severity": ["info", "warning", "critical", "info", "warning", "critical"],
        "nurse_confirm_time": [
            "2024-03-01 08:05:00",
            "2024-03-01 08:35:00",
            "2024-03-01 12:05:00",
            "2024-03-01 08:05:00",
            "2024-03-01 08:35:00",
            "2024-03-01 08:05:00",
        ],
        "shift": ["白班", "白班", "中班", "白班", "白班", "中班"],
    }
    return pd.DataFrame(data)


@pytest.fixture
def empty_df():
    """生成空 DataFrame（仅列头，无数据）。"""
    return pd.DataFrame(
        columns=[
            "record_id", "patient_id", "department", "bed_no",
            "alarm_timestamp", "alarm_type", "severity",
            "nurse_confirm_time", "shift"
        ]
    )


@pytest.fixture
def missing_columns_df():
    """生成缺少必需列的 DataFrame。"""
    return pd.DataFrame({
        "record_id": ["R001", "R002"],
        "patient_id": ["P1", "P2"],
    })


@pytest.fixture
def temp_csv_file(sample_alarm_df, tmp_path):
    """在临时目录生成 CSV 文件并返回路径。"""
    csv_path = tmp_path / "test_alarm.csv"
    sample_alarm_df.to_csv(csv_path, index=False)
    return str(csv_path)


@pytest.fixture
def temp_excel_file(sample_alarm_df, tmp_path):
    """在临时目录生成 Excel 文件并返回路径。"""
    xlsx_path = tmp_path / "test_alarm.xlsx"
    sample_alarm_df.to_excel(xlsx_path, index=False)
    return str(xlsx_path)
