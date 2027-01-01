# Private GitHub, Power BI Refresh & Optional Gateway Deployment Guide

**Author:** Thanniru Srinivas

## 1. Local Power BI Desktop Refresh & Saving PBIX

1. **Install MySQL Connector/NET** *(currently NOT detected on this PC!)*:
   - Open **MySQL Installer for Windows** (already installed at `C:\Program Files (x86)\MySQL\MySQL Installer for Windows`) → click **Add** → expand **MySQL Connectors → Connector/NET** → install the latest 8.x/9.x version matching your MySQL Server 8.0.
   - Restart **Power BI Desktop** after installation.
2. **Load & Refresh Data:**
   - Open `powerbi/BusinessInsights360.pbip` (or create it per `docs/visual-build.md`).
   - Go to **Home → Refresh**.
   - When prompted for MySQL credentials: select **Database** tab → enter username **`bi360_reader`** (never `root`!) and your local password → **Connect**.
   - For Excel files (`targets.xlsx`, `operating-expenses-table.xlsx`, `marketshare-v2022.xlsx`): confirm `pExcelFolder` points to your local folder and choose **Windows** or **Organizational / Anonymous** local file access as prompted.
3. **Save Locally:**
   - **File → Save** updates the `.pbip` project folder.
   - **File → Save as →** save a local `.pbix` backup (gitignored).

## 2. Private GitHub Repository Setup (No Raw Data or Secrets!)

1. First initialize Git locally and **review what would be staged**:
   ```powershell
   git init
   git status
   ```
   Verify that **NONE** of these appear in `git status`: `reference/`, `private-inputs/`, `local/`, `*.sql.gz`, `*.pbix`, `*.xlsx`, `.env`, `docs/profile-results.json`.
2. Create a **Private** repository on GitHub (e.g., `bi360-atliq-portfolio`).
3. Commit and push **only when you are ready** (do not push until you inspect `git diff --cached`):
   ```powershell
   git add .
   git status
   git commit -m "Initial independent rebuild: docs, profiler, MySQL 8, M, DAX, visual spec"
   git remote add origin https://github.com/<your-username>/bi360-atliq-portfolio.git
   git branch -M main
   git push -u origin main
   ```

## 3. Optional Power BI Service + Standard On-Premises Data Gateway

*(Requires an eligible Microsoft **work or school** account — personal Gmail/Outlook cannot sign in to Power BI Service.)*

1. **Publish from Desktop:** **Home → Publish** → select a private workspace (never use **Publish to web**!).
2. **Install On-Premises Data Gateway (Standard mode)** on the Windows machine hosting MySQL 8.0 and the Excel folder:
   - Sign in with the same work/school account.
   - Ensure **MySQL Connector/NET** is installed on the **gateway host machine**.
3. **Add Data Sources in Power BI Service (`Settings → Manage connections and gateways`):**
   - **MySQL Source:** Match server (`localhost:3306`) and database (`bi360`) **exactly** as parameterized in `pServer`/`pReportingDatabase`. Authenticate with `bi360_reader`.
   - **Folder / File Sources:** Match the **exact full Windows file path** of each Excel workbook in `pExcelFolder`. Grant the gateway service account (or configured Windows credential) **Read** access to that folder.
4. **Verify Refresh History:**
   - Map the semantic model's sources to the gateway connections → click **Refresh now** → check **Settings → Semantic models → Refresh history** for `Completed` status.
5. **Portfolio Sharing Rule:**
   - Never use **Publish to web** or put a private Power BI Service URL on your resume.
   - Share **sanitized screenshots** (no tenant IDs, usernames, emails, or server names), a short walkthrough GIF/video, and your clean GitHub repository link!
