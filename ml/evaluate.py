"""Honest evaluation (SPEC section 9, C3): walk-forward monthly over the last 12 months, see ml/walkforward.py.

Usage: .venv/bin/python ml/evaluate.py     (variant predictions are cached in build/ml/wf_preds.pkl; delete to refit)
Writes ml/artifacts/eval.json (walk-forward metrics, baselines, comparison of all variants) and z10/z90, shrink and the
chosen training config into ml/artifacts/forecast_meta.json. Run ml/build_dataset.py + ml/train.py afterwards.
"""
from walkforward import main

if __name__ == "__main__":
    main()
