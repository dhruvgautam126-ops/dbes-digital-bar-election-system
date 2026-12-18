# DBES Government Hosting & Deployment Architecture

> [!IMPORTANT]
> **INFRASTRUCTURE ARCHITECTURE PROPOSAL ONLY — NO HOSTING APPROVAL CLAIMED**
> This document specifies an architectural blueprint designed to be compatible with **NIC infrastructure**, **MeghRaj (GI Cloud)**, or other duly authorized **MeitY-empanelled Cloud Service Providers (CSPs)**. DBES has **not** been deployed to, approved by, or integrated with any government network or credential system.

## 1. Target Network Segmentation Blueprint

```mermaid
flowchart TB
    Internet["Public Citizens & Advocates\n(TLS 1.3 HTTPS)"]
    VPN["Authorized Officers & Admins\n(Government VPN / Bastion / mTLS + MFA)"]

    subgraph DMZ["DMZ / Perimeter Zone"]
        WAF["WAF + DDoS Protection + Reverse Proxy\n(NIC / MeghRaj Edge)"]
        PUB_FE["DBES Public Portal\n(Stateless Next.js Containers)"]
    end

    subgraph AppZone["Restricted Application Zone (Private Subnets)"]
        SCR_FE["DBES Scrutiny Portal\n(VPN/Intranet Restricted)"]
        ADM_FE["DBES Admin & Audit Portal\n(VPN/Bastion + Strict MFA)"]
        API["DBES FastAPI Cluster\n(Jurisdiction-Scoped RBAC & Rate Limits)"]
        DOC["Encrypted Object Storage\n(S3-Compatible / SAN with SSE-KMS)"]
    end

    subgraph DataZone["Isolated Data & Audit Zone (No Public Ingress)"]
        PG_PRIMARY[("PostgreSQL Primary\nTDE + SSL/TLS + Row Audit Trigger")]
        PG_REPLICA[("PostgreSQL Standby Replica\nSynchronous/Async DR")]
        WORM[("Immutable Audit Archive\nWORM / Append-Only Backup Vault")]
        SIEM["Centralized SIEM / Log Collector\n(Security Events & Audit Chain Monitor)"]
    end

    Internet --> WAF --> PUB_FE & API
    VPN --> SCR_FE & ADM_FE --> API
    API --> DOC
    API --> PG_PRIMARY
    PG_PRIMARY --> PG_REPLICA
    PG_PRIMARY --> WORM
    API & WAF --> SIEM
```

## 2. Zone & Component Specifications

1. **Perimeter / DMZ**:
   - Web Application Firewall (WAF) enforcing OWASP Core Rule Set, TLS 1.3 termination, and rate limiting.
   - `DBES Public` runs in stateless containers with zero direct database credentials; it queries only `/api/v1/public/*`.
2. **Restricted Application Zone**:
   - `DBES Scrutiny` and `DBES Audit & Admin` exposed solely over authorized institutional VPN/private subnets with mandatory TOTP/hardware MFA.
   - FastAPI workers validate JWT signatures, stateful `user_sessions`, RBAC permissions, and jurisdiction isolation on every request.
3. **Isolated Data Zone**:
   - PostgreSQL 17+ with encrypted tablespaces/volumes, client-certificate/SCRAM-SHA-256 DB authentication, and automated daily basebackups + continuous WAL archiving.
   - Separate append-only backup vault (`WORM` / immutable object lock) for `audit_events` exports and database snapshots.

## 3. Backup, Disaster Recovery & Observability

- **RPO / RTO Target (Proposal)**: RPO <= 15 minutes (WAL streaming), RTO <= 2 hours across primary/DR availability zones within India.
- **Backup Verification**: Periodic automated restore drills into an isolated staging schema + SHA-256 checksum verification logged in `backup_records`.
- **Monitoring & Logging**:
  - Health probes (`/api/v1/health`, `/api/v1/health/ready`) with DB connectivity verification.
  - Structured JSON logs shipped to centralized SIEM retaining synchronized NTP/IST timestamps per applicable CERT-In guidelines.
  - Automated alerts on `security_events` spikes and `audit_events` hash-chain integrity failures.

## 4. Pre-Deployment Institutional & Security Gateways

Before any live institutional pilot or deployment:
1. Formal written authorization from the competent Bar Council / Bar Association election authority.
2. Independent STQC / CERT-In empanelled **VAPT (Vulnerability Assessment & Penetration Testing)** and **Safe-to-Host** certification.
3. Legal verification of jurisdiction rulesets (`GBA` and `BCUP`).
4. Privacy impact assessment (DPDP alignment) and GIGW / WCAG 2.1 AA accessibility audit.
