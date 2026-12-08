# Identity & Access Review Automation

A Python tool that runs a **user access review**: it compares an HR roster against Active Directory accounts, flags the access risks auditors look for, maps each finding to **NIST SP 800-53** and **ISO/IEC 27001:2022** controls, and exports a findings register in CSV and formatted Excel.

Many organizations still run access reviews by hand, matching spreadsheets row by row. This project automates that comparison so a reviewer can spend their time fixing the problems it finds.

## What it checks

| # | Check | Logic | Severity | NIST 800-53 | ISO 27001:2022 |
|---|-------|-------|----------|-------------|----------------|
| 1 | **Leavers with active accounts** | HR status is `terminated` but the AD account is still enabled | High | AC-2, PS-4 | 5.18 |
| 2 | **Orphaned accounts** | AD account whose employee ID isn't in the HR roster | High | AC-2 | 5.16 |
| 3 | **Dormant accounts** | Enabled account with no login in over 90 days | Medium | AC-2(3) | 5.18 |
| 4 | **Excess privilege** | Member of `Domain Admins` without an admin job title | High | AC-6, AC-6(5) | 8.2, 5.15 |

Any finding on a **Domain Admins** account is raised to **Critical**, because a compromised or forgotten admin account puts the whole domain at risk.

### Control references
- **AC-2 Account Management**: accounts are created, monitored and removed in a controlled way.
- **AC-2(3) Disable Accounts**: inactive accounts are disabled after a set period.
- **AC-6 / AC-6(5) Least Privilege / Privileged Accounts**: users get only the access their job needs, and privileged roles are restricted.
- **PS-4 Personnel Termination**: access is revoked when someone leaves.
- **ISO 5.15 / 5.16 / 5.18 / 8.2**: access control, identity management, access rights and privileged access rights.

## Sample output

Running against the included sample data finds 5 issues:

```
⚠️ LEAVERS WITH ACTIVE ACCOUNTS:
   Severity: High
   NIST 800-53: AC-2 Account Management, PS-4 Personnel Termination
   ISO 27001:2022: 5.18 Access rights
employee_id    full_name username termination_date
       E006 James Okafor  jokafor       2026-06-30
   Recommended action: Disable the account immediately and confirm the offboarding process with HR.

⚠️ ORPHANED ACCOUNTS (no matching employee in HR):
 username employee_id  enabled                 groups
tempadmin        E099     True IT Staff;Domain Admins
   ⬆️ Raised to Critical (member of Domain Admins): tempadmin
   Recommended action: Find an owner for the account; if none exists, disable and remove it.
...
Total findings: 5
Findings exported to findings.csv and findings.xlsx
```

![Findings register](screenshot.png)

The Excel register (`findings.xlsx`) has one row per finding. Each row includes an ID (F-001, F-002 and so on), a colour-coded severity, details, the recommended action, control references, and blank **Status / Owner** columns for tracking remediation. Rows are sorted by severity, the header row stays frozen, and every column has a filter.

## How to run

Requires Python 3.10+.

```bash
pip install -r requirements.txt
python review.py
```

### Input files
- `hr_roster.csv`: `employee_id, full_name, department, job_title, status, termination_date`
- `ad_accounts.csv`: `username, employee_id, enabled, last_logon, groups` (groups separated by `;`)

The employee ID is the join key between the two systems. To review your own data, export it in the same column format and replace the sample files.

> **Note:** Dormancy is calculated from today's date, so the dormant account results will change depending on when you run the script.

## Project structure

```
review.py         # the review: runs the checks, prints the report, exports findings
hr_roster.csv     # sample HR data (fictional)
ad_accounts.csv   # sample Active Directory export (fictional)
findings.csv      # output: plain findings register
findings.xlsx     # output: formatted findings register
```

## Possible extensions
- Pull accounts directly from AD with PowerShell (`Get-ADUser -Properties LastLogonDate, MemberOf`) instead of using a CSV export
- Move thresholds and admin job titles into a config file
- Add checks for shared or service accounts, password-never-expires, and segregation of duties conflicts (e.g. Finance Users + Finance Approvers)
- Add unit tests for each check

## Disclaimer
All names and data in this project are fictional and for demonstration only.

## Author
**Aaron Wilton**, IT student at York University
[LinkedIn](https://www.linkedin.com/in/aaron-wilton) · [GitHub](https://github.com/aaronwilton-1)
