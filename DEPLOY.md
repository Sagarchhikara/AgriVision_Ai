# Deploying AgriVision_Ai

Backend (FastAPI + PyTorch) runs on a **Render free web service** that Render builds from this repo's `Dockerfile` (`render.yaml` describes it). The frontend (Next.js) runs on **Vercel Hobby**. Both are free and need no card.

```
browser ──> Vercel (Next.js, frontend/) ──fetch──> Render (backend, Dockerfile)
                                                        └─> Gemini API (reports)
```

## Why this setup

Render's free instance has **512 MB of RAM and 0.1 CPU**, and sleeps after 15 minutes idle. The first measured image used about 490 MB, so the image is slimmed for it: CPU-only PyTorch, one worker and one thread, fewer malloc arenas, and a checkpoint stripped to the weights inside the image. The GitHub Actions smoke test runs the container with Render's limits (`--memory=512m --cpus=0.1`) and fails if it runs out of memory, so a green build means it fits.

| Host | Free tier for this backend (checked Dec 2026) | Verdict |
| --- | --- | --- |
| Render free | 512 MB RAM, 0.1 CPU, sleeps after 15 min, about 1 min to wake, no card mentioned | **Chosen** |
| Google Cloud Run | Free grant of 180,000 vCPU-s and 360,000 GiB-s a month, scales to zero; needs a billing account with a card | Fallback if a card is fine; same image |
| Azure Container Apps + Azure for Students | $100 credit, no card | Student sign-up did not go through |
| Koyeb free | 512 MB RAM, 0.1 vCPU, card required | No |
| Hugging Face Spaces | Docker Spaces on free CPU now need PRO ($9/month) | Paid |

**Model weights:** `outputs/checkpoints/best.pt` (49 MB) is already committed, so it is baked into the image. No separate model hosting is needed. If it ever grows past GitHub's 100 MB file limit, move it to a Hugging Face model repo and download it at startup.

**Class names:** the backend reads class order from `datasets/train` folder names. The image creates 28 empty folders from `deploy/class_names.txt`, so the dataset is not shipped. **Check this once on your machine** (a wrong list mislabels predictions silently):

```bash
cd ~/AgriVision_Ai
diff <(ls datasets/train | sort) <(sort deploy/class_names.txt) && echo "class names match"
```

## Environment variables (backend)

| Variable | Value | Notes |
| --- | --- | --- |
| `AGRIVISION_LLM_PROVIDER` | `gemini` | Set by `render.yaml`. `fake` works with no key |
| `GEMINI_API_KEY` | your key | Render asks for it when you create the Blueprint. **Never put it in git or the image** |
| `AGRIVISION_CORS_ORIGINS` | `["https://<your-app>.vercel.app"]` | JSON list; your Vercel URL, no trailing slash. Use `["http://localhost:3000"]` until Vercel is up |
| `AGRIVISION_DEVICE` | `cpu` | Already set in the image |
| `PORT` | set by Render | The image listens on `$PORT`, or 8000 if unset |

Frontend (Vercel): `NEXT_PUBLIC_API_BASE_URL=https://<your-service>.onrender.com` (no trailing slash). It is baked in at build time, so redeploy Vercel after changing it.

## Step 1: Merge and check the build

1. Merge this branch into `main`.
2. The **Backend image** workflow builds the image and runs the smoke test under Render's limits. Its log shows memory after startup and after one `/predict` with Grad-CAM.

## Step 2: Backend on Render

1. Sign up at render.com (GitHub sign-in works) and allow Render to read the `AgriVision_Ai` repo.
2. **New** → **Blueprint** → pick `AgriVision_Ai`. Render reads `render.yaml` and shows one free web service, `agrivision-api`, in Singapore.
3. Fill in `GEMINI_API_KEY` and `AGRIVISION_CORS_ORIGINS` (`["http://localhost:3000"]` for now), then **Apply**.
4. The first build takes several minutes (PyTorch is large). When it's live, open `https://<your-service>.onrender.com/health` and expect `"model_loaded": true`. After 15 idle minutes the service sleeps, and the next visit takes about a minute.

## Step 3: Frontend on Vercel

1. Sign in at vercel.com with GitHub → **Add New** → **Project** → import `AgriVision_Ai`.
2. **Root Directory:** `frontend`. Framework is detected as Next.js. Node 22 or newer (from `package.json` engines).
3. Environment variable: `NEXT_PUBLIC_API_BASE_URL` = `https://<your-service>.onrender.com`.
4. Deploy and copy the production URL, for example `https://agrivision-ai.vercel.app`.

## Step 4: Allow the frontend in CORS

In Render: `agrivision-api` → **Environment** → set `AGRIVISION_CORS_ORIGINS` to `["https://agrivision-ai.vercel.app"]` (your Vercel URL) → **Save, rebuild, and deploy**.

Then open the Vercel URL and check a leaf photo end to end (prediction, heatmap, report).

## Updating

Push to `main`. Render rebuilds and redeploys the backend when a file the image uses changes, and Vercel redeploys the frontend by itself.

## Known limits

- **Slow on free:** 0.1 CPU makes each prediction with Grad-CAM take several seconds, and waking from sleep takes about a minute. Open the site a minute before a demo.
- **Feedback is not kept:** `/feedback` writes to the container's disk, which Render wipes on every restart, deploy or sleep. Move it to a database before relying on it.
- **Rate limits:** each visitor gets 10 checks a minute on `/predict` and `/report` and 20 on `/feedback`, then a 429 with `Retry-After`. Visitors are told apart by `CF-Connecting-IP`, `True-Client-IP` or `X-Forwarded-For` (set `AGRIVISION_RATE_LIMIT_IP_HEADERS` to change). These headers can be faked by anyone calling the API directly, so the real guard on Gemini cost is a global cap of `AGRIVISION_LLM_MAX_CALLS_PER_HOUR` (default 60) uncached Gemini calls an hour. Reports are cached for 24 hours by disease, confidence band and language, so repeats never reach Gemini. Keep a spending cap on the Gemini key as well.
- **Field accuracy is 56.9%** on real field photos (see `HANDOVER.md`), so present it as a demo, not farmer advice.
- **Other hosts:** the same image runs on Google Cloud Run or any container host. The workflow also publishes it to `ghcr.io/sagarchhikara/agrivision-backend` on each push to `main`, tagged `:latest` and with the 7-character commit.
