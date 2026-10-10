"use client";

import Link from "next/link";
import { ArrowUpRight, ArrowRight } from "lucide-react";
import { useAuth } from "@/lib/auth";
import styles from "@/app/landing.module.css";

export default function LandingActions({ variant }: { variant: "nav" | "hero" }) {
  const { user } = useAuth();
  const destination = user ? "/career-home" : "/login";
  if (variant === "nav") return <div className={styles.navActions}>{!user && <Link href="/login" className={styles.signIn}>Sign in</Link>}<Link href={destination} className={styles.navButton}>{user ? "My workspace" : "Get started"}<ArrowUpRight size={16} /></Link></div>;
  return <div className={styles.heroActions}><Link href={destination} className={styles.primaryButton}>{user ? "Open my workspace" : "Start your next chapter"}<ArrowUpRight size={19} /></Link><a href="#how-it-works" className={styles.secondaryButton}>See how it works<ArrowRight size={17} /></a></div>;
}
