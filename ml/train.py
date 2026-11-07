"""Train the forecast model (SPEC section 9).

  python ml/train.py            SageMaker training job (built-in XGBoost, ml.m5.large x1, 20 min cap)
  python ml/train.py --local    same hyperparameters with the xgboost package; writes
                                ml/artifacts/model/model.tar.gz containing `xgboost-model` (built-in container layout),
                                usable as model_data_url if the SageMaker training quota is 0.
Data must exist first: ml/build_dataset.py [--upload].
"""
import argparse
import pickle
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "ml"
MODEL_DIR = ROOT / "ml" / "artifacts" / "model"
VERSION = "1.7-1"  # latest listed built-in XGBoost image version
HP = {"objective": "reg:squarederror", "num_round": 400, "max_depth": 4, "eta": 0.05, "subsample": 0.8,
      "colsample_bytree": 0.8, "min_child_weight": 20, "early_stopping_rounds": 40, "eval_metric": "rmse"}


def train_local():
    import numpy as np
    import xgboost as xgb
    d = {n: np.loadtxt(BUILD / n / f"{n}.csv", delimiter=",") for n in ("train", "validation")}
    mk = lambda a: xgb.DMatrix(a[:, 1:], label=a[:, 0])  # noqa: E731
    dtr, dva = mk(d["train"]), mk(d["validation"])
    params = {k: v for k, v in HP.items() if k not in ("num_round", "early_stopping_rounds")}
    bst = xgb.train(params, dtr, HP["num_round"], evals=[(dtr, "train"), (dva, "validation")],
                    early_stopping_rounds=HP["early_stopping_rounds"], verbose_eval=50)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    f = MODEL_DIR / "xgboost-model"
    with f.open("wb") as fh:
        pickle.dump(bst, fh)  # built-in algorithm container writes/loads a pickled Booster under this name
    with tarfile.open(MODEL_DIR / "model.tar.gz", "w:gz") as t:
        t.add(f, arcname="xgboost-model")
    print(f"best_iteration={bst.best_iteration} -> {MODEL_DIR / 'model.tar.gz'}")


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
        compute=Compute(instance_type="ml.m5.large", instance_count=1),
        stopping_condition=StoppingCondition(max_runtime_in_seconds=20 * 60),
        output_data_config=OutputDataConfig(s3_output_path=f"s3://{bucket}/ml/forecast/output"),
        hyperparameters={k: str(v) for k, v in HP.items()})
    trainer.train(input_data_config=[
        InputData(channel_name=n, data_source=f"s3://{bucket}/ml/forecast/{n}/", content_type="text/csv")
        for n in ("train", "validation")])
    print("model_data_url =", trainer._latest_training_job.model_artifacts.s3_model_artifacts)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true")
    (train_local if ap.parse_args().local else train_sagemaker)()
