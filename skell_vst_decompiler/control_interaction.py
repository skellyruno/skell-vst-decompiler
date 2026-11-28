"""Repeat-aware two-control contrasts on aligned offline stereo observations.

No plugin loading, time alignment, normalization, or architecture inference.
Callers must verify file hashes, settings, fresh resets and active alignment.
"""
import numpy as np


def analyze(captures, *, repeat_limit=1e-5, effect_floor=1e-4):
    """Shape (A low/high, B low/high, two repeats, frames, L/R).

    Limits are absolute waveform RMS (linear amplitude), not dB or statistical
    confidence bounds. A contrast below resolution is not proof of no effect.
    """
    x = np.asarray(captures, dtype=np.float64)
    if (x.ndim != 5 or x.shape[:3] != (2, 2, 2) or x.shape[4] != 2
            or not 32 <= x.shape[3] <= 1920000 or not np.isfinite(x).all()
            or np.max(np.abs(x)) > 64):
        raise ValueError('invalid aligned stereo observation matrix')
    if not (np.isfinite(repeat_limit) and np.isfinite(effect_floor)
            and 0 < repeat_limit <= effect_floor <= 1):
        raise ValueError('invalid absolute resolution limits')

    def rms(a):
        return np.sqrt(np.mean(a*a, axis=-2))

    repeat = rms(x[:, :, 0] - x[:, :, 1])
    result = dict(repeat_rms=repeat.tolist(), repeat_limit=float(repeat_limit),
                  effect_floor=float(effect_floor), frames=x.shape[3],
                  peak=float(np.max(np.abs(x))))
    if np.any(repeat > repeat_limit):
        return dict(result, status='RECAPTURE_REPEAT_DRIFT')
    if result['peak'] > 1.000001:
        return dict(result, status='REVIEW_HEADROOM')
    m = x.mean(axis=2)
    a0, a1 = m[1, 0]-m[0, 0], m[1, 1]-m[0, 1]
    b0, b1 = m[0, 1]-m[0, 0], m[1, 1]-m[1, 0]
    # Sum of half-repeat disagreements is an observed resolution heuristic only.
    resolution = np.maximum(effect_floor, repeat.sum(axis=(0, 1))/2)
    values = dict(a_at_b0=a0, a_at_b1=a1, b_at_a0=b0, b_at_a1=b1,
                  interaction=a1-a0)
    contrasts = {}
    for key, delta in values.items():
        magnitude = rms(delta)
        contrasts[key] = dict(rms=magnitude.tolist(),
                              above_resolution=(magnitude > resolution).tolist())
    return dict(result, status='SCREENED', contrasts=contrasts,
                resolution=resolution.tolist(),
                note='Observed finite contrasts, not a unique topology or statistical bound.')
