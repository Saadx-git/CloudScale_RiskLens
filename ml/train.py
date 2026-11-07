"""Train the forecast model (SPEC section 9).

  python ml/train.py            SageMaker training job (built-in XGBoost, ml.m5.large x1, 20 min cap)
  python ml/train.py --rescale T  scale a SageMaker model.tar.gz T by the walk-forward shrink factor (leaf values)
  python ml/train.py --local    same hyperparameters with the xgboost package; writes
                                ml/artifacts/model/model.tar.gz containing `xgboost-model` (built-in container layout),
                                usable as model_data_url if the SageMaker training quota is 0.
Data must exist first: ml/build_dataset.py [--upload].
"""
import argparse
import json
import os
import pickle
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "ml"
MODEL_DIR = ROOT / "ml" / "artifacts" / "model"
VERSION = "1.7-1"  # latest listed built-in XGBoost image version
META = ROOT / "ml" / "artifacts" / "forecast_meta.json"


def hp() -> dict:
    """Hyperparameters of the variant chosen by ml/walkforward.py (stored in forecast_meta.json)."""
    t = json.loads(META.read_text())["training"]
    h = {**t["hyperparameters"], "num_round": t["num_round"]}
    if t["early_stopping_rounds"]:
        h["early_stopping_rounds"] = t["early_stopping_rounds"]
    return h


def shrink_booster(bst, alpha: float):
    """Scale every leaf by alpha (base_score is 0), so one endpoint returns the shrunk forecast with no backend change."""
    import xgboost as xgb
    m = json.loads(bst.save_raw("json"))
    for tree in m["learner"]["gradient_booster"]["model"]["trees"]:
        tree["base_weights"] = [w * alpha for w in tree["base_weights"]]
        tree["split_conditions"] = [c * alpha if left == -1 else c
                                    for c, left in zip(tree["split_conditions"], tree["left_children"])]
    out = xgb.Booster()
    out.load_model(bytearray(json.dumps(m).encode()))
    return out


def pack(bst):
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    f = MODEL_DIR / "xgboost-model"
    with f.open("wb") as fh:
        pickle.dump(bst, fh)  # built-in algorithm container writes/loads a pickled Booster under this name
    with tarfile.open(MODEL_DIR / "model.tar.gz", "w:gz") as t:
        t.add(f, arcname="xgboost-model")
    print(f"-> {MODEL_DIR / 'model.tar.gz'}")


def train_local():
    import numpy as np
    import xgboost as xgb
    H = hp()
    alpha = json.loads(META.read_text())["training"]["shrink"]
    d = {n: np.loadtxt(BUILD / n / f"{n}.csv", delimiter=",") for n in ("train", "validation")}
    mk = lambda a: xgb.DMatrix(a[:, 1:], label=a[:, 0])  # noqa: E731
    dtr, dva = mk(d["train"]), mk(d["validation"])
    params = {k: v for k, v in H.items() if k not in ("num_round", "early_stopping_rounds")}
    bst = xgb.train(params, dtr, H["num_round"], evals=[(dtr, "train"), (dva, "validation")],
                    early_stopping_rounds=H.get("early_stopping_rounds"), verbose_eval=50)
    pack(shrink_booster(bst, alpha))


def rescale(tar: str):
    """SageMaker path: the job returns an unshrunk model; scale it by the walk-forward shrink factor and repack."""
    with tarfile.open(tar) as t:
        bst = pickle.load(t.extractfile("xgboost-model"))
    pack(shrink_booster(bst, json.loads(META.read_text())["training"]["shrink"]))


def train_sagemaker():
    """SageMaker Python SDK v3 (ModelTrainer); the built-in image runs its own entrypoint, no source code."""
    import boto3
    from sagemaker.core import image_uris
    from sagemaker.core.helper.session_helper import Session
    from sagemaker.train import ModelTrainer
    from sagemaker.train.configs import Compute, InputData, OutputDataConfig, StoppingCondition
    s = boto3.Session(profile_name="risklens", region_name="us-east-1")
    acct = s.client("sts").get_caller_identity()["Account"]
    role = s.client("iam").get_role(RoleName="risklens-sagemaker-exec")["Role"]["Arn"]
    bucket = f"risklens-data-{acct}"
    trainer = ModelTrainer(
        training_image=image_uris.retrieve("xgboost", "us-east-1", version=VERSION), role=role,
        sagemaker_session=Session(boto_session=s, default_bucket=bucket), base_job_name="risklens-forecast",
        compute=Compute(instance_type=os.environ.get("TRAIN_INSTANCE", "ml.m5.large"), instance_count=1),
        stopping_condition=StoppingCondition(max_runtime_in_seconds=20 * 60),
        output_data_config=OutputDataConfig(s3_output_path=f"s3://{bucket}/ml/forecast/output"),
        hyperparameters={k: str(v) for k, v in hp().items()})
    trainer.train(input_data_config=[
        InputData(channel_name=n, data_source=f"s3://{bucket}/ml/forecast/{n}/", content_type="text/csv")
        for n in ("train", "validation")])
    print("model_data_url =", trainer._latest_training_job.model_artifacts.s3_model_artifacts)
    print("NEXT: download that model.tar.gz, run `python ml/train.py --rescale <file>` (applies the shrink factor), "
          "upload ml/artifacts/model/model.tar.gz and point model_data_url at it.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--rescale", metavar="TAR", help="apply the shrink factor to a SageMaker-produced model.tar.gz")
    a = ap.parse_args()
    rescale(a.rescale) if a.rescale else (train_local if a.local else train_sagemaker)()
