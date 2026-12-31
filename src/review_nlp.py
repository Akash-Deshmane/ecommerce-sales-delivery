import re
import unicodedata
import pandas as pd
from src.config import PROCESSED_DIR

ASPECT_PATTERNS = [
    ("Late / Non-Delivery", r"\b(atras\w*|demor\w*|nao chegou|prazo|correio\w*|logistica|esperando|pendente|late|delay\w*|never arrived)\b"),
    ("Damaged / Defective", r"\b(quebrad\w*|defeit\w*|danificad\w*|amassad\w*|riscad\w*|fragil|estraga\w*|broken|damaged|defect\w*)\b"),
    ("Wrong / Missing Item", r"\b(errad\w*|faltand\w*|incomplet\w*|trocad\w*|diferente da foto|wrong|missing|incomplete)\b"),
    ("Customer Service / Refund", r"\b(atendimento|vendedor nao responde|devoluc\w*|reembols\w*|suporte|estorno|cancel\w*|refund|support|return)\b"),
    ("Product Quality", r"\b(qualidade|nao funciona|material|pessim\w*|horrivel|barato|quality|cheap)\b"),
    ("Fast Delivery / Praise", r"\b(antes do prazo|super rapid\w*|excelente|otim\w*|perfeito|recomendo|agilidade|bem embalad\w*|satisfeit\w*|fast|great|excellent)\b"),
]


def _normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def tag_review(comment, score) -> tuple[str, str]:
    s = float(score) if pd.notna(score) else None
    sentiment = "Negative" if s is not None and s <= 2 else "Neutral" if s == 3 else "Positive" if s is not None else "Unknown"
    if pd.isna(comment) or not str(comment).strip():
        return ("No Written Comment", sentiment)
    norm = _normalize(str(comment))
    for aspect, pattern in ASPECT_PATTERNS:
        if re.search(pattern, norm):
            if aspect == "Fast Delivery / Praise" and sentiment == "Negative":
                continue
            return (aspect, sentiment)
    return ("Other / General", sentiment)


def main() -> None:
    fact_orders = pd.read_parquet(PROCESSED_DIR / "fact_orders.parquet")
    reviewed = fact_orders[fact_orders["review_score"].notna()].copy()
    tags = [tag_review(c, s) for c, s in zip(reviewed["review_comment_message"], reviewed["review_score"])]
    reviewed["review_aspect"] = [t[0] for t in tags]
    reviewed["sentiment_label"] = [t[1] for t in tags]
    reviewed["has_comment"] = reviewed["review_comment_message"].notna().astype(int)

    cols = [
        "order_id", "purchase_date", "order_month", "customer_region", "customer_state",
        "primary_category", "route", "is_late", "delay_bucket", "review_score",
        "sentiment_label", "review_aspect", "has_comment", "review_comment_message",
    ]
    out = reviewed[cols].copy()
    out.to_parquet(PROCESSED_DIR / "review_themes.parquet", index=False)
    out.to_csv(PROCESSED_DIR / "review_themes.csv", index=False)

    print("=== NEGATIVE (1-2 STAR) WRITTEN REVIEW THEMES ===")
    neg = out[(out["sentiment_label"] == "Negative") & (out["review_aspect"] != "No Written Comment")]
    print(neg["review_aspect"].value_counts().to_string())


if __name__ == "__main__":
    main()