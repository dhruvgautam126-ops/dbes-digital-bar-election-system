# DBES Architecture & Entity-Relationship Diagrams

## 1. Four-Application Platform Architecture

```mermaid
flowchart LR
    subgraph Apps["Four Independent Integrated Applications"]
        V["DBES Voter\nFlutter (Android/iOS/Web :3004)"]
        P["DBES Public\nNext.js (Responsive :3001)"]
        S["DBES Scrutiny\nNext.js (Restricted :3002)"]
        A["DBES Audit & Admin\nNext.js (Restricted :3003)"]
    end

    subgraph API["FastAPI Backend (:8000 /api/v1)"]
        SEC["Security Headers + Rate Limit\n+ Live-Voting Route Blocker"]
        AUTH["Argon2id + JWT + Stateful Sessions\n+ TOTP MFA + Login Throttle"]
        RBAC["RBAC + Strict GBA/BCUP\nJurisdiction Isolation Guard"]
        DOM["17 Domain Routers\n(Advocates, Scrutiny, Elections,\nComplaints, Appeals, Results, Public)"]
        AUD["Append-Only SHA-256\nAudit Hash Chain"]
    end

    DB[("PostgreSQL 17 (:55432)\n29 Tables + Append-Only Trigger")]

    V & S & A -->|Bearer JWT| SEC --> AUTH --> RBAC --> DOM
    P -->|Unauthenticated Privacy-Filtered| SEC --> DOM
    DOM --> AUD --> DB
    DOM --> DB
```

## 2. Database Entity-Relationship Diagram

```mermaid
erDiagram
    JURISDICTIONS ||--o{ ELECTIONS : "governs"
    JURISDICTIONS ||--o{ ELECTION_RULESETS : "configures"
    JURISDICTIONS ||--o{ USER_ROLE_ASSIGNMENTS : "scopes"
    JURISDICTIONS ||--o{ ADVOCATES : "enrolls"

    USERS ||--o{ USER_ROLE_ASSIGNMENTS : "holds"
    ROLES ||--o{ USER_ROLE_ASSIGNMENTS : "defines"
    USERS ||--o{ USER_SESSIONS : "sessions"
    USERS ||--o| ADVOCATES : "profile"
    ADVOCATES ||--o{ ADVOCATE_DOCUMENTS : "demo_docs"

    ELECTIONS ||--o{ ELECTORAL_ROLL_ENTRIES : "roll"
    ELECTIONS ||--o{ CANDIDATES : "candidates"
    ELECTIONS ||--o{ NOMINATIONS : "nominations"
    ELECTIONS ||--o{ OBJECTIONS : "objections"
    ELECTIONS ||--o{ APPEALS : "appeals"
    ELECTIONS ||--o{ COMPLAINTS : "complaints"
    ELECTIONS ||--o{ TALLY_RUNS : "demo_runs"
    TALLY_RUNS ||--o{ CERTIFIED_RESULTS : "certifies_demo"
```
