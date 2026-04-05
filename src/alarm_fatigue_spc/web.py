"""Flask Web 应用 - 监护仪报警疲劳SPC分析器 Web 界面。

提供文件上传界面，运行 SPC 分析，并展示生成的 HTML 报告。
"""

import os
import uuid

from flask import Flask, redirect, render_template, request, send_file, url_for
from werkzeug.utils import secure_filename

from alarm_fatigue_spc import __version__
from alarm_fatigue_spc.loader import (
    aggregate_by_shift,
    filter_by_severity,
    load_alarm_data,
    parse_timestamp,
)
from alarm_fatigue_spc.report_generator import generate_html_report, prepare_response_timeout_data
from alarm_fatigue_spc.spc_engine import run_spc_analysis

# 获取项目根目录（alarm-fatigue-spc-analyzer/）
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 创建 Flask 应用，指定模板目录
app = Flask(__name__,
            template_folder=os.path.join(PROJECT_ROOT, "templates"),
            static_folder=os.path.join(PROJECT_ROOT, "static"))
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", f"alarm-fatigue-spc-{uuid.uuid4().hex}")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 最大上传 16MB

# 上传文件夹和报告文件夹
UPLOAD_FOLDER = os.path.join(PROJECT_ROOT, "data", "uploads")
REPORT_FOLDER = os.path.join(PROJECT_ROOT, "data", "reports")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REPORT_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["REPORT_FOLDER"] = REPORT_FOLDER

# 允许的文件扩展名
ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}


def allowed_file(filename: str) -> bool:
    """检查文件扩展名是否允许。

    Args:
        filename: 文件名

    Returns:
        是否允许
    """
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    """文件上传首页。

    Returns:
        渲染的上传页面
    """
    return render_template("upload.html", version=__version__)


@app.route("/upload", methods=["POST"])
def upload():
    """处理文件上传，运行 SPC 分析，生成报告。

    Returns:
        重定向到报告页面或错误页面
    """
    # 检查是否有文件
    if "file" not in request.files:
        return render_template("error.html", message="未选择文件，请返回上传页面重新选择文件。"), 400

    file = request.files["file"]

    # 检查文件名
    if file.filename == "":
        return render_template("error.html", message="未选择文件，请返回上传页面重新选择文件。"), 400

    # 检查文件类型
    if not allowed_file(file.filename):
        return render_template("error.html", message=f"不支持的文件类型，仅支持: {', '.join(ALLOWED_EXTENSIONS)}"), 400

    # 获取可选参数
    department = request.form.get("department", None)
    severity = request.form.get("severity", None)
    shift = request.form.get("shift", None)
    sigma = float(request.form.get("sigma", 3.0))
    trend_n = int(request.form.get("trend_n", 5))
    min_samples = int(request.form.get("min_samples", 10))
    response_threshold = int(request.form.get("response_threshold", 5))
    institution = request.form.get("institution", "")

    try:
        # 保存上传文件
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_filename)
        file.save(file_path)

        # 加载数据
        df = load_alarm_data(file_path)

        # 解析时间戳
        df = parse_timestamp(df)

        # 按科室筛选
        if department:
            df = df[df["department"] == department]

        # 按严重级别筛选
        if severity:
            df = filter_by_severity(df, severity.lower())

        # 按班次筛选
        if shift:
            df = df[df["shift"] == shift]

        if len(df) == 0:
            return render_template("error.html", message="筛选后无数据可分析，请检查筛选条件。"), 400

        # 聚合数据
        agg_df = aggregate_by_shift(df)

        # 运行 SPC 分析
        spc_results = run_spc_analysis(
            agg_df,
            group_col="department",
            count_col="alarm_count",
            shift_col="shift",
            sigma=sigma,
            trend_n=trend_n,
            min_samples=min_samples,
        )

        # 准备响应超时数据
        timeout_df = prepare_response_timeout_data(df, threshold_minutes=response_threshold)

        # 生成报告
        report_filename = f"report_{uuid.uuid4().hex}.html"
        report_path = os.path.join(app.config["REPORT_FOLDER"], report_filename)

        generate_html_report(
            spc_results=spc_results,
            response_timeout_df=timeout_df,
            output_path=report_path,
            title="ICU监护仪报警疲劳SPC分析报告",
            institution_name=institution,
        )

        # 清理上传文件
        try:
            os.remove(file_path)
        except Exception:
            pass

        # 重定向到报告页面
        return redirect(url_for("report", filename=report_filename))

    except FileNotFoundError as e:
        return render_template("error.html", message=f"文件未找到: {e}"), 400
    except ValueError as e:
        return render_template("error.html", message=f"数据格式错误: {e}"), 400
    except Exception as e:
        return render_template("error.html", message=f"分析失败: {e}"), 500


@app.route("/report/<filename>")
def report(filename: str):
    """展示生成的 HTML 报告。

    Args:
        filename: 报告文件名

    Returns:
        报告文件或错误页面
    """
    # 安全检查：防止路径遍历
    filename = secure_filename(filename)
    report_path = os.path.join(app.config["REPORT_FOLDER"], filename)

    if not os.path.exists(report_path):
        return render_template("error.html", message="报告文件不存在或已过期。"), 404

    return send_file(report_path, mimetype="text/html")


@app.route("/health")
def health():
    """健康检查端点。

    Returns:
        JSON 格式的健康状态
    """
    return {"status": "ok", "version": __version__}


def run_server(host: str = "127.0.0.1", port: int = 5000, debug: bool = False):
    """启动 Flask 服务器。

    Args:
        host: 监听地址
        port: 监听端口
        debug: 是否开启调试模式
    """
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="ICU监护仪报警疲劳SPC分析器 Web 服务器")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址 (默认: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="监听端口 (默认: 5000)")
    parser.add_argument("--debug", action="store_true", help="开启调试模式")

    args = parser.parse_args()

    run_server(host=args.host, port=args.port, debug=args.debug)
