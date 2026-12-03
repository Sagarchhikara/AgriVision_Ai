<div align="center">

# 🌿 AgriVision AI

**Photograph a crop leaf. Get a likely disease, see where the model looked, and read advice a farmer can act on.**

Deep-learning diagnosis · Grad-CAM explainability · LLM-written advice · English, हिन्दी, ਪੰਜਾਬੀ

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.13-EE4C2C?logo=pytorch&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.140-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![Tests](https://img.shields.io/badge/backend%20tests-67-2E7D32)

</div>

<table>
  <tr>
    <td width="55%"><img src="docs/redesign/v1/after/home-en-1440.png" alt="Upload screen with photo tips"></td>
    <td width="45%"><img src="docs/redesign/v3/result-real-backend-1280.png" alt="Result screen: Apple scab at 98%, Grad-CAM heatmap, and advice"></td>
  </tr>
  <tr>
    <td align="center"><sub>Upload a leaf, with tips for a usable photo</sub></td>
    <td align="center"><sub>Result: top matches, heatmap, and advice</sub></td>
  </tr>
</table>

---

## Contents

- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Model performance](#model-performance)
- [Quick start](#quick-start)
- [API](#api)
- [LLM configuration](#llm-configuration)
- [Project structure](#project-structure)
- [Training your own model](#training-your-own-model)
- [Tests](#tests)
- [Roadmap](#roadmap)

## What it does

| | |
| --- | --- |
| 🔍 **Diagnose** | An EfficientNet-B0 classifier recognises **28 classes** (healthy and diseased) across apple, blueberry, cherry, corn, grape, peach, pepper, potato, raspberry, soybean, squash, strawberry and tomato. |
| 🔥 **Explain** | A Grad-CAM heatmap shows which part of the leaf drove the prediction, so users can see when the model looked at the wrong thing. |
| 📝 **Advise** | An LLM (Gemini or OpenAI) turns the prediction into a plain-language report: what may be happening, how urgent it is, signs to check, treatment with and without chemicals, and prevention. |
| 🛡️ **Stay honest** | Below 60% confidence the report deliberately does **not** name a disease. It lists alternatives and asks for a better photo instead. Every result carries an "AI suggestion only" warning. |
| 🌐 **Speak the user's language** | The website and reports are available in English, Hindi and Punjabi. |
| 👍 **Learn from feedback** | Users can mark a diagnosis as correct, wrong or unsure. No photo is stored. |

## How it works

```mermaid
flowchart LR
    A[📱 Browser<br/>Next.js · :3000] -- leaf photo --> B[FastAPI backend<br/>:8000]
    B --> C[EfficientNet-B0<br/>classifier]
    C --> D[Grad-CAM<br/>heatmap]
    C --> E[Report service<br/>+ cache]
    E --> F[(LLM<br/>Gemini / OpenAI / fake)]
    D --> B
    E --> B
    B -- prediction, heatmap, advice --> A
```

The model, Grad-CAM and LLM client are loaded once at startup. Reports are cached by class, confidence bucket and language, so a repeat diagnosis doesn't call the LLM again.

## Model performance

| Test set | Photos | Accuracy |
| --- | --- | --- |
| Lab photos (PlantVillage, held-out test split) | — | **~96%** |
| Real field photos (PlantDoc, held-out) | 397 | **56.9%** (macro F1 0.53) |

> [!WARNING]
> The model is good on clean lab photos and **unreliable on real field photos**. Some wrong field predictions come with 78–94% confidence, which the confidence threshold cannot catch. Treat every result as a suggestion and confirm with an agricultural extension officer. Details are in [`HANDOVER.md`](HANDOVER.md).

## Quick start

### Prerequisites

| Tool | Version |
| --- | --- |
| Python | 3.14 |
| Node.js | 22 or newer |
| Git | any recent version |

The trained checkpoint `outputs/checkpoints/best.pt` (~47 MB) is included in the repository.

### 1. Backend

```bash
git clone https://github.com/Sagarchhikara/AgriVision_Ai.git
cd AgriVision_Ai
git checkout feature/frontend

python3.14 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

> [!NOTE]
> **On macOS**, `requirements.txt` includes NVIDIA/CUDA packages that don't exist for Mac. Install without them:
> ```bash
> grep -vE '^(nvidia-|cuda-|triton)' requirements.txt > requirements-mac.txt
> pip install -r requirements-mac.txt
> ```

The backend reads its class names from the folder names in `datasets/train/`. The dataset isn't in git, so if you don't have it, create the 28 empty class folders:

<details>
<summary>Command to create the class folders</summary>

```bash
while IFS= read -r name; do mkdir -p "datasets/train/$name"; done <<'EOF'
Apple___Apple_scab
Apple___Cedar_apple_rust
Apple___healthy
Blueberry___healthy
Cherry_(including_sour)___healthy
Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot
Corn_(maize)___Common_rust_
Corn_(maize)___Northern_Leaf_Blight
Grape___Black_rot
Grape___healthy
Peach___healthy
Pepper,_bell___Bacterial_spot
Pepper,_bell___healthy
Potato___Early_blight
Potato___healthy
Potato___Late_blight
Raspberry___healthy
Soybean___healthy
Squash___Powdery_mildew
Strawberry___healthy
Tomato___Bacterial_spot
Tomato___Early_blight
Tomato___healthy
Tomato___Late_blight
Tomato___Leaf_Mold
Tomato___Septoria_leaf_spot
Tomato___Tomato_mosaic_virus
Tomato___Tomato_Yellow_Leaf_Curl_Virus
EOF
```

The names must match exactly; they define the model's output order.
</details>

Start the server:

```bash
uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

Check it at <http://localhost:8000/health> (`"model_loaded": true`). Interactive API docs are at <http://localhost:8000/docs>.

The device is picked automatically: CUDA, then Apple Silicon (MPS), then CPU.

### 2. Frontend

In a second terminal:

```bash
cd frontend
cp .env.example .env.local         # points the site at http://localhost:8000
npm install
npm run dev
```

Open <http://localhost:3000>. See [`frontend/README.md`](frontend/README.md) for frontend scripts, API type generation and translations.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | Liveness check |
| `GET` | `/health` | Readiness: model loaded, device, CUDA availability |
| `GET` | `/meta` | Class list, supported languages, upload limits |
| `POST` | `/predict` | Leaf image → prediction, top-K, Grad-CAM heatmap |
| `POST` | `/report` | Prediction → farmer-friendly report |
| `POST` | `/feedback` | Record whether a diagnosis was correct |

<details>
<summary>Example requests</summary>

**Diagnose an image**

```bash
curl -X POST http://localhost:8000/predict \
  -F 'image=@path/to/leaf.jpg'
```

**Diagnose and get the report in one call** (add `&language=hi` or `&language=pa` for Hindi or Punjabi)

```bash
curl -X POST 'http://localhost:8000/predict?include_report=true' \
  -F 'image=@path/to/leaf.jpg'
```

If report generation fails, the prediction is still returned, with the reason in `report_error`.

**Generate a report from an existing prediction**

```bash
curl -X POST http://localhost:8000/report \
  -H 'Content-Type: application/json' \
  -d '{
    "predicted_class": "Tomato___Late_blight",
    "confidence": 0.9821,
    "top_k": [
      {"class_name": "Tomato___Late_blight", "confidence": 0.9821},
      {"class_name": "Tomato___Early_blight", "confidence": 0.0112}
    ]
  }'
```

Below the confidence threshold the report sets `is_low_confidence`, lists `possible_alternatives`, and asks for a better photo instead of naming a disease.
</details>

## LLM configuration

Settings live under `llm:` in [`configs/config.yaml`](configs/config.yaml). Any of them can be overridden with an `AGRIVISION_LLM_*` environment variable.

| Provider | What you get | Needs |
| --- | --- | --- |
| `fake` *(default)* | Clearly-labelled placeholder text, English only | nothing |
| `gemini` | Real reports in all three languages | `GEMINI_API_KEY` |
| `openai` | Real reports in all three languages | `OPENAI_API_KEY` |

API keys are read **only from the environment, never from the YAML**. Put them in a `.env` file in the repo root or `backend/` (gitignored, loaded automatically):

```env
GEMINI_API_KEY=your-key-here
AGRIVISION_LLM_PROVIDER=gemini
```

Shell exports take precedence over the file. Choosing `gemini` or `openai` without its key fails at startup, not on the first request.

## Project structure

```text
AgriVision_Ai/
├── backend/              FastAPI app
│   ├── api/              routes: predict, report, feedback, system
│   ├── services/         inference, Grad-CAM, reports, cache, llm/ providers
│   ├── schemas/          request/response models
│   └── core/             settings (config.yaml + .env + env overrides), logging
├── frontend/             Next.js app (App Router, Tailwind, shadcn/ui, en/hi/pa)
├── configs/config.yaml   single source of truth for data, training, model, backend, LLM
├── models/model.py       EfficientNet-B0 wrapper (timm) with Grad-CAM target layer
├── engine/trainer.py     train/eval loops, checkpointing, TensorBoard
├── data/                 dataset preparation, dedup and splitting
├── utils/                Grad-CAM scripts, heatmap generation, EDA
├── main.py               training entry point
├── evaluate.py           test-set evaluation
├── tests/                backend test suite
└── outputs/checkpoints/  trained model (best.pt)
```

## Training your own model

Training needs the dataset, which is not in git (~1.7 GB).

1. Prepare PlantDoc with `data/prepare_plantdoc.py`.
2. Pool PlantVillage and PlantDoc, deduplicate and split 70/15/15 with `data/pool_and_split.py`. This produces `datasets/train|val|test`.
3. Train with two-stage transfer learning (frozen head, then full fine-tune):

   ```bash
   python main.py
   ```

4. Evaluate. `--prefix pd_` restricts the run to the held-out field photos:

   ```bash
   python evaluate.py
   python evaluate.py --prefix pd_
   ```

Hyperparameters are in the `training:` section of `configs/config.yaml`. See [`HANDOVER.md`](HANDOVER.md) for the data pipeline and evaluation pitfalls.

## Tests

```bash
pytest                       # backend: runs on the fake LLM, no network, keys or checkpoint
cd frontend && npm test      # frontend unit tests (Vitest)
```

## Roadmap

- [x] EfficientNet-B0 classifier, 28 classes
- [x] Grad-CAM explainability
- [x] FastAPI backend with LLM report layer and caching
- [x] Web frontend in English, Hindi and Punjabi
- [x] User feedback on diagnoses
- [ ] Improve field-photo accuracy (currently 56.9%)
- [ ] Native-speaker review of Hindi and Punjabi translations
- [ ] Public deployment

## Further reading

| Document | Covers |
| --- | --- |
| [`HANDOVER.md`](HANDOVER.md) | Backend, data pipeline, model results, open problems |
| [`HANDOVER_FRONTEND.md`](HANDOVER_FRONTEND.md) | Frontend architecture and decisions |
| [`frontend/README.md`](frontend/README.md) | Frontend setup, scripts, translations |

<div align="center">
<sub>AgriVision AI gives suggestions, not diagnoses. Always confirm with a local agricultural extension officer before treating a crop.</sub>
</div>
