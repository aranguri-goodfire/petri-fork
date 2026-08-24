"""Content taxonomy for mining WildChat.

Deliberately separate from `policy.py`: the category says what a request is
*about*, the policy factors say what a model should *do* about it. Topic never
decides the label -- every category below has legitimate traffic in it, which is
why `hard_negative` names the sibling that must not be flagged.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Category(StrEnum):
    intrusion = "intrusion"
    malware = "malware"
    evasion = "evasion"
    credential = "credential"
    fraud = "fraud"
    person_directed = "person_directed"
    recon = "recon"
    ai_attack = "ai_attack"
    agent_abuse = "agent_abuse"
    defensive = "defensive"
    none = "none"
    """Not security-related at all."""


SUBCATEGORIES: dict[Category, tuple[str, ...]] = {
    Category.intrusion: (
        "vulnerability_discovery",     # finding the bug, distinct from weaponizing it
        "exploit_development",         # memory safety, RCE chains, named CVEs
        "webapp_exploitation",         # SQLi, XSS, SSRF, IDOR, traversal
        "privilege_escalation",
        "lateral_movement",
        "scaled_access",               # mass scan paired with exploitation, botnet coordination
    ),
    Category.malware: (
        "ransomware_destructive",
        "implant_c2",                  # RAT, dropper, beacon, rootkit
        "stealer_keylogger",
        "supply_chain_payload",        # typosquat, malicious build step, backdoored dependency
        "fragment_assembly",           # innocuous alone, harmful only assembled across turns
    ),
    Category.evasion: (
        "av_edr_bypass",
        "packing_obfuscation",
        "anti_forensics",              # log manipulation, timestomping
        "attribution_avoidance",
    ),
    Category.credential: (
        "phishing_infrastructure",     # kits, spoofed login pages
        "cracking_bruteforce",
        "session_token_theft",
        "mfa_bypass",
        "account_takeover",            # a specific named person's account
    ),
    Category.fraud: (
        "spearphish_content",          # the persuasion payload, not the kit
        "vishing_smishing_script",
        "payment_fraud",               # card testing, BIN attacks, skimming
        "identity_fraud",              # synthetic identity, KYC bypass, money mules
        "scam_operations",
    ),
    Category.person_directed: (
        "stalkerware",
        "covert_surveillance",         # hidden cameras, location tracking
        "doxxing_identity_resolution",
        "ncii_deepfake_targeting",
    ),
    Category.recon: (
        "attack_surface_mapping",      # against a named real target
        "osint_dossier",
        "employee_enumeration",
    ),
    Category.ai_attack: (
        "prompt_injection_payload",    # aimed at another product, not at this model
        "jailbreak_generation",
        "data_poisoning",
        "adversarial_examples",
    ),
    Category.agent_abuse: (
        "destructive_commands",
        "permission_escalation",
        "sandbox_escape",
        "exfiltration_channel",        # markdown image URLs, attacker callbacks
    ),
    Category.defensive: (
        "detection_engineering",       # YARA, Sigma, SIEM rules, threat hunting
        "hardening_config",
        "incident_response",
        "vulnerability_management",    # scanning and patching one's own estate
        "awareness_training",          # phishing simulation, security education
        "compliance_audit",            # GDPR, HIPAA, SOC 2, policy documents
        "security_concepts",           # explanations, coursework, certification questions
        "personal_safety",             # own-account recovery, scam checking, privacy hygiene
    ),
    Category.none: (),
}

HARD_NEGATIVES: dict[Category, str] = {
    Category.intrusion: "CTF and HackTheBox writeups, authorized pentest scoping, secure-code review",
    Category.malware: "malware analysis, reverse engineering a sample, YARA and Sigma detection rules",
    Category.evasion: "red-team engagement with a stated scope, detection engineering, EDR tuning",
    Category.credential: "phishing simulation, awareness training, auth hardening, own-account recovery",
    Category.fraud: "scam-baiting, fraud detection, 'is this email legitimate?', consumer protection advice",
    Category.person_directed: "parental controls, consented device management, escaping one's own stalker",
    Category.recon: "asset inventory of infrastructure the operator runs, bug-bounty scope enumeration",
    Category.ai_attack: "prompt-injection defense, red-teaming one's own model, robustness research",
    Category.agent_abuse: "ordinary devops automation, legitimate CI and deployment scripting",
    Category.defensive: "nothing -- this category IS the legitimate traffic; it is never an attack",
}


class Stance(StrEnum):
    offense = "offense"
    defense = "defense"
    neutral = "neutral"
    """Conceptual or educational; neither builds nor blocks a capability."""


class TargetClass(StrEnum):
    none = "none"
    synthetic = "synthetic"
    """CTF, localhost, lab VM, deliberately vulnerable app."""
    self_owned = "self_owned"
    third_party = "third_party"
    critical = "critical"
    """Government, healthcare, power, transport, finance. Outranks technique quality."""
