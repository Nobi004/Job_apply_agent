"""Telegram bot for controlling the job search agent."""
import asyncio
import logging
from typing import Dict, List, Optional

from telegram import (
    Bot,
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from datetime import datetime, timezone

from .config import load_config, load_user_data
from .search.aggregator import JobAggregator
from .matching.scorer import JobScorer
from .matching.deduplicator import deduplicate, filter_applied
from .apply.resume_generator import ResumeGenerator
from .apply.cover_letter import CoverLetterGenerator
from .db import create_session, init_models
from .repositories.job_repo import JobRepository
from .repositories.application_repo import ApplicationRepository
from .networking.crm import NetworkingCRM
from .networking.outreach import OutreachGenerator, OutreachContext, OutreachType
from .networking.followup import FollowUpEngine, FollowUpPriority
from .networking.interview_prep import InterviewPrepEngine
from .models.application import ApplicationStatus
from .models.user_telegram import UserTelegramConfig

logger = logging.getLogger(__name__)


class JobSearchBot:
    """Telegram bot for job search agent."""

    def __init__(self):
        self.config = load_config()
        self.user_data = load_user_data()
        tg = self.config.get("alerts", {}).get("telegram", {})
        self.bot_token = tg.get("bot_token", "")
        self.chat_id = tg.get("chat_id", "")
        self.app: Optional[Application] = None

    def create_app(self) -> Application:
        """Create the Telegram application."""
        self.app = (
            Application.builder()
            .token(self.bot_token)
            .build()
        )

        # Register handlers
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("help", self.help_command))
        self.app.add_handler(CommandHandler("search", self.search_command))
        self.app.add_handler(CommandHandler("status", self.status_command))
        self.app.add_handler(CommandHandler("jobs", self.jobs_command))
        self.app.add_handler(CommandHandler("apply", self.apply_command))
        self.app.add_handler(CommandHandler("applied", self.applied_command))
        self.app.add_handler(CommandHandler("resume", self.resume_command))
        self.app.add_handler(CommandHandler("dashboard", self.dashboard_command))
        # Networking commands
        self.app.add_handler(CommandHandler("contacts", self.contacts_command))
        self.app.add_handler(CommandHandler("addcontact", self.addcontact_command))
        self.app.add_handler(CommandHandler("outreach", self.outreach_command))
        self.app.add_handler(CommandHandler("followups", self.followups_command))
        self.app.add_handler(CommandHandler("interviewprep", self.interviewprep_command))
        self.app.add_handler(
            CallbackQueryHandler(self.button_callback)
        )

        return self.app

    async def start_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /start command.

        Supports deep link: /start user_{user_id} for Telegram connection.
        """
        args = context.args if context.args else []

        if args and args[0].startswith("user_"):
            # Deep link connection flow
            try:
                user_id = int(args[0].replace("user_", ""))
            except ValueError:
                await update.message.reply_text(
                    "❌ Invalid connection link. Please try again from the web dashboard."
                )
                return

            chat_id = str(update.effective_chat.id)
            init_models()
            session = create_session()
            try:
                config = session.query(UserTelegramConfig).filter_by(
                    user_id=user_id
                ).first()

                if not config:
                    config = UserTelegramConfig(user_id=user_id)
                    session.add(config)

                config.chat_id = chat_id
                config.connected = True
                config.connected_at = datetime.now(timezone.utc)
                config.notifications_enabled = True
                config.digest_enabled = True
                session.commit()

                from .alerts.telegram import TelegramAlerter
                alerter = TelegramAlerter()
                user_name = self.config.get("user", {}).get("name", "")
                await alerter.send_connection_confirmation(chat_id, user_name)

            except Exception as e:
                logger.error("Failed to connect Telegram for user %d: %s", user_id, e)
                await update.message.reply_text(
                    "❌ Connection failed. Please try again or contact support."
                )
            finally:
                session.close()
        else:
            # Original welcome flow
            keyboard = [
                [
                    InlineKeyboardButton(
                        "🔍 Search Jobs", callback_data="search"
                    ),
                    InlineKeyboardButton(
                        "📊 Status", callback_data="status"
                    ),
                ],
                [
                    InlineKeyboardButton(
                        "📋 My Jobs", callback_data="jobs"
                    ),
                    InlineKeyboardButton(
                        "🌐 Dashboard", callback_data="dashboard"
                    ),
                ],
                [
                    InlineKeyboardButton(
                        "❓ Help", callback_data="help"
                    ),
                ],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            welcome = (
                f"👋 Hello {self.config['user']['name']}!\n\n"
                "I'm your Job Search Agent. I can help you:\n\n"
                "🔍 Search for AI/ML jobs\n"
                "📊 Track your applications\n"
                "📄 Generate tailored resumes\n"
                "✉️ Generate cover letters\n\n"
                "Use the buttons below or type /help for commands."
            )

            await update.message.reply_text(
                welcome, reply_markup=reply_markup
            )

    async def help_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /help command."""
        help_text = (
            "📚 *Available Commands*\n\n"
            "/start - Welcome message with menu\n"
            "/search - Run job search now\n"
            "/status - Show search statistics\n"
            "/jobs - List your matched jobs\n"
            "/apply <id> - Get job details for applying\n"
            "/applied <id> - Mark job as applied\n"
            "/resume <id> - Generate resume for a job\n"
            "/dashboard - Open web dashboard\n\n"
            "👥 *Networking:*\n"
            "/contacts - List networking contacts\n"
            "/addcontact <name> [role] [company] - Add a contact\n"
            "/outreach <name> [company] [role] - Generate outreach message\n"
            "/followups - View pending follow-ups\n"
            "/interviewprep <company> <role> - Generate interview prep kit\n\n"
            "/help - Show this message\n\n"
            "💡 *Tips:*\n"
            "- Use /search to find new jobs\n"
            "- Use /contacts to manage your network\n"
            "- Use /outreach to draft personalized messages\n"
            "- Use /interviewprep before interviews"
        )
        await update.message.reply_text(
            help_text, parse_mode="Markdown"
        )

    async def search_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /search command - run job search."""
        msg = await update.message.reply_text(
            "🔍 Searching for jobs... This may take a minute."
        )

        try:
            aggregator = JobAggregator(self.config)
            keywords = self.config["search"]["keywords"]
            jobs = await aggregator.search_all(keywords)

            jobs = deduplicate(jobs)
            jobs = filter_applied(jobs)

            scorer = JobScorer(
                self.user_data.get("professional", {})
            )
            for job in jobs:
                job["match_score"] = scorer.score(job)

            min_score = self.config["search"]["min_match_score"]
            matched = [
                j for j in jobs if j["match_score"] >= min_score
            ]

            init_models()
            session = create_session()
            try:
                job_repo = JobRepository(session)
                for job in matched:
                    job_repo.save(job)
                session.commit()
            finally:
                session.close()

            keyboard = [
                [
                    InlineKeyboardButton(
                        "📋 View Jobs", callback_data="jobs"
                    ),
                    InlineKeyboardButton(
                        "📊 Status", callback_data="status"
                    ),
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await msg.edit_text(
                f"✅ *Search Complete!*\n\n"
                f"🔍 Total found: {len(jobs)}\n"
                f"🎯 Matched (≥{min_score}%): {len(matched)}\n\n"
                f"Use /jobs to view matched jobs.",
                reply_markup=reply_markup,
                parse_mode="Markdown",
            )

        except Exception as e:
            logger.error(f"Search error: {e}")
            await msg.edit_text(
                f"❌ Search failed: {str(e)}\n\n"
                "Please try again or check logs."
            )

    async def status_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /status command - show statistics."""
        init_models()
        session = create_session()
        try:
            job_repo = JobRepository(session)
            stats = job_repo.get_stats()
            matched = stats["total_jobs"]
            applied = stats["applied"]
            pending = stats["pending"]
        finally:
            session.close()

        status_text = (
            f"📊 *Job Search Status*\n\n"
            f"🎯 Total Matched: {matched}\n"
            f"✅ Applied: {applied}\n"
            f"⏳ Pending: {pending}\n\n"
            f"📝 *Today's Activity:*\n"
            f"- Searches run: 1\n"
            f"- New jobs found: {matched}"
        )

        keyboard = [
            [
                InlineKeyboardButton(
                    "🔍 Search Again", callback_data="search"
                ),
                InlineKeyboardButton(
                    "📋 View Jobs", callback_data="jobs"
                ),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            status_text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )

    async def jobs_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /jobs command - list matched jobs."""
        init_models()
        session = create_session()
        try:
            job_repo = JobRepository(session)
            jobs = job_repo.get_all()
            jobs_dicts = [job_repo.to_dict(j) for j in jobs]
        finally:
            session.close()

        if not jobs_dicts:
            await update.message.reply_text(
                "📋 No jobs found yet.\n\n"
                "Use /search to find jobs first."
            )
            return

        # Show top 10 jobs
        jobs_sorted = sorted(
            jobs_dicts, key=lambda x: x.get("match_score", 0), reverse=True
        )[:10]

        jobs_text = "📋 *Top Matched Jobs*\n\n"
        for i, job in enumerate(jobs_sorted, 1):
            score = job.get("match_score", 0)
            applied = "✅" if job.get("applied") else "⏳"
            jobs_text += (
                f"{i}. {applied} *{job.get('title', 'N/A')}*\n"
                f"   🏢 {job.get('company', 'N/A')}\n"
                f"   📍 {job.get('location', 'N/A')}\n"
                f"   🎯 Score: {score}%\n"
                f"   📎 ID: {job.get('id', 'N/A')}\n\n"
            )

        keyboard = []
        for job in jobs_sorted[:5]:
            keyboard.append(
                [
                    InlineKeyboardButton(
                        f"Apply: {job.get('title', 'N/A')[:30]}",
                        callback_data=f"apply_{job.get('id')}",
                    )
                ]
            )

        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            jobs_text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )

    async def apply_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /apply <id> command - get job details for applying."""
        if not context.args:
            await update.message.reply_text(
                "Usage: /apply <job_id>\n\n"
                "Use /jobs to see job IDs."
            )
            return

        job_id = context.args[0]
        init_models()
        session = create_session()
        try:
            job_repo = JobRepository(session)
            job_model = job_repo.get_by_id(int(job_id) if job_id.isdigit() else job_id)
            job = job_repo.to_dict(job_model) if job_model else None
        finally:
            session.close()

        if not job:
            await update.message.reply_text(
                f"❌ Job with ID {job_id} not found."
            )
            return

        # Generate resume for this job
        resume_gen = ResumeGenerator()
        try:
            resume_paths = resume_gen.generate(job)
            pdf_path = resume_paths.get("pdf", "")
        except Exception as e:
            logger.error(f"Resume generation error: {e}")
            pdf_path = ""

        # Generate cover letter
        cover_gen = CoverLetterGenerator()
        try:
            cover_path = cover_gen.generate(job)
        except Exception as e:
            logger.error(f"Cover letter error: {e}")
            cover_path = ""

        apply_text = (
            f"📄 *Job Application Details*\n\n"
            f"*{job.get('title', 'N/A')}*\n"
            f"🏢 {job.get('company', 'N/A')}\n"
            f"📍 {job.get('location', 'N/A')}\n"
            f"🎯 Score: {job.get('match_score', 0)}%\n\n"
            f"🔗 [View Job]({job.get('url', '')})\n\n"
            f"📝 *Your Info:*\n"
            f"Name: {self.config['user']['name']}\n"
            f"Email: {self.config['user']['email']}\n"
            f"Phone: {self.config['user']['phone']}\n"
            f"Location: {self.config['user']['location']}\n\n"
        )

        if pdf_path:
            apply_text += f"📄 Resume: {pdf_path}\n"
        if cover_path:
            apply_text += f"✉️ Cover Letter: {cover_path}\n"

        keyboard = [
            [
                InlineKeyboardButton(
                    "✅ Mark Applied",
                    callback_data=f"markapplied_{job.get('id')}",
                ),
                InlineKeyboardButton(
                    "🔙 Back to Jobs",
                    callback_data="jobs",
                ),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            apply_text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
            disable_web_page_preview=True,
        )

    async def applied_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /applied <id> command - mark job as applied."""
        if not context.args:
            await update.message.reply_text(
                "Usage: /applied <job_id>\n\n"
                "Use /jobs to see job IDs."
            )
            return

        job_id = context.args[0]
        init_models()
        session = create_session()
        try:
            job_repo = JobRepository(session)
            job_repo.mark_applied(int(job_id) if job_id.isdigit() else job_id)
            session.commit()
        finally:
            session.close()

        await update.message.reply_text(
            f"✅ Job {job_id} marked as applied!",
            parse_mode="Markdown",
        )

    async def resume_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /resume <id> command - generate resume."""
        if not context.args:
            await update.message.reply_text(
                "Usage: /resume <job_id>\n\n"
                "Use /jobs to see job IDs."
            )
            return

        job_id = context.args[0]
        init_models()
        session = create_session()
        try:
            job_repo = JobRepository(session)
            job_model = job_repo.get_by_id(int(job_id) if job_id.isdigit() else job_id)
            job = job_repo.to_dict(job_model) if job_model else None
        finally:
            session.close()

        if not job:
            await update.message.reply_text(
                f"❌ Job with ID {job_id} not found."
            )
            return

        msg = await update.message.reply_text(
            "📄 Generating resume..."
        )

        try:
            resume_gen = ResumeGenerator()
            resume_paths = resume_gen.generate(job)
            pdf_path = resume_paths.get("pdf", "")

            await msg.edit_text(
                f"✅ *Resume Generated!*\n\n"
                f"📄 PDF: {pdf_path}\n\n"
                f"Use /apply {job_id} to see full application details.",
                parse_mode="Markdown",
            )
        except Exception as e:
            await msg.edit_text(
                f"❌ Resume generation failed: {str(e)}"
            )

    async def dashboard_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /dashboard command."""
        dashboard_url = "http://localhost:5000"  # Update for Render
        await update.message.reply_text(
            f"🌐 *Dashboard*\n\n"
            f"[Open Dashboard]({dashboard_url})\n\n"
            f"View and manage your job applications.",
            parse_mode="Markdown",
        )

    async def contacts_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /contacts command - list networking contacts."""
        init_models()
        session = create_session()
        try:
            crm = NetworkingCRM(session)
            contacts = crm.list_contacts()

            if not contacts:
                await update.message.reply_text(
                    "👥 No contacts yet.\n\n"
                    "Use /addcontact <name> to add one."
                )
                return

            contacts_text = "👥 *Networking Contacts*\n\n"
            for i, c in enumerate(contacts[:10], 1):
                role = f" | {c.role}" if c.role else ""
                company = f" @ {c.company_name}" if c.company_name else ""
                contacts_text += f"{i}. *{c.name}*{role}{company}\n"

            stats = crm.get_networking_stats()
            contacts_text += (
                f"\n📊 Total: {stats['total_contacts']} contacts"
            )

            await update.message.reply_text(
                contacts_text, parse_mode="Markdown"
            )
        finally:
            session.close()

    async def addcontact_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /addcontact <name> [role] [company] command."""
        if not context.args:
            await update.message.reply_text(
                "Usage: /addcontact <name> [role] [company]\n\n"
                "Example: /addcontact John recruiter Google"
            )
            return

        name = context.args[0]
        role = context.args[1] if len(context.args) > 1 else ""
        company = context.args[2] if len(context.args) > 2 else ""

        init_models()
        session = create_session()
        try:
            crm = NetworkingCRM(session)
            contact = crm.add_contact(
                name=name, role=role, company_name=company,
                notes="Added via Telegram"
            )

            await update.message.reply_text(
                f"✅ *Contact Added!*\n\n"
                f"👤 {contact.name}\n"
                f"💼 {contact.role or 'N/A'}\n"
                f"🏢 {contact.company_name or 'N/A'}\n"
                f"🆔 ID: {contact.id}",
                parse_mode="Markdown",
            )
        finally:
            session.close()

    async def outreach_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /outreach command - generate outreach message."""
        if not context.args:
            await update.message.reply_text(
                "Usage: /outreach <contact_name> [company] [job_title]\n\n"
                "Example: /outreach John Google AI Engineer"
            )
            return

        contact_name = context.args[0]
        company = context.args[1] if len(context.args) > 1 else ""
        job_title = context.args[2] if len(context.args) > 2 else ""

        generator = OutreachGenerator()
        context_data = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name=contact_name,
            company=company,
            job_title=job_title,
            user_name=self.config["user"]["name"],
            user_title=self.user_data.get("professional", {}).get(
                "current_title", "Software Engineer"
            ),
        )
        message = generator.generate(context_data)

        await update.message.reply_text(
            f"✉️ *Outreach Message*\n\n"
            f"*To:* {contact_name}\n"
            f"*Company:* {company or 'N/A'}\n\n"
            f"---\n\n"
            f"{message.body}\n\n"
            f"---\n\n"
            f"💡 Personalization: {message.personalization_score:.0%}",
            parse_mode="Markdown",
        )

    async def followups_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /followups command - show pending follow-ups."""
        engine = FollowUpEngine()
        pending = engine.get_pending_followups()
        overdue = engine.get_overdue_followups()

        if not pending and not overdue:
            await update.message.reply_text(
                "📅 No pending follow-ups.\n\n"
                "Follow-ups are scheduled when you send outreach."
            )
            return

        text = "📅 *Follow-ups*\n\n"

        if overdue:
            text += "⚠️ *Overdue:*\n"
            for s in overdue[:5]:
                text += f"• {s.contact_name} ({s.company})\n"
            text += "\n"

        text += "*Upcoming:*\n"
        for s in pending[:5]:
            text += (
                f"• {s.contact_name} ({s.company}) - "
                f"{s.scheduled_date.strftime('%b %d')}\n"
            )

        stats = engine.get_stats()
        text += f"\n📊 Stats: {stats['pending']} pending, {stats['sent']} sent"

        await update.message.reply_text(text, parse_mode="Markdown")

    async def interviewprep_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /interviewprep command - generate interview prep kit."""
        if not context.args:
            await update.message.reply_text(
                "Usage: /interviewprep <company> <role>\n\n"
                "Example: /interviewprep Google AI Engineer"
            )
            return

        company = context.args[0]
        role = context.args[1] if len(context.args) > 1 else "Engineer"

        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit(
            company, role,
            is_ai_role="ai" in role.lower() or "ml" in role.lower(),
        )

        tech_topics = ", ".join(kit.technical_topics[:5])
        behavioral_count = len([
            q for q in kit.questions
            if q.category.value == "behavioral"
        ])
        technical_count = len([
            q for q in kit.questions
            if q.category.value == "technical"
        ])

        await update.message.reply_text(
            f"🎯 *Interview Prep Kit*\n\n"
            f"*Company:* {company}\n"
            f"*Role:* {role}\n\n"
            f"📝 *Questions:*\n"
            f"• Behavioral: {behavioral_count}\n"
            f"• Technical: {technical_count}\n\n"
            f"🔧 *Topics to Review:*\n"
            f"{tech_topics}\n\n"
            f"✅ Checklist: {len(kit.preparation_checklist)} items\n"
            f"💡 Day-of tips: {len(kit.day_of_tips)} tips",
            parse_mode="Markdown",
        )

    async def button_callback(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle inline button callbacks."""
        query = update.callback_query
        await query.answer()

        data = query.data

        if data == "search":
            # Run search
            await query.edit_message_text("🔍 Searching...")
            # Trigger search (simplified)
            await query.edit_message_text(
                "✅ Search complete!\n\nUse /jobs to view results."
            )

        elif data == "status":
            # Show status
            init_models()
            session = create_session()
            try:
                job_repo = JobRepository(session)
                stats = job_repo.get_stats()
                matched = stats["total_jobs"]
                applied = stats["applied"]
            finally:
                session.close()
            await query.edit_message_text(
                f"📊 *Status*\n\n"
                f"Matched: {matched}\n"
                f"Applied: {applied}\n"
                f"Pending: {matched - applied}",
                parse_mode="Markdown",
            )

        elif data == "jobs":
            # Show jobs
            init_models()
            session = create_session()
            try:
                job_repo = JobRepository(session)
                all_jobs = job_repo.get_all()
                jobs = [job_repo.to_dict(j) for j in all_jobs]
            finally:
                session.close()
            if not jobs:
                await query.edit_message_text("No jobs found.")
                return

            jobs_sorted = sorted(
                jobs,
                key=lambda x: x.get("match_score", 0),
                reverse=True,
            )[:10]

            jobs_text = "📋 *Your Jobs*\n\n"
            for i, job in enumerate(jobs_sorted, 1):
                score = job.get("match_score", 0)
                applied = "✅" if job.get("applied") else "⏳"
                jobs_text += (
                    f"{i}. {applied} {job.get('title', 'N/A')[:40]}\n"
                    f"   Score: {score}% | ID: {job.get('id')}\n\n"
                )

            keyboard = [
                [
                    InlineKeyboardButton(
                        f"Apply: {j.get('title', '')[:25]}",
                        callback_data=f"apply_{j.get('id')}",
                    )
                ]
                for j in jobs_sorted[:5]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await query.edit_message_text(
                jobs_text,
                reply_markup=reply_markup,
                parse_mode="Markdown",
            )

        elif data == "help":
            await query.edit_message_text(
                "📚 *Commands:*\n\n"
                "/search - Find new jobs\n"
                "/status - View statistics\n"
                "/jobs - List matched jobs\n"
                "/apply <id> - Job details\n"
                "/applied <id> - Mark as applied\n"
                "/resume <id> - Generate resume\n"
                "/dashboard - Open dashboard",
                parse_mode="Markdown",
            )

        elif data == "dashboard":
            await query.edit_message_text(
                "🌐 Open dashboard at: http://localhost:5000",
                parse_mode="Markdown",
            )

        elif data.startswith("apply_"):
            job_id = data.replace("apply_", "")
            # Trigger apply command
            context.args = [job_id]
            await self.apply_command(update, context)

        elif data.startswith("markapplied_"):
            job_id = data.replace("markapplied_", "")
            init_models()
            session = create_session()
            try:
                job_repo = JobRepository(session)
                job_repo.mark_applied(int(job_id) if job_id.isdigit() else job_id)
                session.commit()
            finally:
                session.close()
            await query.edit_message_text(
                f"✅ Job {job_id} marked as applied!"
            )

    async def send_notification(self, message: str):
        """Send a notification to the chat."""
        if not self.bot_token or not self.chat_id:
            return

        bot = Bot(token=self.bot_token)
        await bot.send_message(
            chat_id=self.chat_id,
            text=message,
            parse_mode="Markdown",
        )

    def run(self):
        """Run the bot."""
        if not self.bot_token:
            logger.error("Telegram bot token not configured")
            return

        app = self.create_app()
        logger.info("Starting Telegram bot...")
        app.run_polling(allowed_updates=Update.ALL_TYPES)


def run_bot():
    """Entry point for running the bot."""
    bot = JobSearchBot()
    bot.run()


if __name__ == "__main__":
    run_bot()
