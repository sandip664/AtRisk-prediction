def calculate_risk_score(indicators):
    """Starter scoring engine for future indicator-based calculations."""
    if not indicators:
        return 0.0
    return round(sum(indicators.values()) / len(indicators), 2)
