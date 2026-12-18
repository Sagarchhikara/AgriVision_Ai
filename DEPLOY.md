# Deploying AgriVision_Ai

Backend (FastAPI + PyTorch) runs as a container on **Azure Container Apps**, paid for by **Azure for Students** (US$100 credit, no credit card). The frontend (Next.js) runs on **Vercel Hobby** (free). The container image is built by GitHub Actions and stored in **GitHub Container Registry** (free for public images).

```
browser ──> Vercel (Next.js, frontend/) ──fetch──> Azure Container Apps (backend image from ghcr.io)
                                                          └─> Gemini API (reports)
```

## Why this setup

Measured in the GitHub Actions smoke test (Dec 18, 2026): the container uses about **490 MB of RAM** after loading the model and serving one `/predict` with Grad-CAM, and that request took about 220 ms on a GitHub runner CPU. That rules out the 512 MB free tiers (no headroom, and 0.1 CPU would make each request several times slower), but fits comfortably in 1 GiB.

| Host | Free tier for this backend (checked Dec 2026) | Verdict |
| --- | --- | --- |
| Azure Container Apps + Azure for Students | $100 credit, no card; monthly free grant of 180,000 vCPU-s, 360,000 GiB-s, 2M requests; 0.5 vCPU with 1 GiB per container; scales to zero | **Chosen** |
| Google Cloud Run | Same free grant size, scales to zero, but needs a billing account with a card | Good fallback, same image |
| Render free | 512 MB RAM, 0.1 CPU, sleeps after 15 min | Too small, likely out of memory |
| Railway free | 0.5 GB RAM per service, $5/month credit | Too small |
| Koyeb free | 512 MB RAM, 0.1 vCPU | Too small |
| Hugging Face Spaces | Docker Spaces on free CPU now need a PRO subscription for new Spaces | Paid |

At 0.5 vCPU and 1 GiB, the free grant covers about 100 active hours a month. Because the app scales to zero when idle, a portfolio demo stays inside it; anything beyond comes out of the student credit.

**Model weights:** `outputs/checkpoints/best.pt` (49 MB) is already committed, so it is baked into the image. No separate model hosting is needed. If it ever grows past GitHub's 100 MB file limit, move it to a Hugging Face model repo and download it at startup.

**Class names:** the backend reads class order from `datasets/train` folder names. The image creates 28 empty folders from `deploy/class_names.txt`, so the dataset is not shipped. **Check this once on your machine** (a wrong list mislabels predictions silently):

```bash
cd ~/AgriVision_Ai
diff <(ls datasets/train | sort) <(sort deploy/class_names.txt) && echo "class names match"
```

## Environment variables (backend)

| Variable | Value | Notes |
| --- | --- | --- |
| `AGRIVISION_LLM_PROVIDER` | `gemini` | `fake` works with no key |
| `GEMINI_API_KEY` | your key | **Store as a secret**, never in git or the image |
| `AGRIVISION_CORS_ORIGINS` | `["https://<your-app>.vercel.app"]` | JSON list; your Vercel URL, no trailing slash |
| `AGRIVISION_DEVICE` | `cpu` | Already set in the image |
| `AGRIVISION_LOG_LEVEL` | `INFO` | Optional |

Frontend (Vercel): `NEXT_PUBLIC_API_BASE_URL=https://<backend-fqdn>` (no trailing slash). It is baked in at build time, so redeploy Vercel after changing it.

## Step 1: Build the image (GitHub Actions)

1. Merge this branch into `main` (or run the **Backend image** workflow by hand from the Actions tab).
2. Wait for the workflow to go green. The smoke test log shows `/health`, one prediction and the container's memory use.
3. Make the image public so Azure can pull it without a password: GitHub profile → **Packages** → `agrivision-backend` → **Package settings** → **Change visibility** → **Public**.

## Step 2: Backend on Azure Container Apps

1. Activate **Azure for Students** with your college email at azure.microsoft.com/free/students (no card).
2. Install the Azure CLI, then run (bash; on Windows PowerShell replace `\` with a backtick):

```bash
az login
az extension add --name containerapp --upgrade
az provider register --namespace Microsoft.App
az provider register --namespace Microsoft.OperationalInsights

az group create --name agrivision-rg --location centralindia
az containerapp env create --name agrivision-env --resource-group agrivision-rg --location centralindia

az containerapp create \
  --name agrivision-api \
  --resource-group agrivision-rg \
  --environment agrivision-env \
  --image ghcr.io/sagarchhikara/agrivision-backend:latest \
  --target-port 8000 --ingress external \
  --cpu 0.5 --memory 1.0Gi \
  --min-replicas 0 --max-replicas 1 \
  --secrets gemini-key=PASTE_YOUR_GEMINI_KEY \
  --env-vars AGRIVISION_LLM_PROVIDER=gemini GEMINI_API_KEY=secretref:gemini-key \
             'AGRIVISION_CORS_ORIGINS=["http://localhost:3000"]'

az containerapp show --name agrivision-api --resource-group agrivision-rg \
  --query properties.configuration.ingress.fqdn -o tsv
```

If your student subscription refuses `centralindia`, use `southeastasia` in both commands.

3. Open `https://<fqdn>/health`. Expect `"model_loaded": true`. The first request after the app has been idle takes up to a minute while the container starts.

Logs: `az containerapp logs show --name agrivision-api --resource-group agrivision-rg --follow`

## Step 3: Frontend on Vercel

1. Sign in at vercel.com with GitHub → **Add New** → **Project** → import `AgriVision_Ai`.
2. **Root Directory:** `frontend`. Framework is detected as Next.js. Node 22 or newer (from `package.json` engines).
3. Environment variable: `NEXT_PUBLIC_API_BASE_URL` = `https://<fqdn from step 2>`.
4. Deploy and copy the production URL, for example `https://agrivision-ai.vercel.app`.

## Step 4: Allow the frontend in CORS

```bash
az containerapp update --name agrivision-api --resource-group agrivision-rg \
  --set-env-vars 'AGRIVISION_CORS_ORIGINS=["https://agrivision-ai.vercel.app"]'
```

Then open the Vercel URL and check a leaf photo end to end (prediction, heatmap, report).

## Updating

Push to `main`: the workflow publishes `:latest` and a tag with the first 7 characters of the commit (for example `:df0f4ba`). Roll out by the commit tag, because Azure doesn't make a new revision when the image string stays `:latest`. The tag is the commit shown on the workflow run, or listed under the `agrivision-backend` package on GitHub.

```bash
az containerapp update --name agrivision-api --resource-group agrivision-rg \
  --image ghcr.io/sagarchhikara/agrivision-backend:<7-char-commit>
```

Vercel redeploys the frontend on every push by itself.

## Known limits

- **Cold start:** with `--min-replicas 0` the first visitor after idle waits up to a minute. Set `--min-replicas 1` before a demo or interview (uses credit while running).
- **Feedback is not kept:** `/feedback` writes to the container's disk, which is wiped on restart. Mount an Azure Files share at `/app/outputs/feedback` or move to a database before relying on it.
- **No rate limiting** on `/predict`, `/report` or `/feedback`. Gemini usage is the main cost risk; keep a budget alert on the Azure subscription and a quota on the Gemini key.
- **Field accuracy is 56.9%** on real field photos (see `HANDOVER.md`), so present it as a demo, not farmer advice.
