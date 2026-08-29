"""Rolling-stat features + Isolation Forest, adapted from MVPs/mvp-2/leak_detector.py to score
a live DataFrame of recent readings instead of one in-memory batch export.
"""
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

FEATURE_WINDOW = 6  # rolling window, in reading ticks


class LeakDetector:
    def __init__(self, contamination=0.1):
        self.model = IsolationForest(contamination=contamination, random_state=42)
        self.scaler = StandardScaler()
        self.is_trained = False

    @staticmethod
    def _features(df):
        """df: DataFrame[time, value] for one device, sorted ascending by time."""
        df = df.sort_values("time").copy()
        df["mean"] = df["value"].rolling(FEATURE_WINDOW, min_periods=1).mean()
        df["std"] = df["value"].rolling(FEATURE_WINDOW, min_periods=1).std().fillna(0)
        df["diff"] = df["value"].diff().fillna(0)
        df["rate"] = df["diff"].rolling(2, min_periods=1).mean()
        return df[["value", "mean", "std", "diff", "rate"]]

    def train(self, readings_by_node: dict):
        """readings_by_node: {node_id: DataFrame[time, value]}. Returns False if there isn't
        enough history yet to fit a model."""
        frames = [self._features(df) for df in readings_by_node.values()
                  if len(df) >= FEATURE_WINDOW]
        if not frames:
            return False
        X = pd.concat(frames, ignore_index=True).values
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)
        self.is_trained = True
        return True

    def score_latest(self, df):
        """Returns (is_anomaly, confidence 0-99) for the most recent point in df."""
        if not self.is_trained or len(df) < FEATURE_WINDOW:
            return False, 0.0
        features = self._features(df)
        X_scaled = self.scaler.transform(features.values)
        prediction = self.model.predict(X_scaled[-1:])[0]
        score = self.model.decision_function(X_scaled[-1:])[0]
        is_anomaly = prediction == -1
        confidence = round(min(abs(score) * 100, 99.0), 1) if is_anomaly else 0.0
        return bool(is_anomaly), float(confidence)

    @staticmethod
    def severity_for(confidence):
        if confidence > 80:
            return "critical"
        if confidence > 50:
            return "high"
        if confidence > 30:
            return "medium"
        return "low"
