from flask import Flask, render_template, jsonify, request

from .database import get_all_jobs, get_stats, mark_applied, get_pending_jobs
from ..apply.auto_apply import AutoApplyer

import pathlib

app = Flask(__name__, template_folder=str(pathlib.Path(__file__).parent.parent.parent / "templates"))

auto_applyer = AutoApplyer()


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


@app.route("/api/job/<int:job_id>/apply", methods=["POST"])
def api_apply(job_id):
    jobs = get_all_jobs()
    job = next((j for j in jobs if j["id"] == job_id), None)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    form_data = auto_applyer.get_form_data(job)
    return jsonify({
        "success": True,
        "job": job,
        "form_data": form_data,
        "url": job.get("url", ""),
    })


@app.route("/api/job/<int:job_id>/prefill", methods=["POST"])
def api_prefill(job_id):
    jobs = get_all_jobs()
    job = next((j for j in jobs if j["id"] == job_id), None)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    form_data = auto_applyer.get_form_data(job)
    return jsonify({
        "success": True,
        "form_data": form_data,
        "instructions": auto_applyer.get_fill_instructions(job),
    })


@app.route("/api/job/<int:job_id>/mark-applied", methods=["POST"])
def api_mark_applied(job_id):
    data = request.get_json() or {}
    resume_path = data.get("resume_path", "")
    cover_letter_path = data.get("cover_letter_path", "")
    mark_applied(job_id, resume_path, cover_letter_path)
    return jsonify({"success": True})


@app.route("/api/job/<int:job_id>/copy-text", methods=["GET"])
def api_copy_text(job_id):
    jobs = get_all_jobs()
    job = next((j for j in jobs if j["id"] == job_id), None)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    copy_text = auto_applyer.get_copy_text(job)
    return jsonify({"success": True, "text": copy_text})


def run_dashboard(port=5000, debug=False):
    app.run(port=port, debug=debug)
