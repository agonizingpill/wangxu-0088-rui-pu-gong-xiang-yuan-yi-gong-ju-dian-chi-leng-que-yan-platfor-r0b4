"""Fit smooth nonlinear cooling ratios with a spline basis and Elastic Net."""
from hashlib import sha256
import json

import numpy as np
from sklearn.linear_model import ElasticNet
from sklearn.preprocessing import SplineTransformer, StandardScaler

from core.errors import DomainError


def calculate(conn, ambient_c, points):
    """Predict the final cooling ratio for a no-load segment re-originated at ``points``."""
    rows = conn.execute("SELECT * FROM rest_history ORDER BY code").fetchall()
    ticks = sorted({item["minute_mark"] for item in rows})
    if len(rows) < 40 or len(ticks) < 6:
        raise DomainError(409, "Cooling fit requires six timed landmarks across forty reference observations")
    basis = SplineTransformer(n_knots=5, degree=2, include_bias=False).fit([[tick] for tick in ticks])
    ambient = ambient_c
    increase = points[0]["measured_c"] - ambient
    if increase <= 0:
        raise DomainError(409, "Final no-load segment never rose above ambient")

    def design(item_rows):
        spline = basis.transform([[row[0]] for row in item_rows])
        return np.column_stack((spline, [[row[1], row[2]] for row in item_rows]))

    train = design([(item["minute_mark"], item["ambient_c"], item["start_rise"]) for item in rows])
    scaler = StandardScaler().fit(train)
    features = scaler.transform(train)
    expected = np.array([item["remaining_ratio"] for item in rows])
    model = ElasticNet(alpha=.0015, l1_ratio=.35, max_iter=4000).fit(features, expected)
    minutes = points[-1]["minute"]
    if not ticks[0] <= minutes <= ticks[-1]:
        raise DomainError(409, "Rest is outside supported reference sampling times")
    prediction = float(np.clip(model.predict(scaler.transform(design([(minutes, ambient, increase)])))[0], 0, 1))
    residual = float(np.quantile(np.abs(model.predict(features) - expected), .90))
    center = ambient + increase * prediction
    room = max(.2, residual * increase)
    digest = sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    details = {"reference_rows": len(rows), "basis_columns": len(model.coef_), "sampled_minutes": minutes,
               "normalized_residual_p90": residual, "expected_ratio": prediction}
    return center, center-room, center+room, digest, details
