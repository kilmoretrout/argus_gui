"""Triangulation must use both equations of every camera that sees a point."""
import numpy as np
import pytest

from argus_gui.tools import uv_to_xyz

# focal length, principal point, then five zero distortion terms
PROFILE = np.array([8000.0, 640.0, 432.0, 0.0, 0.0, 0.0, 0.0, 0.0])


def make_cameras():
    """DLT coefficients for three pinhole cameras about 1 m from the origin."""
    dlts = []
    for ax, ay in ((0.0, 0.0), (0.9, 0.2), (-0.8, 0.3)):
        rx = np.array([[1, 0, 0], [0, np.cos(ax), -np.sin(ax)], [0, np.sin(ax), np.cos(ax)]])
        ry = np.array([[np.cos(ay), 0, np.sin(ay)], [0, 1, 0], [-np.sin(ay), 0, np.cos(ay)]])
        K = np.array([[8000.0, 0, 640.0], [0, 8000.0, 432.0], [0, 0, 1]])
        P = K @ np.column_stack([rx @ ry, [0, 0, 1000.0]])
        dlts.append((P / P[2, 3]).ravel()[:11])
    return np.array(dlts)


def project(xyz, dlt):
    cols = []
    for L in dlt:
        w = xyz @ L[8:11] + 1
        cols += [(xyz @ L[:3] + L[3]) / w, (xyz @ L[4:7] + L[7]) / w]
    return np.column_stack(cols)


def least_squares(uv, dlt):
    out = np.full((len(uv), 3), np.nan)
    for i, row in enumerate(uv):
        A, b = [], []
        for c, L in enumerate(dlt):
            u, v = row[2 * c:2 * c + 2]
            if np.isfinite([u, v]).all():
                A += [u * L[8:11] - L[:3], v * L[8:11] - L[4:7]]
                b += [L[3] - u, L[7] - v]
        out[i] = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)[0]
    return out


@pytest.mark.parametrize('hidden', [None, 0, 1, 2])
def test_matches_full_least_squares_with_noise(hidden):
    rng = np.random.default_rng(0)
    dlt = make_cameras()
    uv = project(rng.uniform(-20, 20, (50, 3)), dlt) + rng.normal(0, 1, (50, 6))
    if hidden is not None:
        uv[:, 2 * hidden:2 * hidden + 2] = np.nan
    got = uv_to_xyz(uv, np.tile(PROFILE, (3, 1)), dlt)
    np.testing.assert_allclose(got, least_squares(uv, dlt), atol=1e-4)


def test_one_camera_gives_nan():
    dlt = make_cameras()
    uv = project(np.array([[1.0, 2.0, 3.0]]), dlt)
    uv[:, 2:] = np.nan
    assert np.isnan(uv_to_xyz(uv, np.tile(PROFILE, (3, 1)), dlt)).all()
