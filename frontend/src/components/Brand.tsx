import Image from "next/image";

export default function Brand({ compact = false }: { compact?: boolean }) {
  return <span style={{ display: "inline-flex", alignItems: "center", gap: compact ? 7 : 10, fontSize: compact ? 17 : 23, fontWeight: 750, letterSpacing: "-0.9px", whiteSpace: "nowrap" }}><Image src="/brand/careeros-mark.png" alt="" width={compact ? 28 : 36} height={compact ? 28 : 36} unoptimized /><span>Career<span style={{ color: "#a5b4fc" }}>OS</span></span></span>;
}
