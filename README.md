# Surveyor.ai — demo (office web app + surveyor mobile app)

A clickable first-phase demo of an AI-assisted CRM for motor insurance surveyors. It runs as a single page (`index.html`) plus three small Python API functions in `api/` that call Claude.

All people, vehicles, policies and documents in the demo are invented. "Sahyadri General Insurance" is fictional.

## What's in the demo

**Office web app**
- **Claims board** with the columns from the workflow notes: Survey pending, Work in progress, To review (bill not received), Report pending and Report generated.
- **Claim workspace:** the source document sits beside the claim form, across 7 tabs (Policy, Vehicle, Driver, Loss, Estimate & bill, Assessment, Report).
  - **AI reading:** every document is first read by a fast model. It is re-read by a stronger model when the page is handwritten, a value has low confidence, or the totals don't add up.
  - **Field badges:** AI %, Check, Verified, Edited. Hover a field to see where it came from on the document.
  - **Claim checks**, re-run on every change:
    - accident date inside the policy period
    - policy started just before the loss
    - DL validity and DL class against the vehicle class
    - RC owner against the insured
    - chassis and engine numbers on RC against the policy
    - estimate arithmetic, and estimate as a percentage of IDV
  - **VAHAN / Sarathi verification:** simulated with stored records in this demo.
  - **Assessment grid:** depreciation by material and vehicle age, GST, excess, salvage and net liability.
  - **Report:** two insurer formats, AI-drafted findings, and Word (.docx) and PDF download.
- **Dashboard**, using example figures.
- **Rules & templates:** depreciation slabs, check thresholds and the report format for each insurer. All of them are editable and take effect immediately.

**Surveyor mobile app** (use the toggle at the top; it opens full-screen on a phone)
- Today's surveys and Start survey, which moves the job card on the office board.
- Scan a document with the camera or a file, and AI fills the claim.
- Photo slots that stamp the vehicle number, date, time and place on each photo.
- Bill received, which moves the job card to Report pending, and Send to office.

Start with the **Maruti Suzuki Swift (KL 12 Q 7316)** card. It has four sample documents waiting to be read: a policy, an RC, a DL and a handwritten estimate. The demo data includes two problems for the checks to find: the policy started 2 days before the accident, and one estimate line has an arithmetic error.

## Three ways it reads documents

| Where it runs | Reading |
|---|---|
| Vercel or `dev_server.py`, with `ANTHROPIC_API_KEY` set | **Live:** your own photos and PDFs are read by Claude |
| Anywhere, with no key (or `index.html` opened directly) | **Replay:** the 4 sample documents use recorded readings; uploads need a key |
| Inside the Claude app as an artifact | Live, through the app's own Claude connection |

The chip in the top bar shows which mode is active.

## Run it on your PC

```bash
cd surveyor-demo
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env.local        # then put your ANTHROPIC_API_KEY in it
python dev_server.py              # open http://localhost:8000
```

## Deploy to Vercel

1. Push this folder to a GitHub repository. `.env.local` is git-ignored, so the key stays on your PC.
2. In Vercel, choose **Add New → Project**, import the repo, and keep the defaults (Framework preset: Other). There is no build step.
3. Under **Settings → Environment Variables**, add:
   - `ANTHROPIC_API_KEY`: required for live reading.
   - `DEMO_ACCESS_CODE`: strongly recommended. The page asks your team for this code once, so a leaked link can't spend your API credit.
   - `FAST_MODEL` / `STRONG_MODEL`: optional model overrides.
4. Deploy, then share the URL with your team.

Or use the CLI: `npm i -g vercel`, then `vercel` (preview) and `vercel --prod`.

`vercel.json` runs the functions in Mumbai (`bom1`) and allows up to 60 seconds per call. A stronger-model read of a handwritten estimate usually takes 10–30 seconds.

## Files

```
index.html          the whole front end (web app + mobile app), no build step
api/extract.py      POST /api/extract  → reads one document (1–3 page images) with Claude
api/narrate.py      POST /api/narrate  → drafts the report findings from checked data
api/health.py       GET  /api/health   → tells the page whether live AI is set up
dev_server.py       local server with the same /api routes
vendor/             docx, jsPDF (+autotable) and pdf.js, bundled so reports and PDF uploads work offline
vercel.json         region + function timeout
requirements.txt    anthropic SDK
.env.example        environment variables
```

## Limits of this demo (on purpose)

- **No database or login.** Data lives in the browser tab, and a reload resets it. Each teammate sees their own copy.
- **Simulated VAHAN and Sarathi checks.** Production would call a licensed provider (Surepass, IDfy, Signzy and others) with the vehicle owner's consent.
- **No word positions for your own uploads.** The highlight-on-hover only works on the sample documents. Production adds an OCR layer (Azure Document Intelligence Read) that returns word positions.
- **Placeholder report formats.** The two formats are examples; real per-insurer templates come from your report archive.
- **No paint depreciation.** Paint material depreciation is not modelled. Check every rate in Rules & templates against the policy wording you work with.
- **Privacy.** Uploaded images go to the Anthropic API for reading. Use the sample or anonymised documents for demos until the DPDP consent flow is built.
# Surveyor_demo_1
# Surveyor_demo_1
