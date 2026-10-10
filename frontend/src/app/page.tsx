import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, ArrowRight, Search, Bookmark, FileText, Check, MoveUpRight, Compass, MessageCircle, Sparkles } from "lucide-react";
import Brand from "@/components/Brand";
import LandingActions from "@/components/LandingActions";
import styles from "./landing.module.css";

export const metadata: Metadata = {
  title: "CareerOS — Your next move starts here",
  description: "Discover remote jobs, organize your search, understand your resume and prepare for interviews. Free personal career tools, all in one place.",
  openGraph: { title: "CareerOS — Your next move starts here", description: "A little more clarity. A lot more momentum. Free tools for your next career move.", type: "website" },
};
const features = [
  { icon: Search, number: "01", title: "Find your next possibility.", text: "Search remote opportunities from Remotive when you need them. Save the roles that feel right and keep your shortlist together.", tag: "DISCOVER & SAVE" },
  { icon: FileText, number: "02", title: "See what your resume says.", text: "Upload a PDF, DOCX or TXT resume. Explore keyword and skill feedback to spot gaps and make your next edit with more confidence.", tag: "RESUME & SKILLS" },
  { icon: MessageCircle, number: "03", title: "Walk in more prepared.", text: "Get structured interview prompts and preparation templates. Keep your profile, search preferences and application progress in one workspace.", tag: "PREPARE & ORGANIZE" },
];
export default function Home() {
  return <div className={styles.landing}>
    <a href="#main" className={styles.skip}>Skip to content</a>
    <header className={styles.header}>
      <Link href="/" aria-label="CareerOS home"><Brand /></Link>
      <nav aria-label="Main navigation" className={styles.nav}><a href="#features">Why CareerOS</a><a href="#how-it-works">How it works</a><a href="#free">The free plan</a></nav>
      <LandingActions variant="nav" />
    </header>
    <main id="main">
      <section className={styles.hero}>
        <div className={styles.heroCopy}>
          <p className={styles.eyebrow}><span /> YOUR CAREER. YOUR NEXT CHAPTER.</p>
          <h1>Less searching.<br />More <span>moving<br className={styles.desktopBreak} /> forward.</span></h1>
          <p className={styles.intro}>Your next opportunity deserves a clearer path. Find jobs, sharpen your resume and prepare for what&apos;s next — all in one free workspace.</p>
          <LandingActions variant="hero" />
          <p className={styles.reassurance}><Check size={15} /> Free personal tools <span>·</span> No credit card required</p>
        </div>
        <div className={styles.heroVisual} aria-label="Illustrative preview of the CareerOS workspace">
          <div className={styles.visualLabel}><span>YOUR NEXT MOVE, IN FOCUS</span><ArrowUpRight size={18} /></div>
          <div className={styles.preview}>
            <div className={styles.previewTop}><Brand compact /><span className={styles.previewAvatar}>YOU</span></div>
            <div className={styles.previewBody}>
              <p className={styles.smallLabel}>CAREER HOME</p><h2>Make room for<br />what&apos;s next.</h2>
              <div className={styles.previewTabs}><span className={styles.activeTab}>Your shortlist</span><span>Your resume</span></div>
              <div className={styles.jobCard}><span className={styles.companyIcon}>N</span><div><strong>Product Designer</strong><p>Example company · Remote</p></div><Bookmark size={18} /><span className={styles.jobTag}>Design</span></div>
              <div className={styles.jobCard}><span className={`${styles.companyIcon} ${styles.companyGreen}`}>S</span><div><strong>Frontend Developer</strong><p>Example company · Remote</p></div><Bookmark size={18} /><span className={styles.jobTag}>Engineering</span></div>
              <div className={styles.nextStep}><span><Compass size={20} /></span><div><strong>One step at a time.</strong><p>Choose a role. Build your next chapter.</p></div><ArrowRight size={18} /></div>
            </div>
          </div>
          <div className={styles.floatingCard}><span className={styles.floatingIcon}><Check size={23} /></span><div><strong>A little more clarity.</strong><p>A lot more momentum.</p></div></div>
          <p className={styles.previewCaption}>Illustrative preview · sample roles, not live listings</p>
          <div className={styles.orbit} aria-hidden="true"><MoveUpRight /></div>
        </div>
      </section>
      <div className={styles.benefitStrip}><span>BUILT FOR YOUR NEXT CHAPTER</span><p><Check size={17} /> Remote job discovery</p><p><Check size={17} /> Resume insights</p><p><Check size={17} /> Interview preparation</p><p><Check size={17} /> One organized workspace</p></div>
      <section id="features" className={styles.section}>
        <div className={styles.sectionHeading}><div><p className={styles.eyebrow}>LESS FRICTION. MORE DIRECTION.</p><h2>A career toolkit.<br />With you at the center.</h2></div><p>From &ldquo;where do I start?&rdquo; to your next confident step. Keep the useful things together, and focus on what matters.</p></div>
        <div className={styles.featureGrid}>{features.map(({ icon: Icon, ...feature }) => <article className={styles.featureCard} key={feature.number}><div className={styles.featureTop}><Icon size={27} strokeWidth={1.6} /><span>{feature.number}</span></div><p className={styles.smallLabel}>{feature.tag}</p><h3>{feature.title}</h3><p>{feature.text}</p></article>)}</div>
      </section>
      <section id="how-it-works" className={styles.howSection}>
        <div><p className={styles.eyebrow}>START SMALL. GO SOMEWHERE.</p><h2>Your next move<br />starts with three.</h2><Link href="/login" className={styles.textLink}>Open your workspace <ArrowUpRight size={18} /></Link></div>
        <ol className={styles.steps}><li><span>01</span><div><h3>Make it yours.</h3><p>Sign in with Google and add your profile, skills and search preferences.</p></div></li><li><span>02</span><div><h3>Explore the possibilities.</h3><p>Search remote jobs, save interesting roles and review your resume feedback.</p></div></li><li><span>03</span><div><h3>Take your next step.</h3><p>Prepare for interviews and track your progress. Apply directly with the employer when you&apos;re ready.</p></div></li></ol>
      </section>
      <section id="free" className={styles.freeSection}>
        <div><p className={styles.eyebrow}>A FAIR START, FOR EVERYONE.</p><h2>Your ambition doesn&apos;t<br />need a subscription.</h2><p>CareerOS personal tools are free to use. No checkout, no credit card, just a place to move your career forward.</p><LandingActions variant="hero" /></div>
        <div className={styles.planCard}><div className={styles.planHeading}><Sparkles size={22} /><span>THE PERSONAL WORKSPACE</span></div><p className={styles.price}>Free<span> / to get moving</span></p><ul>{["On-demand remote job search & saved jobs", "Profile & application organization", "Resume uploads & local skill feedback", "Interview preparation templates", "Optional Telegram account connection"].map(item => <li key={item}><Check size={17} />{item}</li>)}</ul><p className={styles.planNote}>Free hosting and upload limits apply. Resume feedback uses local rules, not paid AI. Search runs on demand; continuous monitoring, automatic applications and paid AI generation aren&apos;t included.</p></div>
      </section>
      <section className={styles.faqSection}><p className={styles.eyebrow}>A FEW THINGS TO KNOW</p><h2>Clarity before you start.</h2><div className={styles.faqs}>
        <details><summary>Is CareerOS really free?</summary><p>Yes. The current personal workspace has no subscription or payment step. It runs on free hosting, so availability, storage and usage limits apply. Paid AI and automatic applications are disabled.</p></details>
        <details><summary>Where do the jobs come from?</summary><p>Remote job searches use Remotive on demand. Listings depend on the provider&apos;s available roles. Always review the original listing and apply through the employer.</p></details>
        <details><summary>How does resume feedback work?</summary><p>CareerOS parses your uploaded resume and uses local keyword and skill rules. Feedback is a preparation aid; it does not predict hiring decisions or guarantee an interview.</p></details>
        <details><summary>What do I need to get started?</summary><p>A Google account is enough to sign in to your personal workspace. Add a profile and optionally upload a PDF, DOCX or TXT resume. You choose which tools to use.</p></details>
      </div></section>
      <section className={styles.closing}><p className={styles.eyebrow}>YOUR NEXT CHAPTER IS STILL UNWRITTEN.</p><h2>Let&apos;s make your<br />next move count.</h2><LandingActions variant="hero" /></section>
    </main>
    <footer className={styles.footer}><Link href="/" aria-label="CareerOS home"><Brand /></Link><p>A clearer path to what&apos;s next.</p><div><a href="#features">Features</a><a href="#free">Free plan</a><Link href="/login">Sign in <ArrowUpRight size={14} /></Link></div><small>© {new Date().getFullYear()} CareerOS</small></footer>
  </div>;
}
