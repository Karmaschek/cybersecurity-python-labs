"""Очищення даних, групові зведення, NumPy-статистики та кореляція (завдання 2–4)."""

import math

import numpy as np
import pandas as pd
from scipy import stats

GROUPS = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y_MARKS = ("", "—")
CLEAN_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]
SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]


class AnalysisError(RuntimeError):
    """Обчислення дало недопустимий результат (NaN, нескінченність, порожній набір)."""


def to_number(text: pd.Series) -> pd.Series:
    """'12,5' → 12.5. Нечисловий текст, від'ємні числа, NaN та ±inf стають пропуском."""
    numbers = pd.to_numeric(
        text.str.strip().str.replace(",", ".", regex=False), errors="coerce"
    )
    return numbers.where(np.isfinite(numbers) & (numbers >= 0))


def clean_data(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Застосовує правила розділу 3.3. Повертає (clean, rejected, quality)."""
    text = raw.fillna("").astype(
        {col: str for col in ("record_id", "observed_at", "group", "x", "y")}
    )
    record_id = text["record_id"].str.strip()
    is_iso = text["observed_at"].str.fullmatch(r"\d{4}-\d{2}-\d{2}")
    observed_at = pd.to_datetime(
        text["observed_at"].where(is_iso), format="%Y-%m-%d", errors="coerce"
    )
    x = to_number(text["x"])
    y_text = text["y"].str.strip()
    y_missing = y_text.isin(
        MISSING_Y_MARKS
    )  # дозволений пропуск фіксуємо ДО перетворення
    y = to_number(y_text)

    # Перша умова, що спрацювала, стає причиною відхилення.
    checks = {
        "порожній record_id": record_id == "",
        "observed_at не є реальною датою YYYY-MM-DD": observed_at.isna(),
        "group не входить до group-1..group-4": ~text["group"].str.strip().isin(GROUPS),
        "x не є скінченним невід'ємним числом": x.isna(),
        "y не є скінченним невід'ємним числом": y.isna() & ~y_missing,
    }
    reason = pd.Series(
        np.select(list(checks.values()), list(checks), default=""), index=raw.index
    )
    is_valid = reason == ""

    rejected = raw.loc[~is_valid].assign(reason=reason[~is_valid])
    valid = raw.loc[is_valid].assign(
        record_id=record_id,
        observed_at=observed_at,
        group=text["group"].str.strip(),
        x=x,
        y=y,
    )
    clean = valid.drop_duplicates(subset="record_id", keep="first")[CLEAN_COLUMNS]

    quality = {
        "raw_count": len(raw),
        "rejected_count": len(rejected),
        "duplicate_count": len(valid) - len(clean),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    lost = (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    )
    if lost != quality["raw_count"]:
        raise AnalysisError(f"баланс рядків порушено: {lost} != {quality['raw_count']}")
    return clean.reset_index(drop=True), rejected.reset_index(drop=True), quality


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Зведення за групами: кількості, середнє, медіана та кількість y >= threshold."""
    summary = clean.groupby("group", sort=True)["y"].agg(
        rows="size",
        known_y="count",
        mean_y="mean",
        median_y="median",
        above_count=lambda y: int((y >= threshold).sum()),  # NaN >= T дає False
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    return summary.reset_index()[SUMMARY_COLUMNS]


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Середнє та стандартне відхилення (ddof=0) усіх відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    mean, std = float(np.mean(values)), float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise AnalysisError(f"недопустимий результат NumPy: mean={mean}, std={std}")
    return {"mean_y": mean, "std_y": std}


def correlation(data: pd.DataFrame) -> dict[str, object]:
    """Пірсон для повних пар (x, y), відібраних однією маскою."""
    pairs = data.loc[data["x"].notna() & data["y"].notna(), ["x", "y"]].to_numpy(
        dtype=float
    )
    count = len(pairs)
    if count < 3:
        return {"pairs": count, "r": None, "status": "insufficient_data"}
    if np.ptp(pairs[:, 0]) == 0 or np.ptp(pairs[:, 1]) == 0:
        return {"pairs": count, "r": None, "status": "constant_input"}
    r = float(stats.pearsonr(pairs[:, 0], pairs[:, 1]).statistic)
    if not math.isfinite(r):
        raise AnalysisError(f"pearsonr повернув недопустиме значення: {r}")
    return {"pairs": count, "r": r, "status": "ok"}


def build_summary(
    clean: pd.DataFrame, quality: dict[str, int], variant: int, threshold: float
) -> dict[str, object]:
    """Структура summary.json (розділ 6.2)."""
    return {
        "variant": variant,
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": numpy_summary(clean),
        "correlation": {
            "overall": correlation(clean),
            "by_group": {
                name: correlation(part) for name, part in clean.groupby("group")
            },
        },
    }
