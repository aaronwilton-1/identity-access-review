import pandas as pd

hr = pd.read_csv("hr_roster.csv")
ad = pd.read_csv("ad_accounts.csv")

today = pd.Timestamp.today().normalize()

# Look up an employee's full name by ID (orphaned accounts won't have one)
names = dict(zip(hr["employee_id"], hr["full_name"]))

all_findings = []  # every finding gets collected here for the export

SEVERITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def report(check, title, findings, columns, severity, detail, nist, iso, action):
    """Print one section of the findings report and save its rows for export."""
    print(f"\n⚠️ {title}")
    print(f"   Severity: {severity}")
    print(f"   NIST 800-53: {nist}")
    print(f"   ISO 27001:2022: {iso}")
    if findings.empty:
        print("   ✅ None found")
        return 0

    print(findings[columns].to_string(index=False))

    # Make the Domain Admins bump visible in the terminal too, so it matches the Excel register
    raised = findings[findings["groups"].astype(str).str.contains("Domain Admins", na=False)]
    if not raised.empty and severity != "Critical":
        print(f"   ⬆️ Raised to Critical (member of Domain Admins): {', '.join(raised['username'])}")

    print(f"   Recommended action: {action}")

    for _, row in findings.iterrows():
        # Any finding on a Domain Admin account is bumped up to Critical
        sev = severity
        if "Domain Admins" in str(row.get("groups", "")) and severity != "Critical":
            sev = "Critical"
        all_findings.append({
            "Severity": sev,
            "Finding": check,
            "Username": row["username"],
            "Employee ID": row["employee_id"],
            "Name": names.get(row["employee_id"], "Unknown (no HR record)"),
            "Details": detail(row),
            "Recommended Action": action,
            "NIST 800-53": nist,
            "ISO 27001:2022": iso,
            "Status": "Open",
            "Owner": "",
            "Review Date": today.date(),
        })
    return len(findings)


print("=" * 60)
print("IDENTITY & ACCESS REVIEW - FINDINGS REPORT")
print(f"Review date: {today.date()}")
print(f"Accounts reviewed: {len(ad)} | Employees in HR roster: {len(hr)}")
print("=" * 60)

total = 0

# Check 1: leavers
terminated = hr[hr["status"] == "terminated"]
leaver_accounts = terminated.merge(ad, on="employee_id")
flagged_leavers = leaver_accounts[leaver_accounts["enabled"] == True]
total += report(
    "Leaver with active account",
    "LEAVERS WITH ACTIVE ACCOUNTS:",
    flagged_leavers,
    ["employee_id", "full_name", "username", "termination_date"],
    severity="High",
    detail=lambda r: f"Terminated {r['termination_date']}; account still enabled",
    nist="AC-2 Account Management, PS-4 Personnel Termination",
    iso="5.18 Access rights",
    action="Disable the account immediately and confirm the offboarding process with HR.",
)

# Check 2: orphaned accounts
orphans = ad[~ad["employee_id"].isin(hr["employee_id"])]
total += report(
    "Orphaned account",
    "ORPHANED ACCOUNTS (no matching employee in HR):",
    orphans,
    ["username", "employee_id", "enabled", "groups"],
    severity="High",
    detail=lambda r: f"No HR record for {r['employee_id']}; groups: {r['groups']}",
    nist="AC-2 Account Management",
    iso="5.16 Identity management",
    action="Find an owner for the account; if none exists, disable and remove it.",
)

# Check 3: dormant accounts
DORMANT_DAYS = 90
ad["last_logon"] = pd.to_datetime(ad["last_logon"])
ad["days_inactive"] = (today - ad["last_logon"]).dt.days
dormant = ad[(ad["enabled"] == True) & (ad["days_inactive"] > DORMANT_DAYS)]
total += report(
    "Dormant account",
    f"DORMANT ACCOUNTS (enabled, no login in {DORMANT_DAYS}+ days):",
    dormant,
    ["username", "last_logon", "days_inactive"],
    severity="Medium",
    detail=lambda r: f"Last logon {r['last_logon'].date()} ({r['days_inactive']} days inactive)",
    nist="AC-2(3) Disable Accounts",
    iso="5.18 Access rights",
    action="Confirm with the user's manager whether access is still needed; disable if not.",
)

# Check 4: excess privilege
ADMIN_TITLES = ["Systems Administrator"]
accounts_with_jobs = ad.merge(hr, on="employee_id")
admins = accounts_with_jobs[accounts_with_jobs["groups"].str.contains("Domain Admins", na=False)]
excess = admins[~admins["job_title"].isin(ADMIN_TITLES)]
total += report(
    "Excess privilege",
    "EXCESS PRIVILEGE (Domain Admin without an admin job):",
    excess,
    ["username", "full_name", "job_title", "groups"],
    severity="High",
    detail=lambda r: f"{r['job_title']} is a member of Domain Admins",
    nist="AC-6 Least Privilege, AC-6(5) Privileged Accounts",
    iso="8.2 Privileged access rights, 5.15 Access control",
    action="Remove Domain Admins membership; grant only the rights the job requires.",
)

print("\n" + "=" * 60)
print(f"Total findings: {total}")

# ---------- Export ----------
# Sort worst first, then give each finding an ID like F-001
findings_df = pd.DataFrame(all_findings)
if not findings_df.empty:
    findings_df["_order"] = findings_df["Severity"].map(SEVERITY_ORDER)
    findings_df = findings_df.sort_values(["_order", "Finding"]).drop(columns="_order")
    findings_df.insert(0, "ID", [f"F-{i:03d}" for i in range(1, len(findings_df) + 1)])

# Plain CSV (works anywhere)
findings_df.to_csv("findings.csv", index=False)

# Formatted Excel version (easier to read)
from openpyxl.styles import Alignment, Font, PatternFill

SEVERITY_COLOURS = {"Critical": "C00000", "High": "F4B084", "Medium": "FFE699", "Low": "C6E0B4"}
COLUMN_WIDTHS = {"ID": 8, "Severity": 10, "Finding": 26, "Username": 12, "Employee ID": 12,
                 "Name": 24, "Details": 42, "Recommended Action": 50, "NIST 800-53": 34,
                 "ISO 27001:2022": 30, "Status": 9, "Owner": 14, "Review Date": 12}

with pd.ExcelWriter("findings.xlsx", engine="openpyxl") as writer:
    findings_df.to_excel(writer, sheet_name="Findings", index=False)
    sheet = writer.sheets["Findings"]

    # Header row: dark blue with white bold text
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    # Column widths, text wrapping, and severity colours
    for col_num, col_name in enumerate(findings_df.columns, start=1):
        letter = sheet.cell(row=1, column=col_num).column_letter
        sheet.column_dimensions[letter].width = COLUMN_WIDTHS.get(col_name, 15)
    sev_col = list(findings_df.columns).index("Severity") + 1
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        sev_cell = row[sev_col - 1]
        colour = SEVERITY_COLOURS.get(sev_cell.value)
        if colour:
            sev_cell.fill = PatternFill("solid", fgColor=colour)
            sev_cell.font = Font(bold=True, color="FFFFFF" if sev_cell.value == "Critical" else "000000")

    sheet.freeze_panes = "A2"           # header stays visible when scrolling
    sheet.auto_filter.ref = sheet.dimensions  # filter dropdowns on every column

print("Findings exported to findings.csv and findings.xlsx")
print("=" * 60)
