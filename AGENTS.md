# AGENTS.md: resume

## Repository Purpose

Personal CV/resume portfolio site — pure static HTML. Deployed to https://mareox.github.io/resume/

## Architecture

- **Single `index.html`** with embedded CSS and vanilla JS — no build tools, no frameworks
- **Single source of truth:** `resume.json` holds the public resume facts. `generate_pdf.py` renders it to `static/Mario_Sanchez_Resume.pdf` and `Mario-Sanchez-resume.pdf`.
- **Deployment:** GitHub Actions checks `index.html` against `resume.json`, rebuilds both PDFs from `resume.json`, and uploads the repo root (with the fresh PDFs) to GitHub Pages

## Editing Content

**Resume facts:** edit `resume.json` first, then mirror the change into `index.html` by hand. CI then verifies the two agree and rebuilds the PDFs:
- `scripts/check_experience_sync.py` (stdlib only) compares each Experience timeline item in `index.html` with `resume.json` `work[]`, in order: role count, position, company (the HTML may append `, <detail>`), date range (`startDate to endDate`), and location (the HTML value must be a prefix of the JSON value). Highlights are not compared, because the site uses shorter bullets. Run it locally with `python3 scripts/check_experience_sync.py`.
- The PDFs are rebuilt from `resume.json` on every pull request and push to `main`, and the deployed site always serves the freshly built PDFs. You may still regenerate and commit them locally, but CI does not depend on the committed copies.
- Sections outside Experience (summary, projects, skills, certifications) are not checked yet, so keep them in sync by hand.

The page itself lives in `index.html`. Sections in scroll order:
1. Hero — `// hello, world`, punchy title, value prop, resume download CTA
2. About — professional summary with metric cards
3. AI as a Daily Driver — three pillars (workflows, security research, diagnostic tools)
4. Projects — card grid (Homelab, DNS Automation, SCM Converter, Troubleshooting Tools)
5. Experience — timeline of PANW career progression
6. Skills — grouped tag chips (Security, Cloud, Automation, AI/ML, Infrastructure)
7. Certifications & Education
8. Footer — social links, resume download, personality line

**Theme:** Dark/light mode with CSS custom properties. Toggle in nav. Preference persisted in localStorage. System `prefers-color-scheme` detected on first visit. No-flash script in `<head>` sets `data-theme` before render.

## Local Preview

Open `index.html` directly in a browser — no server needed.

## Deployment

`.github/workflows/deploy.yml` runs on every pull request and push to `main`. The `build` job runs the experience check, installs WeasyPrint and its system packages (Pango, HarfBuzz, `fonts-texgyre`), and runs `generate_pdf.py`. The built PDFs are attached to each run as the `resume-pdfs` artifact. On `main` only, the `deploy` job publishes the repo root with those fresh PDFs. Generated `output/` files are never committed or deployed.

## Related

- **Homelab Journal:** `~/GIT/homelab-journal/` — linked from hero, about, projects, and footer
- **Public resume source:** `resume.json` is the single source of truth. Edit it first, mirror into `index.html`, and let CI verify and rebuild the PDFs. For a local preview, render with `uv run --with weasyprint python generate_pdf.py` (macOS: set `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib`); this updates both public PDF paths. CareerOS remains read-only evidence.
- **Assistant corpus (manual step):** the resume chatbot corpus lives in the private `homelab-infra` repo. `../homelab-infra/atlas/resume-bot/scripts/build_corpus.py` extracts six public sections from `index.html`; rebuild and deploy its `data/corpus.json` by hand whenever those sections change. This repo's CI cannot reach that repo, so it does not do this for you.
