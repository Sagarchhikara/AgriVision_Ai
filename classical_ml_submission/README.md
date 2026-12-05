# Classical ML: Crop Health Prediction (24CSE0316)

```text
classical_ml_submission/
├── dataset/
│   ├── crop_health_dataset.csv     10,000 plant inspections, 16 features + 2 targets
│   └── DATA_DICTIONARY.md          every column: meaning, units, range, missing %
└── notebook/
    └── crop_health_classical_ml.ipynb   all code (scikit-learn), saved with outputs
```

**Tasks**
- **A:** predict `disease_present` (healthy / diseased) for all 10,000 rows.
- **B:** predict `severity` (low / medium / high) for diseased plants only.

**Models:** Logistic Regression, Random Forest, SVM (RBF), KNN, Decision Tree, Gaussian Naive Bayes, each tuned with
`GridSearchCV` (5-fold stratified CV, macro F1) and evaluated on a held-out 20% test set.

**Notebook contents:** EDA → preprocessing pipeline → training and tuning → test-set evaluation → model-by-model
results → comparison → learning curves and bias-variance → PCA → feature engineering and selection → conclusions.

## Results (test set, macro F1)

| Model | Task A | Task B |
| --- | --- | --- |
| Logistic Regression | **0.9957** | 0.9644 |
| Random Forest | **0.9957** | **0.9915** |
| SVM (RBF) | **0.9957** | 0.9695 |
| KNN | 0.9883 | 0.8161 |
| Decision Tree | 0.9926 | 0.9893 |
| Gaussian Naive Bayes | 0.9182 | 0.8707 |

## How to run

```bash
pip install numpy pandas scikit-learn matplotlib seaborn jupyter
cd notebook
jupyter notebook crop_health_classical_ml.ipynb    # then Run All (about 1–2 minutes)
```

On Google Colab, upload the CSV and change `DATA_PATH` in the first code cell to its location.
