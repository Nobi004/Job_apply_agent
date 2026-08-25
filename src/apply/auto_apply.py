import json
from pathlib import Path
from typing import Dict

from ..config import load_config, load_user_data


class AutoApplyer:
    BASE_DIR = Path(__file__).parent.parent.parent

    def __init__(self):
        self.config = load_config()
        self.user_data = load_user_data()
        self.user = self.config.get("user", {})
        self.personal = self.user_data.get("personal_info", {})

    def get_form_data(self, job: Dict) -> Dict:
        """Return user data for form pre-filling."""
        return {
            "first_name": self.personal.get("first_name", ""),
            "last_name": self.personal.get("last_name", ""),
            "full_name": self.personal.get("full_name", ""),
            "email": self.personal.get("email", ""),
            "phone": self.personal.get("phone", ""),
            "location": self.personal.get("location", ""),
            "city": self.personal.get("city", ""),
            "state": self.personal.get("state", ""),
            "country": self.personal.get("country", ""),
            "linkedin": self.personal.get("linkedin", ""),
            "github": self.personal.get("github", ""),
            "resume_path": job.get("resume_path", ""),
            "cover_letter_path": job.get("cover_letter_path", ""),
            "job_url": job.get("url", ""),
            "job_title": job.get("title", ""),
            "company": job.get("company", ""),
        }

    def get_fill_instructions(self, job: Dict) -> str:
        """Generate step-by-step instructions for filling the form."""
        data = self.get_form_data(job)
        instructions = f"""Apply to: {data['job_title']} at {data['company']}
URL: {data['job_url']}

Personal Info to Fill:
- First Name: {data['first_name']}
- Last Name: {data['last_name']}
- Email: {data['email']}
- Phone: {data['phone']}
- Location: {data['location']}

Resume: {data['resume_path']}
Cover Letter: {data['cover_letter_path']}
"""
        return instructions

    def get_copy_text(self, job: Dict) -> str:
        """Generate text to copy for form filling."""
        data = self.get_form_data(job)
        return f"{data['first_name']} {data['last_name']}\n{data['email']}\n{data['phone']}\n{data['location']}"
