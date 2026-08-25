"""Flask dashboard for job search agent."""
import os
from flask import Flask, render_template, jsonify, request

from .database import get_all_jobs, get_stats, get_job_by_id, mark_applied
from ..apply.auto_apply import AutoApplyer
from ..config import load_config

app = Flask(
    __name__,
    template_folder=str(__import__("pathlib").Path(__file__).parent.parent / "templates"),
)

app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-production")
auto_applyer = AutoApplyer()


@app.route("/")
def index():
    """Main dashboard page."""
    jobs = get_all_jobs()
    stats = get_stats()
    return render_template("dashboard.html", jobs=jobs, stats=stats)


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "healthy", "version": "1.0.0"})


@app.route("/api/jobs")
def api_jobs():
    """API endpoint for jobs."""
    return jsonify(get_all_jobs())


@app.route("/api/stats")
def api_stats():
    """API endpoint for statistics."""
    return jsonify(get_stats())


@app.route("/api/job/<job_id>")
def api_job(job_id):
    """API endpoint for a single job."""
    job = get_job_by_id(int(job_id) if job_id.isdigit() else job_id)
    if job:
        return jsonify(job)
    return jsonify({"error": "Job not found"}), 404


@app.route("/api/job/<job_id>/apply", methods=["POST"])
def api_apply(job_id):
    """Mark a job as applied."""
    mark_applied(int(job_id) if job_id.isdigit() else job_id)
    return jsonify({"success": True})


@app.route("/api/job/<job_id>/prefill", methods=["POST"])
def api_prefill(job_id):
    """Get pre-fill information for a job."""
    config = load_config()
    job = get_job_by_id(int(job_id) if job_id.isdigit() else job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    form_data = auto_applyer.get_form_data(job)
    return jsonify({
        "success": True,
        "form_data": form_data,
        "instructions": auto_applyer.get_fill_instructions(job),
    })


@app.route("/api/job/<job_id>/copy-text", methods=["GET"])
def api_copy_text(job_id):
    """Get copy-paste text for a job application."""
    config = load_config()
    job = get_job_by_id(int(job_id) if job_id.isdigit() else job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    copy_text = auto_applyer.get_copy_text(job)
    return jsonify({"success": True, "text": copy_text})


def run_dashboard(port=5000, debug=False):
    """Run the dashboard."""
    app.run(host="0.0.0.0", port=port, debug=debug)
