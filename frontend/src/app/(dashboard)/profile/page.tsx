"use client";

import { useEffect, useState } from "react";
import GlassButton from "@/components/ui/GlassButton";
import GlassInput from "@/components/ui/GlassInput";
import GlassBadge from "@/components/ui/GlassBadge";
import EmptyState from "@/components/ui/EmptyState";
import {
  getProfile,
  updateProfile,
  getSkills,
  addSkill,
  deleteSkill,
  getExperience,
  addExperience,
  deleteExperience,
  getCareerPreferences,
  updateCareerPreferences,
  Profile,
  Skill,
  Experience,
  CareerPreferences,
} from "@/lib/api";
import { User, Briefcase, Target, Plus, X } from "lucide-react";

type Tab = "about" | "skills" | "career";

export default function ProfilePage() {
  const [tab, setTab] = useState<Tab>("about");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [experience, setExperience] = useState<Experience[]>([]);
  const [careerPrefs, setCareerPrefs] = useState<CareerPreferences | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");
  const [newSkill, setNewSkill] = useState("");
  const [newExp, setNewExp] = useState({ company: "", role: "", location: "", description: "" });

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    setLoading(true);
    try {
      const [p, s, e, c] = await Promise.allSettled([
        getProfile(),
        getSkills(),
        getExperience(),
        getCareerPreferences(),
      ]);
      if (p.status === "fulfilled") setProfile(p.value);
      if (s.status === "fulfilled") setSkills(s.value);
      if (e.status === "fulfilled") setExperience(e.value);
      if (c.status === "fulfilled") setCareerPrefs(c.value);
    } finally {
      setLoading(false);
    }
  }

  const handleSaveProfile = async () => {
    if (!profile) return;
    setSaving(true);
    setNotice("");
    setFormError("");
    try {
      const updated = await updateProfile(profile);
      setProfile(updated);
      setNotice("Profile saved");
    } catch (err: any) {
      setFormError(err.message || "Failed to save profile");
    } finally {
      setSaving(false);
    }
  };

  const handleAddSkill = async () => {
    if (!newSkill.trim()) return;
    setNotice("");
    setFormError("");
    try {
      const skill = await addSkill({ name: newSkill.trim() });
      setSkills((prev) => [...prev, skill]);
      setNewSkill("");
      setNotice(`Skill “${skill.name}” added`);
    } catch (err: any) {
      setFormError(err.message || "Failed to add skill");
    }
  };

  const handleDeleteSkill = async (id: number) => {
    setNotice("");
    setFormError("");
    try {
      await deleteSkill(id);
      setSkills((prev) => prev.filter((s) => s.id !== id));
      setNotice("Skill removed");
    } catch (err: any) {
      setFormError(err.message || "Failed to delete skill");
    }
  };

  const handleAddExperience = async () => {
    if (!newExp.company.trim() || !newExp.role.trim()) return;
    setNotice("");
    setFormError("");
    try {
      const exp = await addExperience(newExp);
      setExperience((prev) => [...prev, exp]);
      setNewExp({ company: "", role: "", location: "", description: "" });
      setNotice("Experience added");
    } catch (err: any) {
      setFormError(err.message || "Failed to add experience");
    }
  };

  const handleDeleteExperience = async (id: number) => {
    setNotice("");
    setFormError("");
    try {
      await deleteExperience(id);
      setExperience((prev) => prev.filter((e) => e.id !== id));
      setNotice("Experience removed");
    } catch (err: any) {
      setFormError(err.message || "Failed to delete experience");
    }
  };

  const handleSaveCareer = async () => {
    if (!careerPrefs) return;
    setSaving(true);
    setNotice("");
    setFormError("");
    try {
      const updated = await updateCareerPreferences(careerPrefs);
      setCareerPrefs(updated);
      setNotice("Career preferences saved");
    } catch (err: any) {
      setFormError(err.message || "Failed to save career preferences");
    } finally {
      setSaving(false);
    }
  };

  const TABS: { key: Tab; label: string; icon: typeof User }[] = [
    { key: "about", label: "About", icon: User },
    { key: "skills", label: "Skills", icon: Briefcase },
    { key: "career", label: "Career", icon: Target },
  ];

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="glass p-6 h-64 shimmer rounded-glass" />
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Profile</h1>
        <p className="text-white/40 text-sm">Manage your career profile</p>
      </div>

      {notice && <p role="status" className="text-accent-green text-sm">{notice}</p>}
      {formError && <p role="alert" className="text-accent-red text-sm">{formError}</p>}

      <div className="flex gap-2">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => {
              setTab(t.key);
              setNotice("");
              setFormError("");
            }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 flex items-center gap-2 ${
              tab === t.key
                ? "bg-white/15 text-white"
                : "bg-white/5 text-white/40 hover:bg-white/10"
            }`}
          >
            <t.icon size={16} />
            {t.label}
          </button>
        ))}
      </div>

      {/* About Tab */}
      {tab === "about" && profile && (
        <div className="glass p-6 space-y-5">
          <h2 className="text-lg font-semibold text-white">About You</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Full Name</label>
              <GlassInput
                aria-label="Full name"
                value={profile.name}
                onChange={(e) => setProfile({ ...profile, name: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Email</label>
              <GlassInput
                aria-label="Email"
                type="email"
                value={profile.email}
                onChange={(e) => setProfile({ ...profile, email: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Phone</label>
              <GlassInput
                aria-label="Phone"
                value={profile.phone || ""}
                onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Location</label>
              <GlassInput
                aria-label="Location"
                value={profile.location || ""}
                onChange={(e) => setProfile({ ...profile, location: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Job Title</label>
              <GlassInput
                aria-label="Job title"
                value={profile.title || ""}
                onChange={(e) => setProfile({ ...profile, title: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Years of Experience</label>
              <GlassInput
                aria-label="Years of experience"
                type="number"
                value={profile.years_experience ?? ""}
                onChange={(e) => setProfile({ ...profile, years_experience: Number(e.target.value) })}
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-white/50 mb-1.5">Summary</label>
              <textarea
                aria-label="Professional summary"
                value={profile.summary || ""}
              onChange={(e) => setProfile({ ...profile, summary: e.target.value })}
              className="w-full h-24 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors resize-none text-sm"
              placeholder="Brief professional summary..."
            />
          </div>
          <div className="flex gap-6">
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={profile.requires_sponsorship}
                onChange={(e) => setProfile({ ...profile, requires_sponsorship: e.target.checked })}
                className="sr-only peer"
              />
              <div className="w-10 h-5 bg-white/10 rounded-full peer-focus-visible:ring-2 peer-focus-visible:ring-accent-blue/60 peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white relative" />
              <span className="text-sm text-white/60">Requires Sponsorship</span>
            </label>
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={profile.willing_to_relocate}
                onChange={(e) => setProfile({ ...profile, willing_to_relocate: e.target.checked })}
                className="sr-only peer"
              />
              <div className="w-10 h-5 bg-white/10 rounded-full peer-focus-visible:ring-2 peer-focus-visible:ring-accent-blue/60 peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white relative" />
              <span className="text-sm text-white/60">Willing to Relocate</span>
            </label>
          </div>
          <GlassButton
            onClick={handleSaveProfile}
            disabled={saving}
            className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
          >
            {saving ? "Saving..." : "Save Profile"}
          </GlassButton>
        </div>
      )}

      {/* Skills Tab */}
      {tab === "skills" && (
        <div className="glass p-6 space-y-5">
          <h2 className="text-lg font-semibold text-white">Skills</h2>
          <div className="flex gap-2">
            <GlassInput
              aria-label="New skill"
              value={newSkill}
              onChange={(e) => setNewSkill(e.target.value)}
              placeholder="Add a skill..."
              onKeyDown={(e) => e.key === "Enter" && handleAddSkill()}
            />
            <GlassButton onClick={handleAddSkill} className="bg-accent-blue text-white shrink-0">
              <Plus size={16} /> Add
            </GlassButton>
          </div>
          {skills.length === 0 ? (
            <EmptyState
              icon={<Briefcase size={32} />}
              title="No skills yet"
              description="Add skills to improve job matching"
            />
          ) : (
            <div className="flex flex-wrap gap-2">
              {skills.map((skill) => (
                <div
                  key={skill.id}
                  className="flex items-center gap-2 px-3 py-1.5 bg-white/8 rounded-lg"
                >
                  <span className="text-sm text-white/80">{skill.name}</span>
                  {skill.is_primary && <GlassBadge variant="success">Primary</GlassBadge>}
                  <button
                    onClick={() => handleDeleteSkill(skill.id)}
                    aria-label={`Remove skill ${skill.name}`}
                    className="text-white/30 hover:text-accent-red transition-colors"
                  >
                    <X size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}

          <h3 className="text-sm font-semibold text-white/70 mt-6">Experience</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <GlassInput
              aria-label="Experience company"
              value={newExp.company}
              onChange={(e) => setNewExp({ ...newExp, company: e.target.value })}
              placeholder="Company"
            />
            <GlassInput
              aria-label="Experience role"
              value={newExp.role}
              onChange={(e) => setNewExp({ ...newExp, role: e.target.value })}
              placeholder="Role"
            />
            <GlassInput
              aria-label="Experience location"
              value={newExp.location}
              onChange={(e) => setNewExp({ ...newExp, location: e.target.value })}
              placeholder="Location"
            />
            <GlassButton onClick={handleAddExperience} className="bg-accent-blue text-white">
              <Plus size={16} /> Add Experience
            </GlassButton>
          </div>
          {experience.length > 0 && (
            <div className="space-y-2 mt-4">
              {experience.map((exp) => (
                <div key={exp.id} className="flex items-center justify-between p-3 bg-white/5 rounded-lg">
                  <div>
                    <span className="text-sm font-medium text-white">{exp.role}</span>
                    <span className="text-sm text-white/40"> at {exp.company}</span>
                  </div>
                  <button
                    onClick={() => handleDeleteExperience(exp.id)}
                    aria-label={`Remove experience ${exp.role} at ${exp.company}`}
                    className="text-white/30 hover:text-accent-red transition-colors"
                  >
                    <X size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Career Tab */}
      {tab === "career" && careerPrefs && (
        <div className="glass p-6 space-y-5">
          <h2 className="text-lg font-semibold text-white">Career Preferences</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Preferred Roles (comma-separated)</label>
              <GlassInput
                aria-label="Preferred roles"
                value={careerPrefs.preferred_roles || ""}
                onChange={(e) => setCareerPrefs({ ...careerPrefs, preferred_roles: e.target.value })}
                placeholder="AI Engineer, ML Engineer..."
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Preferred Locations</label>
              <GlassInput
                aria-label="Preferred locations"
                value={careerPrefs.preferred_locations || ""}
                onChange={(e) => setCareerPrefs({ ...careerPrefs, preferred_locations: e.target.value })}
                placeholder="Remote, Dhaka, New York..."
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Min Salary</label>
              <GlassInput
                aria-label="Minimum salary"
                type="number"
                value={careerPrefs.min_salary ?? ""}
                onChange={(e) => setCareerPrefs({ ...careerPrefs, min_salary: e.target.value ? Number(e.target.value) : null })}
                placeholder="No minimum"
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Salary Currency</label>
              <GlassInput
                aria-label="Salary currency"
                value={careerPrefs.salary_currency || "USD"}
                onChange={(e) => setCareerPrefs({ ...careerPrefs, salary_currency: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Preferred Industries</label>
              <GlassInput
                aria-label="Preferred industries"
                value={careerPrefs.preferred_industries || ""}
                onChange={(e) => setCareerPrefs({ ...careerPrefs, preferred_industries: e.target.value })}
                placeholder="Tech, Finance..."
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Excluded Companies</label>
              <GlassInput
                aria-label="Excluded companies"
                value={careerPrefs.excluded_companies || ""}
                onChange={(e) => setCareerPrefs({ ...careerPrefs, excluded_companies: e.target.value })}
                placeholder="Company A, Company B..."
              />
            </div>
          </div>
          <label className="flex items-center gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={careerPrefs.remote_only}
              onChange={(e) => setCareerPrefs({ ...careerPrefs, remote_only: e.target.checked })}
              className="sr-only peer"
            />
            <div className="w-10 h-5 bg-white/10 rounded-full peer-focus-visible:ring-2 peer-focus-visible:ring-accent-blue/60 peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white/40 after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-accent-blue/50 peer-checked:after:bg-white relative" />
            <span className="text-sm text-white/60">Remote Only</span>
          </label>
          <GlassButton
            onClick={handleSaveCareer}
            disabled={saving}
            className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
          >
            {saving ? "Saving..." : "Save Preferences"}
          </GlassButton>
        </div>
      )}
    </div>
  );
}
