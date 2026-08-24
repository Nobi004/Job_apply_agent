from typing import Dict


class AutoApplyer:
    async def prepare_application(self, job: Dict, resume_path: str, cover_letter_path: str) -> Dict:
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
            "instructions": [
                f"1. Open tab: {url}",
                "2. Extract form fields with browser_get_page_html",
                "3. Fill name: MD Mahmudun Nobi",
                "4. Fill email: mdmnb435@gmail.com",
                "5. Fill phone: +8801913619685",
                "6. Fill location: Dhaka, Bangladesh",
                "7. Upload resume PDF",
                "8. Submit form",
            ],
        }
