from typing import Dict, Optional

from ..config import load_config


class AutoApplyer:
    """Prepares application data for job submissions."""

    def __init__(self, user_data: Optional[Dict] = None):
        self.config = load_config()
        self.user_data = user_data or {}

    def get_form_data(self, job: Dict) -> Dict:
        """Extract form-filling data for a job application."""
        personal = self.user_data.get("personal_info", {})
        return {
            "full_name": personal.get("full_name", ""),
            "email": personal.get("email", ""),
            "phone": personal.get("phone", ""),
            "location": personal.get("location", ""),
            "linkedin": personal.get("linkedin", ""),
            "github": personal.get("github", ""),
            "job_url": job.get("url", ""),
            "job_title": job.get("title", ""),
            "company": job.get("company", ""),
        }

    def get_copy_text(self, job: Dict) -> str:
        """Generate copy-paste text for manual application forms."""
        personal = self.user_data.get("personal_info", {})
        lines = [
            f"Name: {personal.get('full_name', '')}",
            f"Email: {personal.get('email', '')}",
            f"Phone: {personal.get('phone', '')}",
            f"Location: {personal.get('location', '')}",
            f"LinkedIn: {personal.get('linkedin', '')}",
            f"GitHub: {personal.get('github', '')}",
            f"Position: {job.get('title', '')}",
            f"Company: {job.get('company', '')}",
        ]
        return "\n".join(lines)

    async def prepare_application(
        self, job: Dict, resume_path: str, cover_letter_path: str
    ) -> Dict:
        """
        Prepare application data for OpenTabs MCP tools.

        Returns a dict with instructions for applying via OpenTabs.
        The actual form filling is done by calling OpenTabs tools:
        1. browser_open_tab - Open job URL
        2. browser_get_page_html - Extract form fields
        3. browser_type_text / browser_click_element - Fill form
        """
        url = job.get("url", "")
        if not url:
            return {"success": False, "error": "No URL provided"}

        return {
            "success": True,
            "url": url,
            "title": job.get("title"),
            "company": job.get("company"),
            "resume_path": resume_path,
            "cover_letter_path": cover_letter_path,
            "form_data": self.get_form_data(job),
            "copy_text": self.get_copy_text(job),
        }
