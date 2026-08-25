from flask import Flask, render_template, jsonify

from .database import get_all_jobs, get_stats

app = Flask(__name__, template_folder=str(__import__("pathlib").Path(__file__).parent.parent.parent / "templates"))


@app.route("/")
def index():
    jobs = get_all_jobs()
    stats = get_stats()
    return render_template("dashboard.html", jobs=jobs, stats=stats)


@app.route("/api/jobs")
def api_jobs():
    return jsonify(get_all_jobs())


@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats())


def run_dashboard(port=5000, debug=False):
    app.run(port=port, debug=debug)
