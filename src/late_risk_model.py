import json
import numpy as np
import pandas as pd
from src.config import PROCESSED_DIR


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def _roc_auc_exact(y_true: np.ndarray, y_score: np.ndarray) -> float:
    pos = y_true == 1
    n_pos, n_neg = int(pos.sum()), int((~pos).sum())
    if n_pos == 0 or n_neg == 0:
        return 0.5
    ranks = pd.Series(y_score).rank(method="average").to_numpy()
    return float((ranks[pos].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def _pr_auc_exact(y_true: np.ndarray, y_score: np.ndarray) -> float:
    n_pos = int(y_true.sum())
    if n_pos == 0:
        return 0.0
    order = np.argsort(-y_score, kind="mergesort")
    y_sorted = y_true[order]
    precision = np.cumsum(y_sorted) / np.arange(1, len(y_sorted) + 1)
    return float((precision * y_sorted).sum() / n_pos)


def _build_features(fact_orders: pd.DataFrame) -> pd.DataFrame:
    df = fact_orders[(fact_orders["order_status"] == "delivered") & (fact_orders["is_late"].notna())].copy()
    df = df.sort_values("order_purchase_timestamp").reset_index(drop=True)
    df["target_late"] = df["is_late"].astype(int)
    df["purchase_month"] = df["order_purchase_timestamp"].dt.month
    df["purchase_dow"] = df["order_purchase_timestamp"].dt.day_of_week
    df["estimated_lead_days"] = (df["order_estimated_delivery_date"].dt.normalize() - df["order_purchase_timestamp"].dt.normalize()).dt.days.clip(lower=1)
    df["freight_ratio"] = np.where(df["order_gmv"].fillna(0) > 0, df["order_freight"].fillna(0) / df["order_gmv"].fillna(1), 0.0)

    # Strictly lagged Bayesian rates (zero data leakage!)
    prior = float(df["target_late"].iloc[: int(len(df) * 0.8)].mean())
    m = 5.0
    df["seller_hist_late_rate"] = ((df.groupby("primary_seller_id")["target_late"].cumsum() - df["target_late"]) + m * prior) / (df.groupby("primary_seller_id").cumcount() + m)
    df["route_hist_late_rate"] = ((df.groupby("route")["target_late"].cumsum() - df["target_late"]) + m * prior) / (df.groupby("route").cumcount() + m)

    for col in ["total_weight_g", "total_volume_cm3", "order_gmv", "order_freight", "item_count"]:
        df[col] = df[col].fillna(df[col].median())
    for col in ["primary_seller_state", "customer_state", "primary_category", "customer_region"]:
        df[col] = df[col].fillna("unknown").astype(str)
    return df


def main() -> None:
    fact_orders = pd.read_parquet(PROCESSED_DIR / "fact_orders.parquet")
    df = _build_features(fact_orders)

    num_cols = [
        "item_count", "order_gmv", "order_freight", "freight_ratio",
        "total_weight_g", "total_volume_cm3", "same_state_flag",
        "estimated_lead_days", "purchase_month", "purchase_dow",
        "seller_hist_late_rate", "route_hist_late_rate",
    ]
    cat_cols = ["primary_seller_state", "customer_state", "primary_category", "customer_region"]
    split_idx = int(len(df) * 0.8)
    train_df, test_df = df.iloc[:split_idx].copy(), df.iloc[split_idx:].copy()
    y_test = test_df["target_late"].to_numpy(dtype=int)

    try:
        from sklearn.compose import ColumnTransformer
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import OneHotEncoder, StandardScaler

        pipe = Pipeline([
            ("prep", ColumnTransformer([("num", StandardScaler(), num_cols), ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols)])),
            ("clf", HistGradientBoostingClassifier(max_depth=5, learning_rate=0.06, max_iter=200, random_state=42)),
        ])
        pipe.fit(train_df[num_cols + cat_cols], train_df["target_late"])
        test_probs = pipe.predict_proba(test_df[num_cols + cat_cols])[:, 1]
        all_probs = pipe.predict_proba(df[num_cols + cat_cols])[:, 1]
        model_type = "HistGradientBoostingClassifier (scikit-learn)"
    except (ImportError, OSError):
        mu = train_df[num_cols].mean().to_numpy(dtype=float)
        sigma = train_df[num_cols].std().replace(0, 1.0).to_numpy(dtype=float)
        ohe_cols = list(pd.get_dummies(train_df[cat_cols], columns=cat_cols, dtype=float).columns)

        def transform(part: pd.DataFrame) -> np.ndarray:
            xn = (part[num_cols].to_numpy(dtype=float) - mu) / sigma
            xc = pd.get_dummies(part[cat_cols], columns=cat_cols, dtype=float).reindex(columns=ohe_cols, fill_value=0.0).to_numpy(dtype=float)
            return np.hstack([np.ones((len(part), 1)), xn, xc])

        X_tr, y_tr = transform(train_df), train_df["target_late"].to_numpy(dtype=float)
        w = np.zeros(X_tr.shape[1], dtype=float)
        m_v, v_v = np.zeros_like(w), np.zeros_like(w)
        for t in range(1, 301):
            grad = (X_tr.T @ (_sigmoid(X_tr @ w) - y_tr)) / len(y_tr) + 1e-3 * np.r_[0.0, w[1:]]
            m_v = 0.9 * m_v + 0.1 * grad
            v_v = 0.999 * v_v + 0.001 * (grad * grad)
            w -= 0.08 * (m_v / (1 - 0.9**t)) / (np.sqrt(v_v / (1 - 0.999**t)) + 1e-8)

        test_probs = _sigmoid(transform(test_df) @ w)
        all_probs = _sigmoid(transform(df) @ w)
        model_type = "L2 LogisticRegression (pure-NumPy fallback)"

    auc = _roc_auc_exact(y_test, test_probs)
    pr_auc = _pr_auc_exact(y_test, test_probs)
    thr = float(np.quantile(test_probs, 0.80))
    base_rate = float(y_test.mean() * 100)
    top20_rate = float(test_df.loc[test_probs >= thr, "target_late"].mean() * 100)

    out = pd.DataFrame({
        "order_id": df["order_id"],
        "split": ["train" if i < split_idx else "test" for i in range(len(df))],
        "actual_is_late": df["target_late"],
        "late_risk_prob": np.round(all_probs, 4),
        "risk_tier": pd.cut(all_probs, bins=[-0.01, 0.10, 0.20, 1.01], labels=["Low", "Medium", "High"]).astype(str),
        "route": df["route"],
        "primary_category": df["primary_category"],
        "customer_region": df["customer_region"],
        "order_gmv": df["order_gmv"],
    })
    out.to_parquet(PROCESSED_DIR / "ml_late_risk.parquet", index=False)
    out.to_csv(PROCESSED_DIR / "ml_late_risk.csv", index=False)

    metrics = {
        "model_type": model_type,
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "holdout_roc_auc": round(auc, 4),
        "holdout_pr_auc": round(pr_auc, 4),
        "alert_threshold_top20pct": round(thr, 4),
        "baseline_test_late_rate_pct": round(base_rate, 2),
        "high_risk_bucket_late_rate_pct": round(top20_rate, 2),
        "precision_lift_x": round(top20_rate / max(base_rate, 1e-6), 2),
    }
    (PROCESSED_DIR / "ml_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()